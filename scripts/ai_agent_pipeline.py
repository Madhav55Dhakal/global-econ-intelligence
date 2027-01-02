
"""Evidence-grounded autonomous Economist intelligence engine.

Operating mode:
    Deterministic statistical synthesis.
    No external language-model dependency.
    No network calls.
    No paid API calls.
"""

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile

from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DATASET = ROOT / "data/clean_indicators.parquet"
BRIEFING = ROOT / "data/daily_briefing.json"
PORTAL = ROOT / "docs/data/portal_data.json"
OUTPUT = ROOT / "docs/data/ai_insights.json"

NPT = timezone(timedelta(hours=5, minutes=45))
LIMIT = 50_000_000

CORE_INDICATORS = {
    "NY.GDP.MKTP.KD.ZG": "Real GDP growth (%)",
    "FP.CPI.TOTL.ZG": "Consumer price inflation (%)",
    "SL.UEM.TOTL.ZS": "Unemployment rate (%)",
    "BX.TRF.PWKR.DT.GD.ZS": "Remittance inflows (% of GDP)",
    "NY.GDP.PCAP.CD": "GDP per capita (current US$)"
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


def load_json(path):
    require(path.is_file(), "Missing input: " + str(path))
    require(path.stat().st_size <= LIMIT, "JSON input too large")

    return json.loads(
        path.read_text(encoding="utf-8"),
        parse_constant=reject_constant,
        object_pairs_hook=unique_object
    )


def digest(path):
    sha = hashlib.sha256()

    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            sha.update(block)

    return sha.hexdigest()


def finite(value):
    return (
        type(value) in (float, int)
        and math.isfinite(value)
    )


def validate_inputs():
    print("Running independent upstream scientific checks...")

    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/export_web_data.py"),
            "--verify-existing"
        ],
        cwd=ROOT,
        check=True,
        timeout=180
    )

    briefing = load_json(BRIEFING)
    portal = load_json(PORTAL)
    dataset_hash = digest(DATASET)

    require(
        briefing.get("dataset_sha256") == dataset_hash,
        "Briefing dataset hash mismatch"
    )

    require(
        briefing.get("paid_api_calls") == 0,
        "Upstream briefing did not declare zero paid API calls"
    )

    require(
        portal.get("briefing", {}).get("dataset_sha256")
        == dataset_hash,
        "Portal briefing dataset hash mismatch"
    )

    return briefing, portal, dataset_hash


def historical_values(portal, indicator, country):
    record = (
        portal.get("series", {})
        .get(indicator, {})
        .get(country, {})
    )

    history = record.get("hist", [])
    result = {}

    for row in history:
        require(
            isinstance(row, list) and len(row) == 2,
            "Invalid historical observation"
        )

        year, value = row

        require(type(year) is int, "Invalid observation year")
        require(finite(value), "Non-finite observation")
        require(year not in result, "Duplicate observation year")

        result[year] = value

    return result


def common_year_comparison(portal, indicator, countries):
    require(len(countries) >= 2, "Comparison needs two economies")
    require(
        len(set(countries)) == len(countries),
        "Duplicate economy in comparison"
    )

    histories = {
        country: historical_values(portal, indicator, country)
        for country in countries
    }

    common = set.intersection(
        *(set(history) for history in histories.values())
    )

    if not common:
        return None

    year = max(common)

    return {
        "indicator": indicator,
        "label": CORE_INDICATORS.get(indicator, indicator),
        "year": year,
        "values": {
            country: histories[country][year]
            for country in countries
        },
        "source": "World Bank World Development Indicators",
        "source_url": (
            "https://data.worldbank.org/indicator/" + indicator
        ),
        "method": "Latest common historical observation year"
    }


def make_result(briefing, portal, dataset_hash):
    require(
        briefing.get("dataset_sha256") == dataset_hash,
        "Dataset provenance mismatch"
    )

    coverage = briefing["coverage"]
    meta = portal["meta"]

    for field, portal_field in (
        ("records", "total_records"),
        ("economies", "total_countries"),
        ("indicators", "total_indicators")
    ):
        require(
            type(coverage[field]) is int
            and coverage[field] > 0,
            "Invalid coverage: " + field
        )

        require(
            coverage[field] == meta[portal_field],
            "Coverage mismatch: " + field
        )

    pulse = briefing.get("executive_pulse")

    require(
        isinstance(pulse, list)
        and len(pulse) >= 3
        and all(
            isinstance(item, str)
            and 0 < len(item) <= 2000
            for item in pulse
        ),
        "Invalid scientific executive pulse"
    )

    comparisons = []

    for indicator in CORE_INDICATORS:
        comparison = common_year_comparison(
            portal,
            indicator,
            ["NPL", "IND"]
        )

        if comparison is not None:
            comparisons.append(comparison)

    regional_sentences = []

    for item in comparisons:
        year = item["year"]
        values = item["values"]

        regional_sentences.append(
            f'{item["label"]}, {year}: '
            f'Nepal {values["NPL"]:,.2f}; '
            f'India {values["IND"]:,.2f}.'
        )

    regional_summary = " ".join(regional_sentences)

    if not regional_summary:
        regional_summary = (
            "No common-year observations were available "
            "for the selected Nepal and India indicators."
        )

    return {
        "schema_version": "2.0",
        "mode": "Deterministic Verified Economist",
        "generated_npt": datetime.now(NPT).strftime(
            "%Y-%m-%d %H:%M NPT"
        ),
        "source_updated_utc": meta.get(
            "last_updated_utc"
        ),
        "executive_brief": " ".join(pulse[:3]),
        "south_asia_pulse": regional_summary,
        "risk_alerts": [],
        "risk_assessment": {
            "status": "not_assessed",
            "reason": (
                "Formal risk classifications require "
                "validated risk models and thresholds."
            )
        },
        "coverage": coverage,
        "comparisons": comparisons,
        "provenance": {
            "dataset_sha256": dataset_hash,
            "source": "World Bank WDI",
            "source_url": "https://data.worldbank.org/",
            "validated_upstream": True
        },
        "methodology": {
            "analysis_type": "descriptive statistical synthesis",
            "global_summary": (
                "Uses independently validated briefing statistics."
            ),
            "country_comparisons": (
                "Same indicator and same observation year."
            ),
            "missing_data": (
                "Never replaces missing observations with zero."
            ),
            "causality": "No causal inference performed.",
            "forecasts": "No forecasts generated.",
            "market_data": (
                "Excluded pending independent source qualification."
            ),
            "imf_data": (
                "Excluded pending observation-status qualification."
            )
        },
        "data_quality": {
            "integrity_verified": True,
            "historical_data": True,
            "economic_release_lags_apply": True,
            "language_model_used": False
        },
        "paid_api_calls": 0,
        "network_requests": 0
    }


def write_atomic(path, payload):
    serialized = json.dumps(
        payload,
        ensure_ascii=False,
        indent=2,
        allow_nan=False
    )

    path.parent.mkdir(parents=True, exist_ok=True)

    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=".ai_insights_",
            suffix=".tmp",
            delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(serialized)
            stream.flush()
            os.fsync(stream.fileno())

        os.chmod(temporary, 0o644)
        os.replace(temporary, path)

    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def expect_failure(function, label):
    try:
        function()
    except ValueError:
        print("PASS:", label)
    else:
        raise RuntimeError("TEST FAILED: " + label)


def self_test():
    fixture = {
        "series": {
            "TEST": {
                "NPL": {
                    "hist": [[2023, 0], [2024, -1.3]]
                },
                "IND": {
                    "hist": [[2023, 5], [2025, 6]]
                },
                "USA": {
                    "hist": [[2022, 2]]
                },
                "BAD": {
                    "hist": [[2023, float("nan")]]
                },
                "DUP": {
                    "hist": [[2023, 1], [2023, 2]]
                }
            }
        }
    }

    comparison = common_year_comparison(
        fixture, "TEST", ["NPL", "IND"]
    )

    require(comparison["year"] == 2023, "Wrong common year")
    require(comparison["values"]["NPL"] == 0, "Zero lost")
    require(comparison["values"]["IND"] == 5, "Wrong value")

    print("PASS: Same-year comparison and genuine zero")

    require(
        common_year_comparison(
            fixture, "TEST", ["NPL", "USA"]
        ) is None,
        "Missing common year incorrectly substituted"
    )

    print("PASS: No fabricated common year")

    require(
        historical_values(fixture, "TEST", "NPL")[2024] == -1.3,
        "Negative value lost"
    )

    print("PASS: Negative economic observations preserved")

    expect_failure(
        lambda: historical_values(fixture, "TEST", "BAD"),
        "Non-finite numbers rejected"
    )

    expect_failure(
        lambda: historical_values(fixture, "TEST", "DUP"),
        "Duplicate years rejected"
    )

    expect_failure(
        lambda: common_year_comparison(
            fixture, "TEST", ["NPL", "NPL"]
        ),
        "Repeated economy rejected"
    )

    expect_failure(
        lambda: make_result(
            {"dataset_sha256": "incorrect"}, {}, "expected"
        ),
        "Incorrect dataset hash rejected"
    )


def verify_output(expected):
    existing = load_json(OUTPUT)

    timestamp = existing.pop("generated_npt", None)
    expected = dict(expected)
    expected.pop("generated_npt", None)

    require(
        isinstance(timestamp, str)
        and re.fullmatch(
            r"\d{4}-\d{2}-\d{2} \d{2}:\d{2} NPT",
            timestamp
        ),
        "Invalid generation timestamp"
    )

    require(
        existing == expected,
        "Existing intelligence output differs from verified inputs"
    )

    print("PASS: Existing intelligence output verified")


def main():
    parser = argparse.ArgumentParser()

    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--self-test", action="store_true")
    modes.add_argument("--preview", action="store_true")
    modes.add_argument("--verify-existing", action="store_true")

    args = parser.parse_args()

    if args.self_test:
        self_test()

    briefing, portal, dataset_hash = validate_inputs()

    result = make_result(
        briefing,
        portal,
        dataset_hash
    )

    json.dumps(result, allow_nan=False)

    require(
        result["paid_api_calls"] == 0,
        "Paid API usage is prohibited"
    )

    if args.verify_existing:
        verify_output(result)

    elif args.self_test:
        print("PASS: Real economic input coverage")
        print("PASS: Evidence-grounded intelligence generation")
        print("PASS: Zero paid API calls")
        print("ALL ECONOMIST REGRESSION TESTS PASSED")
        print("No files modified.")

    elif args.preview:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        print("PREVIEW PASSED. No files modified.")

    else:
        write_atomic(OUTPUT, result)
        verify_output(result)

        print("SUCCESS: Economist intelligence generated")
        print("Output:", OUTPUT.relative_to(ROOT))
        print("Paid API calls: 0")


if __name__ == "__main__":
    main()
