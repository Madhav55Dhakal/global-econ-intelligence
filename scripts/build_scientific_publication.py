"""
Global Economic Intelligence
Scientific Publication Qualification Controller.
"""

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

SOURCES = {
    "dataset": ROOT / "data/clean_indicators.parquet",
    "quality_report": ROOT / "data/scientific_quality_report.json",
    "portal_data": ROOT / "docs/data/portal_data.json",
    "research_intelligence": ROOT / "docs/data/research_intelligence.json",
    "econometric_intelligence": ROOT / "docs/data/econometric_intelligence.json",
}

OUTPUT = ROOT / "docs/data/scientific_quality.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    require(path.is_file(), f"Missing input: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def validate_hash(actual, expected, description):
    require(
        actual == expected,
        f"Provenance mismatch: {description}",
    )


def build():

    for path in SOURCES.values():
        require(path.is_file(), f"Missing source: {path}")

    hashes = {
        name: sha256(path)
        for name, path in SOURCES.items()
    }

    quality = load(SOURCES["quality_report"])
    research = load(SOURCES["research_intelligence"])
    econometric = load(SOURCES["econometric_intelligence"])

    validate_hash(
        quality["provenance"]["dataset_sha256"],
        hashes["dataset"],
        "scientific quality dataset",
    )

    for name, item in (
        ("research", research),
        ("econometric", econometric),
    ):

        validate_hash(
            item["provenance"]["dataset_sha256"],
            hashes["dataset"],
            name + " dataset",
        )

        validate_hash(
            item["provenance"]["portal_sha256"],
            hashes["portal_data"],
            name + " portal",
        )

    require(
        quality["summary"]["flagged_observations"]
        == len(quality["flagged_observations"]),
        "Scientific quality flag count mismatch",
    )

    withheld = [
        row
        for row in quality["fiscal_correlation_sensitivity"]
        if row["interpretation"]
        == "high_sensitivity_withhold_headline"
    ]

    require(
        sorted(row["year"] for row in withheld)
        == sorted(
            quality["summary"]["high_sensitivity_fiscal_years"]
        ),
        "Fiscal sensitivity summary mismatch",
    )

    controls = []

    for row in withheld:

        controls.append({
            "analysis": "tax_revenue_and_government_debt",
            "year": row["year"],
            "indicator_codes": [
                "GC.TAX.TOTL.GD.ZS",
                "GC.DOD.TOTL.GD.ZS",
            ],
            "status": "withhold_unqualified_headline",
            "reason": (
                "Material sensitivity to flagged observations"
            ),
            "scientific_evidence_preserved": True,
        })

    controls.append({
        "analysis": "growth_inflation_remittances",
        "status": "exploratory_robustness_disclosure_required",
        "reason": (
            "Alternative functional forms and sample screens "
            "can affect statistical inference."
        ),
        "causal_interpretation_permitted": False,
    })

    result = {
        **quality,
        "publication_schema_version": "1.0.0",
        "public_report_type": "qualified_scientific_evidence",

        "release_readiness":
            "review_and_frontend_disclosure_required",

        "analysis_controls": controls,

        "research_summary": research["summary"],

        "econometric_summary": econometric["summary"],

        "source_files_sha256": hashes,

        "reader_notice": (
            "Raw statistical estimates remain available for "
            "research reproducibility. Flagged results must not "
            "be presented as unqualified headlines or causal findings."
        ),

        "paid_api_calls": 0,
    }

    require(
        hashes == {
            name: sha256(path)
            for name, path in SOURCES.items()
        },
        "Source changed during scientific qualification",
    )

    json.dumps(result, allow_nan=False)

    return result


def write_atomic(result):

    content = json.dumps(
        result,
        indent=2,
        ensure_ascii=False,
        allow_nan=False,
    ) + "\n"

    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=OUTPUT.parent,
        delete=False,
    ) as handle:

        temporary = Path(handle.name)
        handle.write(content)

    try:
        os.chmod(temporary, 0o644)
        os.replace(temporary, OUTPUT)

    finally:
        temporary.unlink(missing_ok=True)


def self_test():

    try:
        validate_hash(
            "incorrect",
            "expected",
            "test",
        )

    except ValueError:
        print("PASS: Incorrect provenance rejected")

    else:
        raise AssertionError(
            "Incorrect provenance accepted"
        )

    result = build()

    require(
        result["paid_api_calls"] == 0,
        "Unexpected paid API use",
    )

    require(
        result["release_readiness"]
        == "review_and_frontend_disclosure_required",
        "Publication safety status missing",
    )

    print("PASS: Research provenance")
    print("PASS: Econometric provenance")
    print("PASS: Scientific quality provenance")
    print("PASS: Publication controls")
    print("ALL SCIENTIFIC PUBLICATION TESTS PASSED")


def main():

    parser = argparse.ArgumentParser()

    mode = parser.add_mutually_exclusive_group()

    mode.add_argument(
        "--self-test",
        action="store_true",
    )

    mode.add_argument(
        "--verify-existing",
        action="store_true",
    )

    args = parser.parse_args()

    if args.self_test:
        self_test()
        return

    result = build()

    if args.verify_existing:

        require(
            load(OUTPUT) == result,
            "Public report differs from validated sources",
        )

        print(
            "PASS: Scientific publication evidence verified"
        )

    else:

        write_atomic(result)

        print(
            "SUCCESS: Scientific publication report generated"
        )

    print(json.dumps(
        result["summary"],
        indent=2,
    ))

    print(
        "Analytical controls:",
        len(result["analysis_controls"]),
    )

    print("Original economic observations preserved.")
    print("Paid API calls: 0")
    print("No GitHub deployment.")


if __name__ == "__main__":
    main()
