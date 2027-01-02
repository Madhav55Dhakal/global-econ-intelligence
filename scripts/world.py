
"""Scientific acquisition of official World Bank WLD aggregates."""

import argparse
import hashlib
import json
import math
import os
import tempfile
import time

from datetime import date, datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]

OUT = ROOT / "docs/data/world.json"

BASE = "https://api.worldbank.org/v2"

CURRENT_YEAR = datetime.now(timezone.utc).year

SERIES = {
    "NY.GDP.MKTP.CD": ("World Nominal GDP", "USD"),
    "NY.GDP.MKTP.KD.ZG": ("World Real GDP Growth", "%"),
    "SP.POP.TOTL": ("World Population", "People"),
    "IT.NET.USER.ZS": ("World Internet Users", "% of population"),
    "IT.CEL.SETS.P2": ("World Mobile Subscriptions", "per 100 people")
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def reject_constant(value):
    raise ValueError("Invalid JSON constant: " + value)


def unique_object(pairs):
    result = {}

    for key, value in pairs:
        require(key not in result, "Duplicate JSON key: " + key)
        result[key] = value

    return result


def load_snapshot():
    require(OUT.is_file(), "Existing world dataset missing")

    require(
        0 < OUT.stat().st_size <= 5_000_000,
        "Invalid snapshot size"
    )

    return json.loads(
        OUT.read_text(encoding="utf-8"),
        parse_constant=reject_constant,
        object_pairs_hook=unique_object
    )


def valid_value(code, value):
    require(
        type(value) in (int, float) and math.isfinite(value),
        f"Invalid numerical value for {code}"
    )

    if code in ("NY.GDP.MKTP.CD", "SP.POP.TOTL"):
        require(value > 0, f"Nonpositive aggregate: {code}")

    elif code == "IT.NET.USER.ZS":
        require(
            0 <= value <= 100,
            "Internet usage outside percentage range"
        )

    elif code == "IT.CEL.SETS.P2":
        require(value >= 0, "Negative mobile subscriptions")


def validate_history(code, history):
    require(
        isinstance(history, list) and len(history) >= 2,
        f"Insufficient history: {code}"
    )

    previous_year = 1959

    for row in history:
        require(
            isinstance(row, list) and len(row) == 2,
            f"Invalid observation: {code}"
        )

        year, value = row

        require(
            type(year) is int
            and previous_year < year <= CURRENT_YEAR,
            f"Invalid or duplicate historical year: {code}"
        )

        valid_value(code, value)

        previous_year = year


def parse_edition(value):
    require(isinstance(value, str), "Missing source edition")
    return date.fromisoformat(value)


def validate_snapshot(data):
    require(isinstance(data, dict), "Invalid snapshot structure")

    require(
        set(data) == set(SERIES),
        "World aggregate indicator coverage mismatch"
    )

    for code, item in data.items():
        name, unit = SERIES[code]

        require(item["name"] == name, "Indicator name mismatch")
        require(item["unit"] == unit, "Indicator unit mismatch")

        parse_edition(item["edition"])
        validate_history(code, item["hist"])

    return {
        "indicators": len(data),
        "observations": sum(
            len(item["hist"])
            for item in data.values()
        ),
        "earliest_year": min(
            item["hist"][0][0]
            for item in data.values()
        ),
        "latest_years": {
            code: item["hist"][-1][0]
            for code, item in data.items()
        }
    }


def parse(code, payload):
    require(code in SERIES, "Unknown indicator")

    require(
        isinstance(payload, list) and len(payload) == 2,
        "Unexpected API response"
    )

    meta, records = payload

    require(isinstance(meta, dict), "Missing API metadata")

    require(
        isinstance(records, list),
        "Missing observation records"
    )

    require(
        int(meta["page"]) == 1 and int(meta["pages"]) == 1,
        "Incomplete API pagination"
    )

    require(
        int(meta["total"]) == len(records),
        "API record-count mismatch"
    )

    require(
        str(meta.get("sourceid")) == "2",
        "Unexpected World Bank source"
    )

    edition = meta["lastupdated"]
    parse_edition(edition)

    seen = set()
    history = []

    for record in records:
        require(
            record["indicator"]["id"] == code,
            "Unexpected indicator"
        )

        require(
            record["countryiso3code"] == "WLD",
            "Non-world observation received"
        )

        year = int(record["date"])

        require(
            1960 <= year <= CURRENT_YEAR,
            "Unexpected observation year"
        )

        require(
            year not in seen,
            "Duplicate observation year"
        )

        seen.add(year)

        value = record["value"]

        if value is None:
            continue

        valid_value(code, value)

        history.append([year, value])

    history.sort(key=lambda row: row[0])

    validate_history(code, history)

    name, unit = SERIES[code]

    return {
        "name": name,
        "unit": unit,
        "hist": history,
        "edition": edition,
        "source": "World Bank World Development Indicators",
        "source_id": 2,
        "economy": "WLD",
        "source_url": (
            "https://data.worldbank.org/indicator/"
            + code
        ),
        "stale": False
    }


def compare_snapshots(previous, candidate):
    validate_snapshot(previous)
    validate_snapshot(candidate)

    for code in SERIES:
        old = previous[code]
        new = candidate[code]

        require(
            new["hist"][-1][0] >= old["hist"][-1][0],
            f"Latest observation regressed: {code}"
        )

        require(
            parse_edition(new["edition"])
            >= parse_edition(old["edition"]),
            f"Source edition regressed: {code}"
        )

        old_years = {row[0] for row in old["hist"]}
        new_years = {row[0] for row in new["hist"]}

        retained = len(old_years & new_years)

        require(
            retained / len(old_years) >= 0.95,
            f"Excessive historical coverage loss: {code}"
        )


def fetch_series(session, code):
    url = f"{BASE}/country/WLD/indicator/{code}"

    params = {
        "format": "json",
        "source": 2,
        "date": f"1960:{CURRENT_YEAR}",
        "per_page": 100
    }

    for attempt in range(3):
        try:
            response = session.get(
                url,
                params=params,
                timeout=(10, 35),
                headers={
                    "User-Agent": "GlobalEconomicIntelligence/2.0",
                    "Accept": "application/json"
                }
            )

            response.raise_for_status()

            require(
                len(response.content) <= 2_000_000,
                "Unexpected API response size"
            )

            payload = json.loads(
                response.text,
                parse_constant=reject_constant,
                object_pairs_hook=unique_object
            )

            result = parse(code, payload)

            result["retrieved_utc"] = datetime.now(
                timezone.utc
            ).isoformat()

            result["request_url"] = response.url

            return result

        except (requests.RequestException, ValueError) as error:
            print(
                f"Attempt {attempt + 1}/3 failed:",
                code,
                type(error).__name__
            )

            if attempt == 2:
                raise RuntimeError(
                    f"Acquisition failed for {code}"
                ) from error

            time.sleep(2 ** attempt)


def acquire():
    result = {}

    with requests.Session() as session:
        for code, (name, _) in SERIES.items():
            print("Acquiring:", name)

            result[code] = fetch_series(session, code)

            print(
                "Observations:",
                len(result[code]["hist"])
            )

    validate_snapshot(result)

    return result


def write_atomic(payload):
    encoded = json.dumps(
        payload,
        indent=2,
        ensure_ascii=False,
        allow_nan=False
    )

    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=OUT.parent,
            prefix=".world_",
            suffix=".tmp",
            delete=False
        ) as handle:
            temporary = Path(handle.name)
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())

        os.chmod(temporary, 0o644)

        os.replace(temporary, OUT)

    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def must_fail(function, label):
    try:
        function()

    except (ValueError, KeyError, TypeError):
        print("PASS:", label)

    else:
        raise RuntimeError("TEST FAILED: " + label)


def self_test():
    from copy import deepcopy

    code = "IT.NET.USER.ZS"

    fixture = [
        {
            "page": 1,
            "pages": 1,
            "total": 3,
            "sourceid": "2",
            "lastupdated": "2026-01-01"
        },
        [
            {
                "indicator": {"id": code},
                "countryiso3code": "WLD",
                "date": "2023",
                "value": 72.5
            },
            {
                "indicator": {"id": code},
                "countryiso3code": "WLD",
                "date": "2022",
                "value": 0
            },
            {
                "indicator": {"id": code},
                "countryiso3code": "WLD",
                "date": "2024",
                "value": None
            }
        ]
    ]

    result = parse(code, fixture)

    require(
        result["hist"] == [[2022, 0], [2023, 72.5]],
        "Incorrect zero or missing-value handling"
    )

    print("PASS: Zero retained and missing observation excluded")

    bad = deepcopy(fixture)
    bad[1][1]["date"] = "2023"

    must_fail(
        lambda: parse(code, bad),
        "Duplicate observation rejected"
    )

    bad = deepcopy(fixture)
    bad[1][0]["countryiso3code"] = "USA"

    must_fail(
        lambda: parse(code, bad),
        "Non-global observation rejected"
    )

    bad = deepcopy(fixture)
    bad[0]["pages"] = 2

    must_fail(
        lambda: parse(code, bad),
        "Incomplete pagination rejected"
    )

    bad = deepcopy(fixture)
    bad[1][0]["value"] = 150

    must_fail(
        lambda: parse(code, bad),
        "Invalid internet percentage rejected"
    )

    bad = deepcopy(fixture)
    bad[1][0]["value"] = float("nan")

    must_fail(
        lambda: parse(code, bad),
        "Non-finite value rejected"
    )

    baseline = load_snapshot()
    validate_snapshot(baseline)

    missing = deepcopy(baseline)
    missing.pop(code)

    must_fail(
        lambda: validate_snapshot(missing),
        "Incomplete indicator coverage rejected"
    )

    historical = deepcopy(baseline)
    historical[code]["hist"] = historical[code]["hist"][-2:]

    if len(baseline[code]["hist"]) > 2:
        must_fail(
            lambda: compare_snapshots(baseline, historical),
            "Excessive historical coverage loss rejected"
        )

    print("PASS: Existing global aggregate snapshot")
    print("ALL GLOBAL AGGREGATE REGRESSION TESTS PASSED")
    print("No network requests or files modified.")


def report(data):
    summary = validate_snapshot(data)

    print(json.dumps(summary, indent=2))

    print("\nOFFICIAL WORLD AGGREGATES")

    for item in data.values():
        year, value = item["hist"][-1]

        print(
            f'{item["name"]}: {value:,.4f} '
            f'{item["unit"]} | Observation year: {year}'
        )


def main():
    parser = argparse.ArgumentParser()

    group = parser.add_mutually_exclusive_group()

    group.add_argument("--check-existing", action="store_true")
    group.add_argument("--self-test", action="store_true")
    group.add_argument("--dry-run", action="store_true")

    args = parser.parse_args()

    if args.self_test:
        self_test()
        return

    previous = load_snapshot()
    validate_snapshot(previous)

    if args.check_existing:
        report(previous)

        print(
            "Snapshot SHA-256:",
            hashlib.sha256(OUT.read_bytes()).hexdigest()
        )

        print("PASS: Existing snapshot integrity")
        print("No network requests or files modified.")
        return

    candidate = acquire()

    compare_snapshots(previous, candidate)

    report(candidate)

    if args.dry_run:
        print("DRY RUN PASSED. Existing dataset unchanged.")
        return

    write_atomic(candidate)

    validate_snapshot(load_snapshot())

    print("SUCCESS: All five global aggregates validated and updated")
    print("Paid API calls: 0")


if __name__ == "__main__":
    main()
