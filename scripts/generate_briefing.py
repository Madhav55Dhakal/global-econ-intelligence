
"""Deterministic, source-linked economic briefing without paid APIs."""

import argparse
import hashlib
import io
import json
import math
import os
import tempfile

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

PARQUET_PATH = Path("data/clean_indicators.parquet")
CONFIG_PATH = Path("config/indicators.json")
AUDIT_PATH = Path("data/audit_log.json")
OUTPUT_BRIEFING = Path("data/daily_briefing.json")

# Preserve the existing public website's six briefing domains.

DOMAIN_CODES = {

    "Macroeconomics": [
        "NY.GDP.MKTP.KD.ZG",
        "FP.CPI.TOTL.ZG",
        "GC.DOD.TOTL.GD.ZS"
    ],

    "Microeconomics & Labor": [
        "SL.UEM.TOTL.ZS",
        "SL.UEM.1524.ZS",
        "SL.TLF.CACT.ZS"
    ],

    "International Trade": [
        "NE.EXP.GNFS.ZS",
        "NE.IMP.GNFS.ZS",
        "BN.CAB.XOKA.GD.ZS"
    ],

    "Development & Value Creation": [
        "NY.GDP.PCAP.PP.CD",
        "NV.SRV.TOTL.ZS",
        "SP.DYN.LE00.IN"
    ],

    "Agriculture": [
        "NV.AGR.TOTL.ZS",
        "AG.YLD.CREL.KG",
        "AG.PRD.CROP.XD"
    ],

    "Digital Economy": [
        "IT.NET.USER.ZS",
        "IT.NET.BBND.P2",
        "GB.XPD.RSDV.GD.ZS"
    ]
}

PULSE_CODES = [
    "NY.GDP.MKTP.KD.ZG",
    "FP.CPI.TOTL.ZG",
    "SL.UEM.TOTL.ZS"
]


def digest(data):

    return hashlib.sha256(data).hexdigest()


def build_verified_snapshot(df):

    evidence = {}

    for code, group in df.groupby(
        "indicator_code",
        sort=True
    ):

        historical_n = int(
            group.country_iso3.nunique()
        )

        counts = group.groupby(
            "year"
        ).country_iso3.nunique()

        # Select the most recent year with at least
        # half of the historical reporting economies.

        minimum = math.ceil(historical_n * 0.50)

        eligible = counts[counts >= minimum]

        year = int(
            eligible.index.max()
            if not eligible.empty
            else counts.idxmax()
        )

        selected = group.loc[
            group.year.eq(year)
        ].sort_values("country_iso3")

        values = selected.value

        def record(row):

            return {
                "country_iso3": row.country_iso3,
                "country_name": row.country_name,
                "year": year,
                "value": float(row.value)
            }

        first = selected.iloc[0]

        evidence[code] = {

            "indicator_code": code,
            "name": first.indicator_name,
            "domain": first.domain,
            "unit": first.unit,

            "year": year,

            "latest_available_year": int(
                counts.index.max()
            ),

            "reporting_economies": int(
                len(selected)
            ),

            "historical_reporting_economies":
                historical_n,

            "coverage_rule_met":
                bool(not eligible.empty),

            "coverage_percent": round(
                100 * len(selected) / historical_n,
                2
            ),

            "median": float(
                values.median()
            ),

            "q25": float(
                values.quantile(0.25)
            ),

            "q75": float(
                values.quantile(0.75)
            ),

            "lowest_observation": record(
                selected.loc[values.idxmin()]
            ),

            "highest_observation": record(
                selected.loc[values.idxmax()]
            ),

            "source": first.source_org,

            "source_url": (
                "https://data.worldbank.org/indicator/"
                + code
            )
        }

    return evidence


def metric_sentence(code, evidence):

    metric = evidence.get(code)

    if metric is None:

        return f"Indicator {code} is unavailable."

    return (
        f"{metric['name']}: "
        f"unweighted median {metric['median']:,.2f} "
        f"{metric['unit']} in {metric['year']}, "
        f"among {metric['reporting_economies']} "
        f"reporting economies "
        f"(World Bank WDI: {code})."
    )


def build_briefing(
    df,
    dataset_hash,
    config_hash,
    audit
):

    evidence = build_verified_snapshot(df)

    now = datetime.now(timezone.utc)

    coverage = {}

    # Retain all database domains, even those not
    # displayed in the original six-domain briefing.

    for domain, subset in df.groupby(
        "domain",
        sort=True
    ):

        codes = sorted(
            subset.indicator_code.unique().tolist()
        )

        coverage[domain] = {

            "indicators": len(codes),

            "observations": int(len(subset)),

            "indicator_codes": codes
        }

    return {

        # Original website-compatible fields.

        "date": now.date().isoformat(),

        "executive_pulse": [
            metric_sentence(code, evidence)
            for code in PULSE_CODES
        ],

        "domains": {
            domain: " ".join(
                metric_sentence(code, evidence)
                for code in codes
            )
            for domain, codes in DOMAIN_CODES.items()
        },

        "generated_utc": now.strftime(
            "%Y-%m-%d %H:%M:%S UTC"
        ),

        "source": (
            "World Bank (WDI) - validated data snapshot"
        ),

        # Additional scientific metadata.

        "schema_version": "1.1",

        "generation_method": "deterministic_stats",

        "dataset_sha256": dataset_hash,

        "config_sha256": config_hash,

        "dataset_fetched_utc": str(
            df.fetched_utc.max()
        ),

        "ingestion_audit_hash_present": bool(
            audit.get("dataset_sha256")
        ),

        "paid_api_calls": 0,

        "coverage": {

            "records": int(len(df)),

            "economies": int(
                df.country_iso3.nunique()
            ),

            "indicators": int(
                df.indicator_code.nunique()
            ),

            "domains": int(
                df.domain.nunique()
            )
        },

        "methodology": {

            "year_rule": (
                "Latest year with at least 50% of "
                "historical reporting economies; "
                "otherwise the year with most "
                "reporting economies."
            ),

            "aggregation": (
                "Unweighted cross-sectional statistics; "
                "not official world aggregates."
            ),

            "missing_data": (
                "No imputation; absent observations excluded."
            ),

            "interpretation": (
                "Descriptive evidence only; "
                "no causal or forecasting claims."
            )
        },

        "domain_coverage": coverage,

        "evidence": evidence
    }


def check_audit(
    df,
    audit,
    dataset_hash,
    config_hash
):

    if audit.get("errors"):

        raise ValueError(
            "Ingestion audit contains errors"
        )

    expected = {

        "total_verified_rows": len(df),

        "total_countries":
            df.country_iso3.nunique(),

        "total_indicators":
            df.indicator_code.nunique(),

        "sources":
            sorted(df.source_org.unique().tolist())
    }

    for key, actual in expected.items():

        if audit.get(key) != actual:

            raise ValueError(
                f"Ingestion audit mismatch: {key}"
            )

    if audit.get("dataset_sha256") not in (
        None,
        dataset_hash
    ):

        raise ValueError(
            "Dataset fingerprint mismatch"
        )

    if audit.get("config_sha256") not in (
        None,
        config_hash
    ):

        raise ValueError(
            "Configuration fingerprint mismatch"
        )

    if (
        df.fetched_utc.nunique() != 1

        or audit.get("run_utc")
        != df.fetched_utc.iloc[0]
    ):

        raise ValueError(
            "Ingestion timestamp mismatch"
        )


def test_briefing(df, result, dataset_hash):

    def require(condition, message):

        if not condition:

            raise ValueError(message)

    require(
        result["dataset_sha256"] == dataset_hash,
        "Dataset hash mismatch"
    )

    require(
        set(result["evidence"])
        == set(df.indicator_code),
        "Missing evidence"
    )

    require(
        set(result["domains"]) == set(DOMAIN_CODES),
        "Public domains changed"
    )

    require(
        len(result["executive_pulse"]) == 3,
        "Pulse schema changed"
    )

    require(
        sum(
            item["observations"]
            for item in result["domain_coverage"].values()
        ) == len(df),
        "Domain count mismatch"
    )

    # Independently recalculate all published statistics.

    for code, item in result["evidence"].items():

        group = df.loc[
            df.indicator_code.eq(code)
        ]

        chosen = group.loc[
            group.year.eq(item["year"])
        ]

        counts = group.groupby(
            "year"
        ).country_iso3.nunique()

        eligible = counts[
            counts * 2 >= group.country_iso3.nunique()
        ]

        expected_year = int(
            eligible.index.max()
            if not eligible.empty
            else counts.idxmax()
        )

        require(
            item["year"] == expected_year,
            f"Year selection mismatch: {code}"
        )

        require(
            len(chosen) == item["reporting_economies"],
            f"Coverage mismatch: {code}"
        )

        for field, actual in [

            ("median", chosen.value.median()),

            ("q25", chosen.value.quantile(0.25)),

            ("q75", chosen.value.quantile(0.75))

        ]:

            require(

                math.isclose(
                    item[field],
                    actual,
                    rel_tol=1e-12,
                    abs_tol=1e-12
                ),

                f"Statistic mismatch: {code} {field}"
            )

        for field, actual in [

            ("lowest_observation", chosen.value.min()),

            ("highest_observation", chosen.value.max())

        ]:

            record = item[field]

            row = chosen.loc[
                chosen.country_iso3.eq(
                    record["country_iso3"]
                )
            ]

            require(

                len(row) == 1

                and record["year"] == item["year"]

                and record["value"] == actual

                and row.value.iloc[0] == actual,

                f"Extremum mismatch: {code}"
            )

        require(

            item["source"] == "World Bank (WDI)",

            f"Unexpected data source: {code}"
        )

    json.dumps(
        result,
        allow_nan=False
    )

    print(
        f"PASS: All {len(result['evidence'])} "
        "indicator summaries independently recalculated"
    )

    print(
        "PASS: Source linkage, schema, "
        "coverage and finite JSON"
    )


def main():

    # Reuse the scientific validator installed in Step 1.

    from fetch_and_clean import validate_snapshot

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    group = parser.add_mutually_exclusive_group()

    group.add_argument(
        "--dry-run",
        action="store_true"
    )

    group.add_argument(
        "--self-test",
        action="store_true"
    )

    args = parser.parse_args()

    raw_data = PARQUET_PATH.read_bytes()

    raw_config = CONFIG_PATH.read_bytes()

    raw_audit = AUDIT_PATH.read_bytes()

    dataset_hash = digest(raw_data)

    config_hash = digest(raw_config)

    catalog = json.loads(raw_config)

    audit = json.loads(raw_audit)

    df = pd.read_parquet(
        io.BytesIO(raw_data)
    )

    validate_snapshot(df, catalog)

    check_audit(
        df,
        audit,
        dataset_hash,
        config_hash
    )

    if not audit.get("dataset_sha256"):

        print(
            "NOTICE: Legacy ingestion audit has no "
            "dataset hash; briefing binds the actual dataset."
        )

    result = build_briefing(
        df,
        dataset_hash,
        config_hash,
        audit
    )

    test_briefing(
        df,
        result,
        dataset_hash
    )

    # Test whether intentionally corrupted evidence
    # and incorrect fingerprints are rejected.

    if args.self_test:

        import copy

        bad = copy.deepcopy(result)

        first = next(iter(bad["evidence"]))

        bad["evidence"][first]["median"] += 1

        try:

            test_briefing(
                df,
                bad,
                dataset_hash
            )

        except ValueError:

            print("PASS: Altered statistic rejected")

        else:

            raise RuntimeError(
                "Corrupted briefing was accepted"
            )

        bad_audit = dict(
            audit,
            dataset_sha256="incorrect"
        )

        try:

            check_audit(
                df,
                bad_audit,
                dataset_hash,
                config_hash
            )

        except ValueError:

            print("PASS: Incorrect ingestion hash rejected")

        else:

            raise RuntimeError(
                "Corrupted audit was accepted"
            )

    print(
        json.dumps({

            "coverage": result["coverage"],

            "executive_pulse": result["executive_pulse"]

        }, indent=2)
    )

    if args.dry_run or args.self_test:

        print(
            "No files modified. "
            "Zero network or paid API calls."
        )

        return

    # Prevent publication if an input changed during
    # briefing generation.

    for path, raw in [

        (PARQUET_PATH, raw_data),

        (CONFIG_PATH, raw_config),

        (AUDIT_PATH, raw_audit)

    ]:

        if digest(path.read_bytes()) != digest(raw):

            raise RuntimeError(
                f"Input changed during briefing: {path}"
            )

    payload = json.dumps(

        result,

        indent=2,

        ensure_ascii=False,

        allow_nan=False
    )

    tmp = None

    try:

        with tempfile.NamedTemporaryFile(

            mode="w",

            encoding="utf-8",

            dir=OUTPUT_BRIEFING.parent,

            delete=False

        ) as handle:

            tmp = Path(handle.name)

            handle.write(payload)

        os.replace(
            tmp,
            OUTPUT_BRIEFING
        )

    finally:

        if tmp is not None:

            tmp.unlink(missing_ok=True)

    print(
        f"SUCCESS: Generated {OUTPUT_BRIEFING}. "
        "Zero paid API calls."
    )


if __name__ == "__main__":

    main()
