"""
Global Economic Intelligence
Supplementary World Development Indicators acquisition engine.

Preserves the canonical 50-indicator dataset.
No API key required.
No public redistribution enabled at installation.
"""

import argparse
import hashlib
import json
import math
import os
import tempfile
import time

from datetime import datetime, timezone, timedelta
from pathlib import Path

import pandas as pd
import requests


ROOT = Path(__file__).resolve().parents[1]

BASE_DATA = ROOT / "data/clean_indicators.parquet"

OUTPUT = ROOT / "data/wdi_extended.json"

API = "https://api.worldbank.org/v2"

START_YEAR = 1990

CACHE_DAYS = 30

CATALOG = {
    "SP.URB.TOTL.IN.ZS": ["R", "O"],
    "SP.RUR.TOTL.ZS": ["R", "Q"],
    "EN.POP.DNST": ["R", "J"],
    "SI.POV.DDAY": ["I", "O"],
    "SI.POV.NAHC": ["I", "O"],
    "SP.DYN.TFRT.IN": ["J", "I"],
    "SP.POP.65UP.TO.ZS": ["J", "H"],
    "SL.EMP.TOTL.SP.ZS": ["J"],
    "SL.EMP.VULN.ZS": ["J", "O"],
    "SL.TLF.CACT.FE.ZS": ["J"],
    "SH.XPD.CHEX.GD.ZS": ["I", "H"],
    "SH.XPD.OOPC.CH.ZS": ["I", "H"],
    "FS.AST.PRVT.GD.ZS": ["G", "E"],
    "NE.GDI.TOTL.ZS": ["E", "O"],
    "NY.GDS.TOTL.ZS": ["E"],
    "NE.CON.PRVT.ZS": ["D", "E"],
    "AG.LND.FRST.ZS": ["Q"],
    "ER.H2O.FWTL.ZS": ["Q"],
    "EN.ATM.PM25.MC.M3": ["Q", "I"],
    "IC.FRM.FEMO.ZS": ["M", "L", "J"],
}

SESSION = requests.Session()

SESSION.headers.update({
    "User-Agent": "Global-Economic-Intelligence/1.0",
    "Accept": "application/json",
})

NETWORK_REQUESTS = 0


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def country_universe():

    df = pd.read_parquet(
        BASE_DATA,
        columns=["country_iso3", "indicator_code"],
    )

    economies = sorted(
        df["country_iso3"].unique().tolist()
    )

    existing = set(df["indicator_code"].unique())

    require(
        not existing.intersection(CATALOG),
        "Extended catalog duplicates canonical indicators",
    )

    require(
        len(economies) >= 190,
        "Unexpectedly small canonical economy universe",
    )

    return economies


def universe_hash(economies):

    return hashlib.sha256(
        json.dumps(sorted(economies)).encode("utf-8")
    ).hexdigest()


def request_json(endpoint, params):

    global NETWORK_REQUESTS

    for attempt in range(3):

        NETWORK_REQUESTS += 1

        try:

            response = SESSION.get(
                API + endpoint,
                params=params,
                timeout=(15, 90),
                allow_redirects=False,
            )

            if response.status_code == 429:

                delay = response.headers.get("Retry-After", "5")

                try:
                    delay = int(delay)
                except ValueError:
                    delay = 5

                if delay > 60:
                    raise RuntimeError(
                        "Provider requests extended cooldown"
                    )

                if attempt < 2:
                    time.sleep(max(1, delay))
                    continue

            if response.status_code in (500, 502, 503, 504):

                if attempt < 2:
                    time.sleep(2 ** attempt)
                    continue

            response.raise_for_status()

            require(
                response.status_code == 200,
                "Unexpected HTTP status",
            )

            return response.json()

        except (requests.Timeout, requests.ConnectionError):

            if attempt == 2:
                raise

            time.sleep(2 ** attempt)

    raise RuntimeError("World Bank request failed")


def unpack(payload):

    require(
        isinstance(payload, list)
        and len(payload) == 2
        and isinstance(payload[0], dict)
        and isinstance(payload[1], list),
        "Unexpected World Bank response structure",
    )

    return payload[0], payload[1]


def metadata(code):

    payload = request_json(
        "/indicator/" + code,
        {
            "format": "json",
            "source": 2,
            "per_page": 100,
        },
    )

    _, records = unpack(payload)

    matches = [
        row for row in records
        if row.get("id") == code
        and str(row.get("source", {}).get("id")) == "2"
    ]

    require(
        len(matches) == 1,
        f"Could not uniquely verify WDI metadata: {code}",
    )

    item = matches[0]

    require(
        bool(item.get("name")),
        f"Missing official indicator name: {code}",
    )

    return {
        "indicator_code": code,
        "official_name": item["name"],
        "official_unit": item.get("unit") or None,
        "source_organization": item.get("sourceOrganization") or None,
        "source_definition": item.get("sourceNote") or None,
        "source_id": 2,
        "jel_mapping": CATALOG[code],
        "source_url":
            "https://data.worldbank.org/indicator/" + code,
        "redistribution_status": "metadata_and_license_review_required",
    }


def fetch_indicator(code, economies):

    meta = metadata(code)

    accepted = set(economies)

    end_year = datetime.now(timezone.utc).year - 1

    rows = []

    seen = set()

    page = 1

    expected_pages = None

    expected_total = None

    returned = 0

    source_updated = set()

    while True:

        payload = request_json(
            "/country/all/indicator/" + code,
            {
                "format": "json",
                "source": 2,
                "date": f"{START_YEAR}:{end_year}",
                "per_page": 5000,
                "page": page,
                "footnote": "y",
            },
        )

        info, records = unpack(payload)

        pages = int(info["pages"])

        total = int(info["total"])

        require(
            int(info["page"]) == page,
            f"Incorrect response page for {code}",
        )

        require(
            1 <= pages <= 30,
            f"Unexpected page count for {code}",
        )

        if expected_pages is None:

            expected_pages = pages
            expected_total = total

        require(
            pages == expected_pages
            and total == expected_total,
            f"Source pagination changed for {code}",
        )

        if info.get("lastupdated"):
            source_updated.add(info["lastupdated"])

        returned += len(records)

        for item in records:

            require(
                item.get("indicator", {}).get("id") == code,
                f"Indicator mismatch: {code}",
            )

            iso = item.get("countryiso3code")

            if iso not in accepted:
                continue

            year = int(item["date"])

            require(
                START_YEAR <= year <= end_year,
                f"Unexpected observation year: {year}",
            )

            key = (iso, year)

            require(
                key not in seen,
                f"Duplicate country-year: {code} {key}",
            )

            seen.add(key)

            if item.get("value") is None:
                continue

            value = float(item["value"])

            require(
                math.isfinite(value),
                f"Non-finite observation: {code} {key}",
            )

            row = {
                "country_iso3": iso,
                "year": year,
                "value": value,
            }

            if item.get("footnote"):
                row["source_footnote"] = item["footnote"]

            if item.get("obs_status"):
                row["source_observation_status"] = item["obs_status"]

            rows.append(row)

        if page >= pages:
            break

        page += 1

        time.sleep(0.3)

    require(
        returned == expected_total,
        f"Pagination record count mismatch: {code}",
    )

    require(
        len(source_updated) <= 1,
        f"Source update date changed during acquisition: {code}",
    )

    rows.sort(
        key=lambda row: (
            row["country_iso3"],
            row["year"],
        )
    )

    countries = {
        row["country_iso3"] for row in rows
    }

    require(
        len(countries) >= 10 and len(rows) >= 30,
        f"Insufficient supplementary coverage: {code}",
    )

    meta.update({
        "observations": len(rows),
        "economies": len(countries),
        "first_year": min(row["year"] for row in rows),
        "last_year": max(row["year"] for row in rows),
        "provider_last_updated": (
            next(iter(source_updated))
            if source_updated else None
        ),
        "records": rows,
    })

    return meta


def validate(snapshot, economies):

    require(
        set(snapshot["indicators"]) == set(CATALOG),
        "Extended indicator catalog mismatch",
    )

    require(
        snapshot["country_universe_sha256"]
        == universe_hash(economies),
        "Economy universe mismatch",
    )

    allowed = set(economies)

    total = 0

    covered = set()

    for code, series in snapshot["indicators"].items():

        require(
            series["indicator_code"] == code
            and series["source_id"] == 2,
            f"Indicator identity mismatch: {code}",
        )

        rows = series["records"]

        keys = set()

        countries = set()

        require(
            len(rows) == series["observations"],
            f"Observation count mismatch: {code}",
        )

        for row in rows:

            iso = row["country_iso3"]

            key = (iso, row["year"])

            require(
                iso in allowed and key not in keys,
                f"Invalid or duplicate observation: {code} {key}",
            )

            require(
                START_YEAR <= row["year"]
                <= datetime.now(timezone.utc).year - 1,
                f"Invalid observation year: {code}",
            )

            require(
                math.isfinite(row["value"]),
                f"Invalid observation value: {code}",
            )

            keys.add(key)
            countries.add(iso)

        require(
            len(countries) == series["economies"]
            and len(countries) >= 10
            and len(rows) >= 30,
            f"Coverage mismatch: {code}",
        )

        require(
            series["first_year"] == min(row["year"] for row in rows)
            and series["last_year"] == max(row["year"] for row in rows),
            f"Year coverage mismatch: {code}",
        )

        covered.update(countries)

        total += len(rows)

    require(
        total == snapshot["summary"]["observations"],
        "Combined observation count mismatch",
    )

    require(
        len(covered) == snapshot["summary"]["economies"],
        "Combined economy coverage mismatch",
    )

    json.dumps(snapshot, allow_nan=False)

    return {
        "indicators": len(CATALOG),
        "observations": total,
        "economies": len(covered),
    }


def atomic_write(snapshot):

    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=OUTPUT.parent,
        delete=False,
    ) as handle:

        temp = Path(handle.name)

        json.dump(
            snapshot,
            handle,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
        )

        handle.write("\n")

    try:

        os.replace(temp, OUTPUT)

    finally:

        temp.unlink(missing_ok=True)


def load_existing():

    return json.loads(
        OUTPUT.read_text(encoding="utf-8")
    )


def refresh(economies, write):

    baseline_hash = sha256(BASE_DATA)

    indicators = {}

    covered = set()

    for code in CATALOG:

        print("\nFetching:", code, flush=True)

        series = fetch_indicator(code, economies)

        indicators[code] = series

        for row in series["records"]:
            covered.add(row["country_iso3"])

        print(
            series["official_name"],
            "| Observations:", series["observations"],
            "| Economies:", series["economies"],
            "| Years:", series["first_year"], "-", series["last_year"],
            flush=True,
        )

    snapshot = {
        "schema_version": "1.0.0",
        "provider": "World Bank WDI",
        "source_id": 2,
        "retrieved_utc": datetime.now(
            timezone.utc
        ).isoformat(),

        "country_universe_sha256":
            universe_hash(economies),

        "summary": {
            "indicators": len(indicators),
            "observations": sum(
                item["observations"]
                for item in indicators.values()
            ),
            "economies": len(covered),
        },

        "indicators": indicators,

        "source_terms":
            "https://data.worldbank.org/summary-terms-of-use",

        "publication_status":
            "local_validation_and_license_review_required",

        "network_requests": NETWORK_REQUESTS,

        "paid_api_calls": 0,
    }

    validate(snapshot, economies)

    require(
        sha256(BASE_DATA) == baseline_hash,
        "Canonical economic dataset changed during acquisition",
    )

    if OUTPUT.exists():

        previous = load_existing()

        validate(previous, economies)

        for code, series in indicators.items():

            old_count = previous["indicators"][code]["observations"]

            require(
                series["observations"] >= old_count * 0.85,
                f"Excessive coverage loss: {code}",
            )

    print("\nSCIENTIFIC EXTENDED DATA SUMMARY")

    print(json.dumps(snapshot["summary"], indent=2))

    if write:

        atomic_write(snapshot)

        print("SUCCESS: Supplementary WDI snapshot saved.")

    else:

        print("DRY RUN PASSED. No dataset changed.")

    print("Canonical 50-indicator dataset preserved.")
    print("Network requests:", NETWORK_REQUESTS)
    print("Paid API calls: 0")
    print("Public redistribution not enabled.")


def self_test(economies):

    require(
        len(CATALOG) == 20,
        "Unexpected supplementary catalog size",
    )

    print("PASS: 20 nonduplicated supplementary indicator codes")

    try:
        unpack({"unexpected": True})
    except ValueError:
        print("PASS: Malformed response rejected")
    else:
        raise AssertionError("Malformed response accepted")

    fixture = {
        "indicators": {},
        "country_universe_sha256": universe_hash(economies),
    }

    try:
        validate(fixture, economies)
    except ValueError:
        print("PASS: Incomplete catalog rejected")
    else:
        raise AssertionError("Incomplete catalog accepted")

    require(
        universe_hash(economies)
        == universe_hash(list(reversed(economies))),
        "Country ordering fingerprint test failed",
    )

    print("PASS: Economy universe fingerprint")
    print("ALL SUPPLEMENTARY DATA SELF-TESTS PASSED")
    print("No network requests or dataset changes.")


def main():

    parser = argparse.ArgumentParser()

    mode = parser.add_mutually_exclusive_group(
        required=True
    )

    for flag in [
        "--self-test",
        "--dry-run",
        "--refresh",
        "--auto",
        "--verify-existing",
    ]:
        mode.add_argument(flag, action="store_true")

    args = parser.parse_args()

    economies = country_universe()

    if args.self_test:

        self_test(economies)

    elif args.verify_existing:

        print(json.dumps(
            validate(load_existing(), economies),
            indent=2,
        ))

        print("PASS: Supplementary data verified")

    elif args.dry_run:

        refresh(economies, write=False)

    elif args.refresh:

        refresh(economies, write=True)

    elif args.auto:

        if OUTPUT.exists():

            snapshot = load_existing()

            validate(snapshot, economies)

            age = (
                datetime.now(timezone.utc)
                - datetime.fromisoformat(snapshot["retrieved_utc"])
            )

            require(
                age >= timedelta(0),
                "Snapshot retrieval time is unexpectedly in the future",
            )

            if age < timedelta(days=CACHE_DAYS):

                print("PASS: Valid supplementary snapshot is current.")

                print("SKIP: Monthly data refresh not required.")

                return

        refresh(economies, write=True)


if __name__ == "__main__":
    main()
