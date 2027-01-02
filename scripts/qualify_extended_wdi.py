"""
Global Economic Intelligence
Supplementary WDI scientific publication engine.
"""

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile

from datetime import datetime, timezone, timedelta
from pathlib import Path

import fetch_extended_wdi as engine


ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data/wdi_extended.json"

PUBLIC = ROOT / "docs/data/wdi_extended.json"

WITHHELD = {
    "EN.ATM.PM25.MC.M3": (
        "Additional IHME dataset-specific redistribution review required"
    )
}

APPROVED_CODES = set(engine.CATALOG) - set(WITHHELD)

LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"

TERMS_URL = "https://data.worldbank.org/summary-terms-of-use"

# These indicators represent bounded shares or proportions.
# Do not use this rule for debt, savings, credit or water withdrawal ratios.

BOUNDED_PERCENTAGES = {
    "SP.URB.TOTL.IN.ZS",
    "SP.RUR.TOTL.ZS",
    "SI.POV.DDAY",
    "SI.POV.NAHC",
    "SP.POP.65UP.TO.ZS",
    "SL.EMP.TOTL.SP.ZS",
    "SL.EMP.VULN.ZS",
    "SL.TLF.CACT.FE.ZS",
    "SH.XPD.OOPC.CH.ZS",
    "AG.LND.FRST.ZS",
    "IC.FRM.FEMO.ZS",
}


def require(condition, message):

    if not condition:

        raise ValueError(message)


def load(path):

    require(
        path.is_file(),
        f"Missing input: {path}"
    )

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def sha256(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def metadata_fingerprint(series):

    metadata = {
        key: series.get(key)
        for key in (
            "indicator_code",
            "official_name",
            "official_unit",
            "source_organization",
            "source_definition",
            "source_id",
        )
    }

    return hashlib.sha256(
        json.dumps(
            metadata,
            sort_keys=True,
            ensure_ascii=False
        ).encode("utf-8")
    ).hexdigest()


def check_quality(indicators):

    flags = []

    for code, series in indicators.items():

        for row in series["records"]:

            value = row["value"]

            if code in BOUNDED_PERCENTAGES:

                if value < -0.001 or value > 100.001:

                    flags.append({
                        "indicator": code,
                        **row,
                        "reason":
                            "Percentage outside expected range"
                    })

            if code in {
                "SP.DYN.TFRT.IN",
                "EN.POP.DNST",
                "SH.XPD.CHEX.GD.ZS",
                "ER.H2O.FWTL.ZS"
            }:

                if value < 0:

                    flags.append({
                        "indicator": code,
                        **row,
                        "reason":
                            "Negative value requires source review"
                    })

    urban = {
        (row["country_iso3"], row["year"]): row["value"]
        for row in indicators["SP.URB.TOTL.IN.ZS"]["records"]
    }

    rural = {
        (row["country_iso3"], row["year"]): row["value"]
        for row in indicators["SP.RUR.TOTL.ZS"]["records"]
    }

    common = urban.keys() & rural.keys()

    for iso, year in sorted(common):

        total = urban[(iso, year)] + rural[(iso, year)]

        if abs(total - 100) > 0.1:

            flags.append({
                "indicator": "urban_rural_population_consistency",
                "country_iso3": iso,
                "year": year,
                "value": total,
                "reason":
                    "Urban and rural population shares do not sum to 100"
            })

    return {
        "urban_rural_pairs_checked": len(common),
        "flagged_observations": len(flags),
        "flags": flags,
        "screening_status": (
            "review_required"
            if flags
            else "no_flags_under_current_rules"
        ),
        "automatic_data_deletion": False,
    }


def build():

    raw_hash = sha256(RAW)

    raw = load(RAW)

    economies = engine.country_universe()

    engine.validate(raw, economies)

    indicators = {}

    held = []

    covered = set()

    for code, series in raw["indicators"].items():

        if code in WITHHELD:

            held.append({
                "indicator_code": code,
                "official_name": series["official_name"],
                "observations": series["observations"],
                "reason": WITHHELD[code],
                "publication_status": "withheld",
                "source_url": series["source_url"],
            })

            continue

        require(
            code in APPROVED_CODES,
            f"Unreviewed indicator: {code}"
        )

        item = {
            **series,

            "redistribution_status":
                "candidate_under_published_wdi_license",

            "license": "CC-BY-4.0",

            "license_url": LICENSE_URL,

            "license_evidence_url": (
                "https://data.worldbank.org/indicator/" + code
            ),

            "metadata_sha256":
                metadata_fingerprint(series),

            "attribution": (
                "World Bank: World Development Indicators: "
                + (
                    series.get("source_organization")
                    or "See original indicator metadata"
                )
            ),
        }

        indicators[code] = item

        covered.update(
            row["country_iso3"]
            for row in item["records"]
        )

    require(
        set(indicators) == APPROVED_CODES,
        "Public candidate catalog mismatch"
    )

    quality = check_quality(indicators)

    result = {
        "schema_version": "1.0.0",

        "provider": "World Bank WDI",

        "retrieved_utc": raw["retrieved_utc"],

        "country_universe_sha256":
            raw["country_universe_sha256"],

        "source_snapshot_sha256": raw_hash,

        "summary": {
            "indicators": len(indicators),

            "observations": sum(
                item["observations"]
                for item in indicators.values()
            ),

            "economies": len(covered),

            "withheld_indicators": len(held),

            "withheld_observations": sum(
                item["observations"]
                for item in held
            ),
        },

        "indicators": indicators,

        "withheld": held,

        "quality": quality,

        "source_terms": TERMS_URL,

        "license_notice": (
            "Review original indicator metadata and attribution. "
            "The World Bank does not endorse this platform."
        ),

        "publication_status":
            "locally_qualified_candidate_pending_release_approval",

        "scientific_limitations": [
            "National poverty lines differ across countries.",
            "ILO modeled observations are not direct survey counts.",
            "Poverty thresholds and PPP base years can change.",
            "Enterprise survey coverage is irregular.",
            "Observation dates are not retrieval dates.",
            "No missing values are automatically imputed.",
        ],

        "paid_api_calls": 0
    }

    require(
        sha256(RAW) == raw_hash,
        "Raw supplementary snapshot changed during qualification"
    )

    return result


def validate_public(result):

    economies = set(engine.country_universe())

    require(
        result["country_universe_sha256"]
        == engine.universe_hash(economies),
        "Public snapshot country universe mismatch"
    )

    require(
        set(result["indicators"]) == APPROVED_CODES,
        "Public indicator catalog mismatch"
    )

    require(
        not set(result["indicators"]).intersection(WITHHELD),
        "Withheld indicator present in public dataset"
    )

    observations = 0

    covered = set()

    for code, series in result["indicators"].items():

        require(
            series["license"] == "CC-BY-4.0"
            and bool(series["attribution"]),
            f"License or attribution missing: {code}"
        )

        require(
            series["metadata_sha256"]
            == metadata_fingerprint(series),
            f"Metadata fingerprint mismatch: {code}"
        )

        require(
            series["indicator_code"] == code
            and series["source_id"] == 2,
            f"Indicator identity mismatch: {code}"
        )

        keys = set()

        series_economies = set()

        for row in series["records"]:

            key = (row["country_iso3"], row["year"])

            require(
                row["country_iso3"] in economies
                and key not in keys,
                f"Invalid country-year: {code} {key}"
            )

            require(
                engine.START_YEAR <= row["year"]
                <= datetime.now(timezone.utc).year - 1,
                f"Invalid observation year: {code}"
            )

            require(
                math.isfinite(row["value"]),
                f"Non-finite observation: {code}"
            )

            keys.add(key)

            series_economies.add(row["country_iso3"])

        require(
            len(keys) == series["observations"],
            f"Observation count mismatch: {code}"
        )

        require(
            len(series_economies) == series["economies"],
            f"Economy coverage mismatch: {code}"
        )

        observations += len(keys)

        covered.update(series_economies)

    require(
        result["summary"]["indicators"] == len(APPROVED_CODES)
        and result["summary"]["observations"] == observations,
        "Combined public coverage mismatch"
    )

    require(
        result["summary"]["economies"] == len(covered),
        "Combined public economy coverage mismatch"
    )

    require(
        {row["indicator_code"] for row in result["withheld"]}
        == set(WITHHELD),
        "Withheld indicator summary mismatch"
    )

    require(
        result["quality"] == check_quality(result["indicators"]),
        "Scientific quality assessment mismatch"
    )

    json.dumps(result, allow_nan=False)


def write():

    result = build()

    validate_public(result)

    if PUBLIC.exists():

        previous = load(PUBLIC)

        validate_public(previous)

        for code, series in result["indicators"].items():

            old = previous["indicators"][code]

            require(
                old["metadata_sha256"]
                == series["metadata_sha256"],
                f"Source definition changed: {code}. Review required."
            )

            require(
                series["observations"]
                >= old["observations"] * 0.85,
                f"Excessive public coverage loss: {code}"
            )

    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=PUBLIC.parent,
        delete=False,
    ) as handle:

        temporary = Path(handle.name)

        json.dump(
            result,
            handle,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )

        handle.write("\n")

    try:

        os.chmod(temporary, 0o644)

        os.replace(temporary, PUBLIC)

    finally:

        temporary.unlink(missing_ok=True)

    print("SUCCESS: Supplementary public candidate generated.")

    print(json.dumps(result["summary"], indent=2))

    print(json.dumps({
        key: value
        for key, value in result["quality"].items()
        if key != "flags"
    }, indent=2))

    print("Raw supplementary snapshot preserved.")
    print("Paid API calls: 0.")
    print("No production deployment.")


def verify():

    result = load(PUBLIC)

    validate_public(result)

    if RAW.exists():

        require(
            result["source_snapshot_sha256"] == sha256(RAW),
            "Raw supplementary snapshot has changed"
        )

        require(
            result == build(),
            "Public candidate differs from current raw snapshot"
        )

    print("PASS: Public supplementary data independently verified.")

    print(json.dumps(result["summary"], indent=2))


def automatic():

    if PUBLIC.exists():

        result = load(PUBLIC)

        validate_public(result)

        age = (
            datetime.now(timezone.utc)
            - datetime.fromisoformat(result["retrieved_utc"])
        )

        require(
            age >= timedelta(0),
            "Invalid future retrieval timestamp"
        )

        if age < timedelta(days=engine.CACHE_DAYS):

            if RAW.exists():

                if result["source_snapshot_sha256"] != sha256(RAW):

                    write()

                    return

            print("PASS: Public supplementary snapshot is current.")

            print("SKIP: No additional network requests.")

            return

    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/fetch_extended_wdi.py"),
            "--auto",
        ],
        cwd=ROOT,
        check=True,
    )

    write()


def main():

    parser = argparse.ArgumentParser()

    mode = parser.add_mutually_exclusive_group(required=True)

    mode.add_argument("--write", action="store_true")
    mode.add_argument("--verify-existing", action="store_true")
    mode.add_argument("--auto", action="store_true")

    args = parser.parse_args()

    if args.write:

        write()

    elif args.verify_existing:

        verify()

    elif args.auto:

        automatic()


if __name__ == "__main__":
    main()
