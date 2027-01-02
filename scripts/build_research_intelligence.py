
"""Global Economic Intelligence — Research Intelligence Engine."""

import argparse
import hashlib
import json
import math
import os
import statistics as st
import subprocess
import sys
import tempfile

from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PORTAL = ROOT / "docs/data/portal_data.json"
OUTPUT = ROOT / "docs/data/research_intelligence.json"

JEL = {
    "A": "General Economics and Teaching",
    "B": "Economic Thought and Methodology",
    "C": "Mathematical and Quantitative Methods",
    "D": "Microeconomics",
    "E": "Macroeconomics and Monetary Economics",
    "F": "International Economics",
    "G": "Financial Economics",
    "H": "Public Economics",
    "I": "Health, Education and Welfare",
    "J": "Labor and Demographic Economics",
    "K": "Law and Economics",
    "L": "Industrial Organization",
    "M": "Business and Administration Economics",
    "N": "Economic History",
    "O": "Economic Development and Innovation",
    "P": "Political Economy and Comparative Systems",
    "Q": "Agricultural and Environmental Economics",
    "R": "Urban, Rural and Regional Economics",
    "Y": "Miscellaneous Categories",
    "Z": "Other Special Topics"
}

# Platform-authored mappings to principal JEL categories.
# These are research navigation assignments, not official AEA
# classifications of individual World Bank indicator codes.

GROUPS = [
    (["E", "O"], [
        "NY.GDP.MKTP.CD",
        "NY.GDP.MKTP.KD",
        "NY.GNP.MKTP.CD",
        "NY.GDP.MKTP.KD.ZG"
    ]),
    (["O", "E", "I"], [
        "NY.GDP.PCAP.CD",
        "NY.GDP.PCAP.PP.CD",
        "NY.GNP.PCAP.CD"
    ]),
    (["J", "O"], [
        "SP.POP.TOTL",
        "SP.POP.GROW"
    ]),
    (["E"], [
        "FP.CPI.TOTL.ZG",
        "FM.LBL.BMNY.ZG"
    ]),
    (["H", "E"], [
        "GC.DOD.TOTL.GD.ZS",
        "GC.TAX.TOTL.GD.ZS"
    ]),
    (["G", "E"], [
        "FR.INR.LEND",
        "FR.INR.RINR"
    ]),
    (["Q", "O"], [
        "NV.AGR.TOTL.ZS",
        "NV.AGR.TOTL.CD",
        "AG.LND.AGRI.ZS",
        "AG.YLD.CREL.KG",
        "AG.PRD.CROP.XD",
        "EG.ELC.ACCS.ZS",
        "EG.ELC.RNEW.ZS"
    ]),
    (["L", "O"], [
        "NV.IND.TOTL.ZS",
        "NV.IND.TOTL.CD",
        "NV.SRV.TOTL.ZS",
        "NV.SRV.TOTL.CD"
    ]),
    (["F", "E"], [
        "NE.EXP.GNFS.ZS",
        "NE.IMP.GNFS.ZS",
        "BN.CAB.XOKA.GD.ZS",
        "FI.RES.TOTL.CD"
    ]),
    (["F", "O"], [
        "BX.KLT.DINV.CD.WD",
        "BX.KLT.DINV.WD.GD.ZS"
    ]),
    (["J"], [
        "SL.UEM.TOTL.ZS",
        "SL.UEM.1524.ZS",
        "SL.TLF.CACT.ZS"
    ]),
    (["J", "F", "O"], [
        "BX.TRF.PWKR.CD.DT",
        "BX.TRF.PWKR.DT.GD.ZS",
        "BM.TRF.PWKR.CD.DT"
    ]),
    (["I", "J", "O"], [
        "SE.ADT.LITR.ZS",
        "SE.ADT.1524.LT.ZS",
        "SE.TER.ENRR"
    ]),
    (["I", "O"], [
        "SP.DYN.LE00.IN",
        "SP.DYN.IMRT.IN"
    ]),
    (["D", "I"], [
        "SI.POV.GINI"
    ]),
    (["O", "L"], [
        "IT.NET.USER.ZS",
        "IT.CEL.SETS.P2",
        "IT.NET.BBND.P2"
    ]),
    (["F", "O"], [
        "BX.GSR.CCIS.ZS"
    ]),
    (["O"], [
        "GB.XPD.RSDV.GD.ZS",
        "IP.PAT.RESD"
    ])
]

PAIRS = [
    ("IT.NET.USER.ZS", "NY.GDP.PCAP.PP.CD"),
    ("GB.XPD.RSDV.GD.ZS", "IP.PAT.RESD"),
    ("SL.UEM.TOTL.ZS", "NY.GDP.MKTP.KD.ZG"),
    ("BX.TRF.PWKR.DT.GD.ZS", "NY.GDP.MKTP.KD.ZG"),
    ("SE.TER.ENRR", "NY.GDP.PCAP.PP.CD"),
    ("AG.YLD.CREL.KG", "NV.AGR.TOTL.ZS"),
    ("EG.ELC.ACCS.ZS", "NY.GDP.PCAP.PP.CD"),
    ("GC.TAX.TOTL.GD.ZS", "GC.DOD.TOTL.GD.ZS")
]

FORECAST_CODES = (
    "NY.GDP.MKTP.KD.ZG",
    "FP.CPI.TOTL.ZG",
    "SL.UEM.TOTL.ZS"
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def finite(value):
    return type(value) in (float, int) and math.isfinite(value)


def reject_constant(value):
    raise ValueError("Invalid JSON constant: " + value)


def unique_object(pairs):
    result = {}

    for key, value in pairs:
        require(key not in result, "Duplicate JSON key: " + key)
        result[key] = value

    return result


def load_json(raw):
    return json.loads(
        raw.decode("utf-8"),
        parse_constant=reject_constant,
        object_pairs_hook=unique_object
    )


def classifications():
    mapping = {}

    for categories, codes in GROUPS:
        require(
            all(category in JEL for category in categories),
            "Unknown JEL category"
        )

        for code in codes:
            require(code not in mapping, "Duplicate mapping: " + code)
            mapping[code] = categories

    return mapping


def read_portal():
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/export_web_data.py"),
            "--verify-existing"
        ],
        cwd=ROOT,
        check=True,
        timeout=240
    )

    raw = PORTAL.read_bytes()

    require(
        0 < len(raw) <= 50_000_000,
        "Unexpected portal size"
    )

    return load_json(raw), digest(raw)


def history(record):
    result = {}

    for year, value in record["hist"]:
        require(type(year) is int, "Invalid observation year")
        require(finite(value), "Invalid observation value")
        require(year not in result, "Duplicate observation year")

        result[year] = value

    return result


def rank_values(values):
    ordered = sorted(
        enumerate(values),
        key=lambda item: item[1]
    )

    ranks = [0.0] * len(values)
    i = 0

    while i < len(ordered):
        j = i + 1

        while j < len(ordered) and ordered[j][1] == ordered[i][1]:
            j += 1

        rank = ((i + 1) + j) / 2

        for position in range(i, j):
            ranks[ordered[position][0]] = rank

        i = j

    return ranks


def association(series, a, b):
    sa = series[a]
    sb = series[b]

    shared = sorted(set(sa) & set(sb))

    pairs = {}

    for country in shared:
        ha = history(sa[country])
        hb = history(sb[country])

        for year in set(ha) & set(hb):
            pairs.setdefault(year, []).append(
                (ha[year], hb[year])
            )

    eligible = [
        year for year, items in pairs.items()
        if len(items) >= 30
    ]

    if not eligible:
        return {
            "x": a,
            "y": b,
            "status": "insufficient_common_year_coverage"
        }

    year = max(eligible)
    sample = pairs[year]

    x = [row[0] for row in sample]
    y = [row[1] for row in sample]

    if len(set(x)) < 2 or len(set(y)) < 2:
        return {
            "x": a,
            "y": b,
            "year": year,
            "status": "constant_variable"
        }

    return {
        "x": a,
        "y": b,
        "year": year,
        "economies": len(sample),
        "pearson_r": st.correlation(x, y),
        "spearman_rho": st.correlation(
            rank_values(x),
            rank_values(y)
        ),
        "status": "descriptive_association",
        "weighting": "One observation per reporting economy",
        "causal_inference": False,
        "source": "World Bank WDI"
    }


def forecast_value(values, model):
    if model == "naive":
        return values[-1]

    if model == "drift":
        return (
            values[-1]
            + (values[-1] - values[0]) / (len(values) - 1)
        )

    raise ValueError("Unknown model")


def contiguous_suffix(values):
    if not values:
        return []

    latest = max(values)
    rows = []

    while latest in values:
        rows.append([latest, values[latest]])
        latest -= 1

    return list(reversed(rows))


def experimental_forecast(record, code, reference_year):
    rows = contiguous_suffix(history(record))

    if len(rows) < 9:
        return None

    if rows[-1][0] != reference_year:
        return None

    values = [row[1] for row in rows]

    n = len(values)

    # Last two observations reserved for final testing.
    # Earlier rolling origins determine model selection.

    validation_origins = range(4, n - 2)
    test_origins = range(n - 2, n)

    def error(model, origins):
        return st.mean([
            abs(
                forecast_value(values[:i], model) - values[i]
            )
            for i in origins
        ])

    validation = {
        model: error(model, validation_origins)
        for model in ("naive", "drift")
    }

    selected = min(
        ("naive", "drift"),
        key=lambda model: validation[model]
    )

    held_out_mae = error(selected, test_origins)
    baseline_mae = error("naive", test_origins)

    estimate = forecast_value(values, selected)

    accepted = (
        finite(estimate)
        and held_out_mae <= baseline_mae
    )

    if code == "SL.UEM.TOTL.ZS":
        accepted = accepted and 0 <= estimate <= 100

    return {
        "indicator": code,
        "last_observation_year": rows[-1][0],
        "target_year": rows[-1][0] + 1,
        "history_length": n,
        "model": selected,
        "validation_mae": validation,
        "holdout_mae": held_out_mae,
        "naive_holdout_mae": baseline_mae,
        "holdout_observations": 2,
        "experimental_point_estimate": (
            estimate if accepted else None
        ),
        "status": (
            "experimental_benchmark"
            if accepted else "withheld_on_quality_gate"
        ),
        "limitations": (
            "Small historical sample; revised-data backtest; "
            "not an official forecast or calibrated interval."
        )
    }


def build(portal, portal_hash):
    series = portal["series"]
    countries = portal["countries"]
    meta = portal["meta"]

    mapping = classifications()

    require(
        set(series) == set(mapping),
        "JEL mapping does not match the current WDI indicator set"
    )

    catalog = {
        item["code"]: item
        for item in portal["indicators"]
    }

    require(set(catalog) == set(series), "Indicator catalog mismatch")

    diagnostics = {}
    country_profiles = {country: {} for country in countries}

    for code, records in sorted(series.items()):
        year_counts = Counter()
        observation_count = 0
        latest_values = []
        gapped = 0

        for country, record in sorted(records.items()):
            require(country in countries, "Unknown economy")

            observations = history(record)

            require(bool(observations), "Empty time series")

            years = sorted(observations)

            observation_count += len(years)
            year_counts.update(years)

            if len(years) != years[-1] - years[0] + 1:
                gapped += 1

            country_profiles[country][code] = {
                "year": years[-1],
                "value": observations[years[-1]]
            }

        latest = max(year_counts)

        for record in records.values():
            observations = history(record)

            if latest in observations:
                latest_values.append(observations[latest])

        diagnostics[code] = {
            "name": catalog[code]["name"],
            "jel_categories": mapping[code],
            "source": "World Bank WDI",
            "observations": observation_count,
            "economies_ever_observed": len(records),
            "earliest_year": min(year_counts),
            "latest_year": latest,
            "latest_year_reporting_economies": len(latest_values),
            "latest_year_coverage_pct": (
                100 * len(latest_values) / len(countries)
            ),
            "latest_year_unweighted_median": st.median(latest_values),
            "gapped_country_series": gapped,
            "year_counts": {
                str(year): count
                for year, count in sorted(year_counts.items())
            }
        }

    total = sum(
        item["observations"]
        for item in diagnostics.values()
    )

    require(
        total == meta["total_records"],
        "Research observation coverage mismatch"
    )

    jel_catalog = {}

    for code, label in JEL.items():
        indicators = [
            indicator for indicator, fields in mapping.items()
            if code in fields
        ]

        jel_catalog[code] = {
            "name": label,
            "indicator_codes": sorted(indicators),
            "indicator_count": len(indicators),
            "status": (
                "mapped_existing_quantitative_indicators"
                if indicators
                else "discipline_catalogued_data_expansion_required"
            )
        }

    comparisons = [
        association(series, a, b)
        for a, b in PAIRS
    ]

    forecasts = {}

    for code in FORECAST_CODES:
        forecasts[code] = {}

        reference_year = diagnostics[code]["latest_year"]

        for country, record in sorted(series[code].items()):
            result = experimental_forecast(
                record, code, reference_year
            )

            if result is not None:
                forecasts[code][country] = result

    forecast_rows = [
        item
        for economies in forecasts.values()
        for item in economies.values()
    ]

    return {
        "schema_version": "1.0",
        "summary": {
            "jel_principal_categories": len(jel_catalog),
            "jel_categories_with_mapped_indicators": sum(
                bool(item["indicator_codes"])
                for item in jel_catalog.values()
            ),
            "economies": len(countries),
            "indicators": len(series),
            "observations": total,
            "association_analyses": len(comparisons),
            "forecast_benchmarks": len(forecast_rows),
            "experimental_estimates_retained": sum(
                item["experimental_point_estimate"] is not None
                for item in forecast_rows
            )
        },
        "jel_catalog": jel_catalog,
        "indicator_diagnostics": diagnostics,
        "country_profiles": country_profiles,
        "statistical_associations": comparisons,
        "experimental_forecasts": forecasts,
        "provenance": {
            "portal_sha256": portal_hash,
            "dataset_sha256": portal["briefing"]["dataset_sha256"],
            "classification_reference":
                "https://www.aeaweb.org/econlit/jelCodes.php",
            "data_source": "World Bank WDI",
            "classification_method":
                "Platform-authored principal-category mapping",
            "paid_api_calls": 0
        },
        "limitations": [
            "Principal JEL headings are not full subcode coverage.",
            "No claim that all disciplines have quantitative datasets.",
            "Correlations do not identify causal effects.",
            "Cross-country observations are equally weighted.",
            "Latest observations can have different reference years.",
            "Experimental forecasts use revised historical observations.",
            "No calibrated prediction intervals or real-time vintage tests."
        ]
    }


def self_test():
    require(
        len(JEL) == 20,
        "Principal JEL catalog incomplete"
    )

    print("PASS: All 20 principal JEL classifications")

    require(
        rank_values([10, 20, 20, 40])
        == [1, 2.5, 2.5, 4],
        "Incorrect tied ranks"
    )

    print("PASS: Spearman tied-rank method")

    require(
        contiguous_suffix({
            2019: 1,
            2021: 2,
            2022: 3
        }) == [[2021, 2], [2022, 3]],
        "Historical gap ignored"
    )

    print("PASS: Historical gaps not interpolated")

    record = {
        "hist": [
            [2015 + i, float(i)]
            for i in range(10)
        ]
    }

    result = experimental_forecast(
        record,
        "NY.GDP.MKTP.KD.ZG",
        2024
    )

    require(result["model"] == "drift", "Model selection failed")

    require(
        result["holdout_mae"] == 0,
        "Incorrect holdout error"
    )

    require(
        result["experimental_point_estimate"] == 10,
        "Incorrect experimental forecast"
    )

    print("PASS: Chronological model selection and testing")


def atomic_write(payload):
    text = json.dumps(
        payload,
        ensure_ascii=False,
        indent=2,
        allow_nan=False
    )

    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=OUTPUT.parent,
            prefix=".research_",
            suffix=".tmp",
            delete=False
        ) as handle:
            temporary = Path(handle.name)
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())

        os.chmod(temporary, 0o644)
        os.replace(temporary, OUTPUT)

    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def main():
    parser = argparse.ArgumentParser()

    group = parser.add_mutually_exclusive_group()

    group.add_argument("--self-test", action="store_true")
    group.add_argument("--preview", action="store_true")
    group.add_argument("--verify-existing", action="store_true")

    args = parser.parse_args()

    if args.self_test:
        self_test()

    portal, portal_hash = read_portal()

    result = build(portal, portal_hash)

    json.dumps(result, allow_nan=False)

    print(json.dumps(result["summary"], indent=2))

    if args.verify_existing:
        existing = load_json(OUTPUT.read_bytes())

        require(
            existing == result,
            "Research intelligence differs from validated source"
        )

        print("PASS: Complete research intelligence verified")

    elif args.self_test:
        print("ALL RESEARCH INTELLIGENCE TESTS PASSED")
        print("No files modified.")

    elif args.preview:
        for code, item in result["jel_catalog"].items():
            print(
                code,
                item["name"],
                "| Indicators:",
                item["indicator_count"],
                "|", item["status"]
            )

        print("PREVIEW PASSED. No files modified.")

    else:
        atomic_write(result)

        require(
            load_json(OUTPUT.read_bytes()) == result,
            "Output verification failed"
        )

        print("SUCCESS: Research intelligence generated")
        print("Output: docs/data/research_intelligence.json")
        print("Paid API calls: 0")


if __name__ == "__main__":
    main()
