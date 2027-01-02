
"""
Global Economic Intelligence
Scientific Data Quality and Econometric Robustness Engine.

Preserves original source observations.
Flags potential anomalies without silently deleting data.
Performs independent statistical sensitivity analyses.
"""

import argparse
import hashlib
import json
import math
import os
import tempfile

from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import statsmodels
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parents[1]

DATASET = ROOT / "data/clean_indicators.parquet"

OUTPUT = ROOT / "data/scientific_quality_report.json"

TAX = "GC.TAX.TOTL.GD.ZS"
DEBT = "GC.DOD.TOTL.GD.ZS"
INFLATION = "FP.CPI.TOTL.ZG"
GROWTH = "NY.GDP.MKTP.KD.ZG"
REMITTANCE = "BX.TRF.PWKR.DT.GD.ZS"
LABOR = "SL.TLF.CACT.ZS"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def number(value):
    value = float(value)

    if not math.isfinite(value):
        raise ValueError("Non-finite statistical result")

    return value


def classify(code, value):

    if code == TAX and (value < 0 or value > 100):
        return (
            "fiscal_ratio_review",
            "Verify fiscal coverage, denominator and reporting units."
        )

    if code == DEBT and (value < 0 or value > 1000):
        return (
            "fiscal_ratio_review",
            "Verify debt definition, GDP denominator and reporting units."
        )

    if code == INFLATION and value > 100:
        return (
            "extreme_inflation",
            "Potential genuine economic shock. Assess model influence."
        )

    if code == INFLATION and value <= -100:
        return (
            "inflation_definition_review",
            "Verify price-index definition and source observation."
        )

    return None


def load_dataset():

    df = pd.read_parquet(DATASET)

    required = {
        "country_iso3",
        "country_name",
        "indicator_code",
        "year",
        "value",
        "unit"
    }

    if not required.issubset(df.columns):
        raise ValueError("Required dataset columns missing")

    keys = ["country_iso3", "indicator_code", "year"]

    if df.duplicated(keys).any():
        raise ValueError("Duplicate country-indicator-year observations")

    df["value"] = pd.to_numeric(
        df["value"],
        errors="raise"
    )

    if not np.isfinite(df["value"].to_numpy()).all():
        raise ValueError("Dataset contains non-finite values")

    return df


def anomaly_audit(df):

    results = []

    selected = df[
        df["indicator_code"].isin(
            [TAX, DEBT, INFLATION]
        )
    ]

    for row in selected.itertuples(index=False):

        decision = classify(
            row.indicator_code,
            float(row.value)
        )

        if decision is None:
            continue

        category, explanation = decision

        results.append({
            "country_iso3": row.country_iso3,
            "country_name": row.country_name,
            "indicator_code": row.indicator_code,
            "year": int(row.year),
            "value": number(row.value),
            "unit": row.unit,
            "classification": category,
            "reason": explanation,
            "source_observation_preserved": True,
            "confirmed_source_error": False
        })

    return sorted(
        results,
        key=lambda row: (
            row["indicator_code"],
            row["country_iso3"],
            row["year"]
        )
    )


def correlation_statistics(frame):

    if len(frame) < 3:
        return {
            "status": "withheld_insufficient_sample",
            "economies": len(frame)
        }

    if (frame.nunique() < 2).any():
        return {
            "status": "withheld_constant_variable",
            "economies": len(frame)
        }

    return {
        "status": "estimated",
        "economies": int(len(frame)),
        "pearson": number(
            frame.corr(method="pearson").iloc[0, 1]
        ),
        "spearman": number(
            frame.corr(method="spearman").iloc[0, 1]
        )
    }


def fiscal_sensitivity(wide):

    result = []

    for year in sorted(
        wide.index.get_level_values("year").unique()
    ):

        frame = wide.xs(
            year,
            level="year"
        )[[TAX, DEBT]].dropna()

        if len(frame) < 10:
            continue

        mask = (
            frame[TAX].between(0, 100)
            & frame[DEBT].between(0, 1000)
        )

        screened = frame.loc[mask]

        original = correlation_statistics(frame)

        alternative = correlation_statistics(screened)

        excluded = frame.loc[~mask].index.tolist()

        change = None

        if (
            original["status"] == "estimated"
            and alternative["status"] == "estimated"
        ):
            change = abs(
                original["pearson"]
                - alternative["pearson"]
            )

        if change is None:
            interpretation = "insufficient_robustness_evidence"

        elif change >= 0.30:
            interpretation = "high_sensitivity_withhold_headline"

        elif change >= 0.10:
            interpretation = "material_sensitivity"

        else:
            interpretation = "limited_sensitivity_to_screen"

        result.append({
            "year": int(year),
            "original": original,
            "alternative": alternative,
            "screened_economies": sorted(excluded),
            "absolute_pearson_change": change,
            "interpretation": interpretation
        })

    return result


def prune_panel(frame):

    frame = frame.copy()

    while True:

        previous_size = len(frame)

        country_counts = frame.groupby(
            "country"
        )["country"].transform("size")

        frame = frame.loc[country_counts >= 4]

        year_counts = frame.groupby(
            "year"
        )["year"].transform("size")

        frame = frame.loc[year_counts >= 10]

        if len(frame) == previous_size:
            return frame.copy()


def estimate_panel(frame, specification, variable):

    frame = prune_panel(frame)

    economies = int(frame["country"].nunique())

    years = int(frame["year"].nunique())

    if economies < 30 or years < 5:
        return {
            "status": "withheld_insufficient_sample",
            "specification": specification,
            "economies": economies,
            "years": years
        }

    formula = (
        f"growth ~ remittances + {variable} "
        "+ labor + C(country) + C(year)"
    )

    model = smf.ols(
        formula,
        data=frame,
        missing="raise"
    )

    design = model.exog

    if np.linalg.matrix_rank(design) < design.shape[1]:
        return {
            "status": "withheld_rank_deficiency",
            "specification": specification
        }

    fitted = model.fit(
        cov_type="cluster",
        cov_kwds={"groups": frame["country"]},
        use_t=True
    )

    interval = fitted.conf_int(alpha=0.05)

    row = {
        "variable": variable,
        "coefficient": number(fitted.params[variable]),
        "standard_error": number(fitted.bse[variable]),
        "p_value_unadjusted": number(fitted.pvalues[variable]),
        "confidence_interval_95": [
            number(interval.loc[variable, 0]),
            number(interval.loc[variable, 1])
        ]
    }

    if variable == "inflation_asinh":
        row["marginal_effect_at_5_percent"] = (
            row["coefficient"] / math.sqrt(26)
        )

    return {
        "status": "estimated_exploratory_model",
        "specification": specification,
        "observations": int(fitted.nobs),
        "economies": economies,
        "years": years,
        "first_year": int(frame["year"].min()),
        "last_year": int(frame["year"].max()),
        "covariance": "country_cluster_robust",
        "condition_number": number(fitted.condition_number),
        "r_squared": number(fitted.rsquared),
        "inflation_term": row
    }


def inflation_sensitivity(wide):

    frame = wide[
        [GROWTH, REMITTANCE, INFLATION, LABOR]
    ].dropna().reset_index()

    frame = frame.rename(columns={
        "country_iso3": "country",
        GROWTH: "growth",
        REMITTANCE: "remittances",
        INFLATION: "inflation",
        LABOR: "labor"
    })

    frame = prune_panel(frame)

    frame["inflation_asinh"] = np.arcsinh(
        frame["inflation"]
    )

    extreme = frame.loc[
        frame["inflation"] > 100,
        ["country", "year", "inflation"]
    ]

    screened = frame.loc[
        frame["inflation"].between(-99.999999, 100)
    ].copy()

    results = [
        estimate_panel(
            frame,
            "raw_inflation_full_sample",
            "inflation"
        ),
        estimate_panel(
            frame,
            "asinh_inflation_full_sample",
            "inflation_asinh"
        ),
        estimate_panel(
            screened,
            "raw_inflation_screened_sample",
            "inflation"
        )
    ]

    return {
        "interpretation": (
            "Sensitivity specifications are exploratory. "
            "Different samples and nonlinear transformations "
            "are not directly equivalent estimands."
        ),
        "extreme_observations": [
            {
                "country": row.country,
                "year": int(row.year),
                "inflation": number(row.inflation)
            }
            for row in extreme.itertuples(index=False)
        ],
        "models": results
    }


def build_report():

    before = sha256(DATASET)

    df = load_dataset()

    wide = df.pivot(
        index=["country_iso3", "year"],
        columns="indicator_code",
        values="value"
    )

    anomalies = anomaly_audit(df)

    fiscal = fiscal_sensitivity(wide)

    inflation = inflation_sensitivity(wide)

    if before != sha256(DATASET):
        raise RuntimeError(
            "Source dataset changed during analysis"
        )

    fiscal_flags = sum(
        row["classification"] == "fiscal_ratio_review"
        for row in anomalies
    )

    extreme_inflation = sum(
        row["classification"] == "extreme_inflation"
        for row in anomalies
    )

    sensitive_years = [
        row["year"]
        for row in fiscal
        if row["interpretation"]
        == "high_sensitivity_withhold_headline"
    ]

    return {
        "schema_version": "1.0.0",
        "platform": "Global Economic Intelligence",
        "report_type": "scientific_quality_assessment",
        "summary": {
            "observations": int(len(df)),
            "economies": int(df["country_iso3"].nunique()),
            "indicators": int(df["indicator_code"].nunique()),
            "flagged_observations": len(anomalies),
            "fiscal_observations_requiring_review": fiscal_flags,
            "extreme_inflation_observations": extreme_inflation,
            "high_sensitivity_fiscal_years": sensitive_years,
            "publication_status": (
                "scientific_review_required"
                if anomalies
                else "no_flags_from_current_rules"
            )
        },
        "screening_policy": {
            "tax_revenue_percent_gdp": [0, 100],
            "government_debt_percent_gdp": [0, 1000],
            "extreme_inflation_threshold_percent": 100,
            "nature": (
                "Platform-authored screening thresholds. "
                "Not universally valid economic bounds."
            ),
            "automatic_source_deletion": False,
            "automatic_source_correction": False
        },
        "flagged_observations": anomalies,
        "fiscal_correlation_sensitivity": fiscal,
        "inflation_model_sensitivity": inflation,
        "publication_policy": [
            "Preserve original source observations.",
            "Label flagged values in analytical applications.",
            "Withhold highly sensitive headline correlations.",
            "Do not interpret exploratory regression as causal.",
            "Verify source definitions before correcting observations.",
            "Do not suppress genuine historical economic shocks."
        ],
        "provenance": {
            "dataset_sha256": before,
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "statsmodels": statsmodels.__version__,
            "paid_api_calls": 0
        },
        "limitations": [
            "Screening covers three selected indicators.",
            "Flags do not establish that source data are erroneous.",
            "Panel models use complete cases.",
            "P-values are not adjusted for multiple testing.",
            "Clustered errors do not ensure robustness to all "
            "cross-country dependence."
        ]
    }


def write_report(report):

    content = json.dumps(
        report,
        indent=2,
        allow_nan=False,
        ensure_ascii=False
    ) + "\n"

    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=OUTPUT.parent,
        delete=False
    ) as handle:

        temporary = Path(handle.name)

        handle.write(content)

    try:
        os.replace(temporary, OUTPUT)

    finally:
        temporary.unlink(missing_ok=True)


def self_test():

    assert classify(TAX, 25) is None
    assert classify(TAX, 61004) is not None
    assert classify(DEBT, 120) is None
    assert classify(DEBT, 1200000) is not None
    assert classify(INFLATION, 65000)[0] == "extreme_inflation"

    print("PASS: Economic screening rules")

    fixture = pd.DataFrame({
        TAX: [10, 20, 30, 40, 61004],
        DEBT: [40, 10, 10, 40, 345000]
    })

    original = correlation_statistics(fixture)

    screened = correlation_statistics(
        fixture.iloc[:4]
    )

    assert original["pearson"] > 0.99

    assert abs(screened["pearson"]) < 0.000001

    print("PASS: Influential-observation regression test")

    report = build_report()

    assert report["provenance"]["dataset_sha256"] == sha256(DATASET)

    assert report["summary"]["observations"] > 0

    json.dumps(report, allow_nan=False)

    print("PASS: Source integrity and finite JSON")

    print("ALL SCIENTIFIC QUALITY TESTS PASSED")


def equivalent(left, right):

    if type(left) is not type(right):
        return False

    if isinstance(left, float):
        return math.isclose(
            left, right,
            rel_tol=1e-8,
            abs_tol=1e-10
        )

    if isinstance(left, dict):
        return (
            left.keys() == right.keys()
            and all(
                equivalent(left[key], right[key])
                for key in left
            )
        )

    if isinstance(left, list):
        return (
            len(left) == len(right)
            and all(
                equivalent(a, b)
                for a, b in zip(left, right)
            )
        )

    return left == right


def main():

    parser = argparse.ArgumentParser()

    mode = parser.add_mutually_exclusive_group()

    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--verify-existing", action="store_true")

    args = parser.parse_args()

    if args.self_test:
        self_test()
        return

    report = build_report()

    print("\nSCIENTIFIC QUALITY SUMMARY")

    print(json.dumps(report["summary"], indent=2))

    print("\nFISCAL CORRELATION SENSITIVITY")

    for row in report["fiscal_correlation_sensitivity"]:
        print(json.dumps(row, allow_nan=False))

    print("\nECONOMETRIC INFLATION SENSITIVITY")

    for model in report["inflation_model_sensitivity"]["models"]:
        print(json.dumps(model, indent=2))

    if args.write:

        write_report(report)

        print("SUCCESS: Local scientific quality report generated")

    elif args.verify_existing:

        saved = json.loads(
            OUTPUT.read_text(encoding="utf-8")
        )

        if not equivalent(saved, report):
            raise ValueError(
                "Scientific quality report does not match current inputs"
            )

        print("PASS: Scientific evidence independently verified")

    else:

        print("Preview only. No files changed.")

    print("Original economic dataset preserved.")
    print("Paid API calls: 0")
    print("No GitHub deployment.")


if __name__ == "__main__":
    main()
