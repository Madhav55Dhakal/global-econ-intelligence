
"""Export scientifically validated economic data for GitHub Pages."""

import argparse
import copy
import hashlib
import io
import json
import math
import os
import tempfile

from pathlib import Path

import pandas as pd


DATA_PATH = Path("data/clean_indicators.parquet")
CONFIG_PATH = Path("config/indicators.json")
BRIEFING_PATH = Path("data/daily_briefing.json")
AUDIT_PATH = Path("data/audit_log.json")
OUT_PATH = Path("docs/data/portal_data.json")

GDP = "NY.GDP.MKTP.CD"
DEBT = "GC.DOD.TOTL.GD.ZS"

# Percentage growth is only generated for selected
# economic level units, not rates or ratios.

LEVEL_UNITS = {
    "USD",
    "Intl $",
    "People",
    "Count",
    "Index",
    "kg/ha"
}


def digest(raw):

    return hashlib.sha256(raw).hexdigest()


def require(condition, message):

    if not condition:

        raise ValueError(message)


def history_record(group, unit):

    # Preserve original numeric precision.

    hist = [
        [int(year), float(value)]
        for year, value in zip(
            group.year,
            group.value
        )
    ]

    ly, lv = hist[-1]

    previous = (
        hist[-2]
        if len(hist) > 1
        else None
    )

    # The previous value is valid for annual comparison
    # only when the preceding calendar year exists.

    pv = (

        previous[1]

        if previous and previous[0] == ly - 1

        else None
    )

    change = (

        None

        if pv is None

        else lv - pv
    )

    growth = None

    if (

        pv is not None

        and pv > 0

        and lv >= 0

        and unit in LEVEL_UNITS
    ):

        growth = 100 * (lv / pv - 1)

    return {

        # Preserve original frontend-compatible keys.

        "ly": ly,

        "lv": lv,

        "pv": pv,

        "hist": hist,

        # New scientific information.

        "previous_year": (
            ly - 1 if pv is not None else None
        ),

        "previous_available": (

            {
                "year": previous[0],
                "value": previous[1]
            }

            if previous else None
        ),

        "yoy_change": change,

        "yoy_pct_change": growth
    }


def aggregates(df):

    result = {}

    for year, subset in df.groupby("year"):

        gdp = subset.loc[

            subset.indicator_code.eq(GDP),

            ["country_iso3", "value"]

        ].rename(
            columns={"value": "gdp"}
        )

        debt = subset.loc[

            subset.indicator_code.eq(DEBT),

            ["country_iso3", "value"]

        ].rename(
            columns={"value": "debt_pct"}
        )

        # Match only observations from the same economy
        # and year. The group already represents one year.

        matched = gdp.merge(

            debt,

            on="country_iso3",

            validate="one_to_one"
        )

        result[str(int(year))] = {

            "gdp_subtotal_usd": (

                float(gdp.gdp.sum())

                if len(gdp) else None
            ),

            "gdp_reporting_economies": int(
                len(gdp)
            ),

            "central_government_debt_estimated_subtotal_usd": (

                float(
                    (
                        matched.gdp
                        * matched.debt_pct
                        / 100
                    ).sum()
                )

                if len(matched) else None
            ),

            "debt_matched_economies": int(
                len(matched)
            )
        }

    return {

        "methodology": (

            "Same-year reporting-economy subtotals, "
            "not official world aggregates. "
            "Debt is estimated using matched central "
            "government debt ratios and nominal GDP."
        ),

        "gdp_indicator": GDP,

        "debt_indicator": DEBT,

        "by_year": result
    }


def build_payload(
    df,
    briefing,
    audit,
    hashes
):

    df = df.sort_values([

        "indicator_code",

        "country_iso3",

        "year"
    ])

    countries = {}

    for iso, group in df.groupby("country_iso3"):

        row = group.iloc[-1]

        countries[iso] = {

            "name": row.country_name,

            "region": row.region,

            "income": row.income_level
        }

    indicators = []

    series = {}

    for code, group in df.groupby("indicator_code"):

        row = group.iloc[0]

        unit = row.unit

        indicators.append({

            "code": code,

            "name": row.indicator_name,

            "domain": row.domain,

            "unit": unit,

            "source": row.source_org,

            "source_url": (
                "https://data.worldbank.org/indicator/"
                + code
            ),

            "yoy_change_unit": (

                "percentage points"

                if "%" in unit

                else unit
            )
        })

        series[code] = {

            iso: history_record(
                country,
                unit
            )

            for iso, country in
                group.groupby("country_iso3")
        }

    indicators.sort(
        key=lambda x: (x["domain"], x["name"])
    )

    return {

        "meta": {

            "total_records": int(len(df)),

            "total_countries": len(countries),

            "total_indicators": len(indicators),

            "last_updated_utc": audit["run_utc"],

            "schema_version": "1.2",

            **hashes,

            "first_year": int(df.year.min()),

            "last_year": int(df.year.max()),

            "previous_value_definition": (

                "pv is the prior calendar year's "
                "value or null"
            ),

            "market_or_forecast_data_included": False,

            "paid_api_calls": 0
        },

        "briefing": briefing,

        "countries": countries,

        "indicators": indicators,

        "series": series,

        "same_year_aggregates": aggregates(df)
    }


def verify_payload(df, payload):

    actual_groups = df.sort_values(
        "year"
    ).groupby([

        "indicator_code",

        "country_iso3"
    ])

    lookup = {

        item["code"]: item["unit"]

        for item in payload["indicators"]
    }

    require(

        set(lookup)
        == set(df.indicator_code)
        == set(payload["series"]),

        "Indicator mismatch"
    )

    require(

        set(payload["countries"])
        == set(df.country_iso3),

        "Economy mismatch"
    )

    require(

        len(lookup) == len(payload["indicators"]),

        "Duplicate indicator"
    )

    keys = {

        (code, iso)

        for code, entries in payload["series"].items()

        for iso in entries
    }

    require(

        keys == set(actual_groups.groups),

        "Series key mismatch"
    )

    gaps = 0

    singles = 0

    # Independently verify every observation and
    # year-on-year calculation.

    for (code, iso), group in actual_groups:

        record = payload["series"][code][iso]

        expected = [

            [int(y), float(v)]

            for y, v in zip(group.year, group.value)
        ]

        require(

            record["hist"] == expected,

            f"History mismatch: {code} {iso}"
        )

        year, value = expected[-1]

        before = dict(expected).get(year - 1)

        require(

            record["ly"] == year

            and record["lv"] == value,

            "Latest value mismatch"
        )

        require(

            record["pv"] == before,

            f"Previous-year mismatch: {code} {iso}"
        )

        require(

            record["previous_year"] == (

                year - 1

                if before is not None

                else None
            ),

            "Previous-year label mismatch"
        )

        previous = (

            expected[-2]

            if len(expected) > 1

            else None
        )

        require(

            record["previous_available"] == (

                {
                    "year": previous[0],
                    "value": previous[1]
                }

                if previous else None
            ),

            "Previous observation mismatch"
        )

        expected_change = (

            value - before

            if before is not None

            else None
        )

        require(

            record["yoy_change"] == expected_change,

            "Annual change mismatch"
        )

        expected_pct = (

            100 * (value / before - 1)

            if (
                before is not None
                and before > 0
                and value >= 0
                and lookup[code] in LEVEL_UNITS
            )

            else None
        )

        require(

            record["yoy_pct_change"] == expected_pct,

            "Annual growth mismatch"
        )

        gaps += int(
            before is None and previous is not None
        )

        singles += int(previous is None)

    meta = payload["meta"]

    require(

        (
            meta["total_records"],
            meta["total_countries"],
            meta["total_indicators"]
        )

        ==

        (
            len(df),
            df.country_iso3.nunique(),
            df.indicator_code.nunique()
        ),

        "Export counts mismatch"
    )

    years = payload["same_year_aggregates"]["by_year"]

    require(

        set(years) == set(df.year.astype(str)),

        "Aggregate years mismatch"
    )

    # Independently recalculate aggregate values.

    for year, values in years.items():

        subset = df.loc[
            df.year.eq(int(year))
        ]

        gdp = subset.loc[

            subset.indicator_code.eq(GDP)

        ].set_index("country_iso3").value

        debt = subset.loc[

            subset.indicator_code.eq(DEBT)

        ].set_index("country_iso3").value

        common = sorted(
            set(gdp.index) & set(debt.index)
        )

        expected_gdp = (

            math.fsum(gdp)

            if len(gdp) else None
        )

        expected_debt = (

            math.fsum(
                gdp[iso] * debt[iso] / 100
                for iso in common
            )

            if common else None
        )

        require(

            values["gdp_reporting_economies"] == len(gdp)

            and values["debt_matched_economies"] == len(common),

            "Aggregate coverage mismatch"
        )

        for field, expected in [

            ("gdp_subtotal_usd", expected_gdp),

            (
                "central_government_debt_estimated_subtotal_usd",
                expected_debt
            )
        ]:

            actual = values[field]

            require(

                actual is None

                if expected is None

                else math.isclose(
                    actual,
                    expected,
                    rel_tol=1e-12,
                    abs_tol=1e-8
                ),

                f"Aggregate mismatch: {year} {field}"
            )

    json.dumps(
        payload,
        allow_nan=False
    )

    return {

        "series": len(keys),

        "latest_year_gaps": gaps,

        "single_observation_series": singles
    }


def main():

    # Integrate the engines installed in Steps 1 and 2.

    from fetch_and_clean import validate_snapshot

    from generate_briefing import (
        check_audit,
        build_briefing,
        test_briefing
    )

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    mode = parser.add_mutually_exclusive_group()

    mode.add_argument(
        "--dry-run",
        action="store_true"
    )

    mode.add_argument(
        "--self-test",
        action="store_true"
    )

    mode.add_argument(
        "--verify-existing",
        action="store_true"
    )

    args = parser.parse_args()

    paths = {

        "dataset_sha256": DATA_PATH,

        "config_sha256": CONFIG_PATH,

        "briefing_sha256": BRIEFING_PATH,

        "audit_sha256": AUDIT_PATH
    }

    raw = {

        key: path.read_bytes()

        for key, path in paths.items()
    }

    hashes = {

        key: digest(value)

        for key, value in raw.items()
    }

    df = pd.read_parquet(
        io.BytesIO(raw["dataset_sha256"])
    )

    config = json.loads(raw["config_sha256"])

    audit = json.loads(raw["audit_sha256"])

    briefing = json.loads(raw["briefing_sha256"])

    validate_snapshot(df, config)

    check_audit(

        df,

        audit,

        hashes["dataset_sha256"],

        hashes["config_sha256"]
    )

    test_briefing(

        df,

        briefing,

        hashes["dataset_sha256"]
    )

    require(

        briefing.get("config_sha256")

        == hashes["config_sha256"],

        "Briefing configuration mismatch"
    )

    # Rebuild the scientific briefing independently
    # before approving it for the website export.

    regenerated = build_briefing(

        df,

        hashes["dataset_sha256"],

        hashes["config_sha256"],

        audit
    )

    for field in [

        "executive_pulse",

        "domains",

        "coverage",

        "domain_coverage",

        "evidence",

        "methodology",

        "generation_method",

        "dataset_fetched_utc",

        "paid_api_calls",

        "source",

        "ingestion_audit_hash_present"
    ]:

        require(

            briefing.get(field) == regenerated[field],

            f"Briefing reproducibility failure: {field}"
        )

    if not audit.get("dataset_sha256"):

        print(

            "NOTICE: Legacy ingestion audit is not "
            "independently hash-bound; dataset and "
            "briefing are hash-linked."
        )

    payload = build_payload(

        df,

        briefing,

        audit,

        hashes
    )

    summary = verify_payload(df, payload)

    print("\nSCIENTIFIC EXPORT SUMMARY")

    print(json.dumps(summary, indent=2))

    latest = str(int(df.year.max()))

    print("\nSAME-YEAR AGGREGATES:", latest)

    print(

        json.dumps(

            payload["same_year_aggregates"]
                   ["by_year"][latest],

            indent=2
        )
    )

    if args.self_test:

        cases = []

        gap = next(

            (
                (code, iso)

                for code, entries in payload["series"].items()

                for iso, record in entries.items()

                if (
                    record["pv"] is None
                    and record["previous_available"]
                )
            ),

            None
        )

        if gap:

            bad = copy.deepcopy(payload)

            record = bad["series"][gap[0]][gap[1]]

            record["pv"] = (
                record["previous_available"]["value"]
            )

            cases.append(
                ("Nonconsecutive previous value", bad)
            )

        bad = copy.deepcopy(payload)

        bad["same_year_aggregates"]["by_year"][latest][
            "gdp_reporting_economies"
        ] += 1

        cases.append(
            ("False aggregate coverage", bad)
        )

        bad = copy.deepcopy(payload)

        code = next(iter(bad["series"]))

        iso = next(iter(bad["series"][code]))

        bad["series"][code][iso]["hist"][0][1] += 1

        cases.append(
            ("Corrupted observation", bad)
        )

        for name, candidate in cases:

            try:

                verify_payload(df, candidate)

            except ValueError as exc:

                print(f"PASS: {name} rejected: {exc}")

            else:

                raise RuntimeError(
                    f"Invalid export accepted: {name}"
                )

    if args.verify_existing:

        require(

            json.loads(OUT_PATH.read_bytes()) == payload,

            "Existing portal export does not match validated inputs"
        )

        print(
            "PASS: Existing portal export matches "
            "all validated inputs"
        )

        return

    if args.dry_run or args.self_test:

        print(
            "PASS: No files modified. "
            "Zero network or paid API calls."
        )

        return

    # Stop if any input changed during processing.

    for key, path in paths.items():

        require(

            digest(path.read_bytes()) == hashes[key],

            f"Input changed during export: {path}"
        )

    OUT_PATH.parent.mkdir(

        parents=True,

        exist_ok=True
    )

    tmp = None

    try:

        with tempfile.NamedTemporaryFile(

            mode="w",

            encoding="utf-8",

            dir=OUT_PATH.parent,

            delete=False

        ) as handle:

            tmp = Path(handle.name)

            json.dump(

                payload,

                handle,

                ensure_ascii=False,

                separators=(",", ":"),

                allow_nan=False
            )

        require(

            json.loads(tmp.read_bytes()) == payload,

            "Staged export roundtrip mismatch"
        )

        os.replace(
            tmp,
            OUT_PATH
        )

    finally:

        if tmp:

            tmp.unlink(missing_ok=True)

    print(
        f"SUCCESS: Exported {OUT_PATH}; "
        "zero paid API calls"
    )


if __name__ == "__main__":

    main()
