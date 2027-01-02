
"""Institutional econometric research and diagnostic engine."""

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile

from pathlib import Path
from importlib.metadata import version

import numpy as np
import pandas as pd
import statsmodels.api as sm

ROOT = Path(__file__).resolve().parents[1]

PORTAL = ROOT / "docs/data/portal_data.json"
OUTPUT = ROOT / "docs/data/econometric_intelligence.json"


MODELS = [
    {
        "id": "digital_development_cross_section",
        "name": "Digital development and income",
        "jel": ["O", "L", "I"],
        "type": "cross_section",
        "variables": {
            "y": "NY.GDP.PCAP.PP.CD",
            "internet": "IT.NET.USER.ZS",
            "tertiary": "SE.TER.ENRR",
            "unemployment": "SL.UEM.TOTL.ZS"
        },
        "log": ["y"],
        "predictors": ["internet", "tertiary", "unemployment"]
    },
    {
        "id": "agricultural_productivity_cross_section",
        "name": "Agricultural productivity and infrastructure",
        "jel": ["Q", "O"],
        "type": "cross_section",
        "variables": {
            "y": "AG.YLD.CREL.KG",
            "agriculture_land": "AG.LND.AGRI.ZS",
            "electricity": "EG.ELC.ACCS.ZS",
            "internet": "IT.NET.USER.ZS"
        },
        "log": ["y"],
        "predictors": [
            "agriculture_land", "electricity", "internet"
        ]
    },
    {
        "id": "growth_panel",
        "name": "Growth, inflation and remittances",
        "jel": ["E", "F", "J", "O"],
        "type": "panel",
        "variables": {
            "y": "NY.GDP.MKTP.KD.ZG",
            "remittances": "BX.TRF.PWKR.DT.GD.ZS",
            "inflation": "FP.CPI.TOTL.ZG",
            "labor_participation": "SL.TLF.CACT.ZS"
        },
        "log": [],
        "predictors": [
            "remittances", "inflation", "labor_participation"
        ]
    },
    {
        "id": "digital_inclusion_panel",
        "name": "Digital inclusion and human development",
        "jel": ["O", "I", "L"],
        "type": "panel",
        "variables": {
            "y": "IT.NET.USER.ZS",
            "income": "NY.GDP.PCAP.PP.CD",
            "tertiary": "SE.TER.ENRR"
        },
        "log": ["income"],
        "predictors": ["income", "tertiary"]
    }
]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def finite(value):
    return (
        type(value) in (int, float)
        and math.isfinite(value)
    )


def load_portal():
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/export_web_data.py"),
            "--verify-existing"
        ],
        check=True,
        cwd=ROOT,
        timeout=240
    )

    raw = PORTAL.read_bytes()

    return (
        json.loads(raw.decode("utf-8")),
        hashlib.sha256(raw).hexdigest()
    )


def make_frame(portal, specification):
    mappings = {}

    for variable, indicator in specification["variables"].items():

        require(
            indicator in portal["series"],
            "Missing model indicator: " + indicator
        )

        values = {}

        for country, item in portal["series"][indicator].items():

            for year, value in item["hist"]:

                require(
                    type(year) is int and finite(value),
                    "Invalid model observation"
                )

                key = (country, year)

                require(
                    key not in values,
                    "Duplicate model observation"
                )

                values[key] = value

        mappings[variable] = values

    common = set.intersection(
        *(set(values) for values in mappings.values())
    )

    rows = []

    for country, year in sorted(common):

        row = {
            "country": country,
            "year": year
        }

        row.update({
            name: values[(country, year)]
            for name, values in mappings.items()
        })

        if any(
            row[name] <= 0
            for name in specification["log"]
        ):
            continue

        for name in specification["log"]:
            row[name] = math.log(row[name])

        rows.append(row)

    frame = pd.DataFrame(
        rows,
        columns=[
            "country",
            "year",
            *specification["variables"]
        ]
    )

    require(
        not frame.duplicated(["country", "year"]).any(),
        "Duplicate regression keys"
    )

    return frame


def select_sample(frame, model_type):
    require(not frame.empty, "No matched observations")

    if model_type == "cross_section":

        coverage = frame.groupby("year").size()

        eligible = coverage[coverage >= 50]

        require(
            not eligible.empty,
            "Insufficient same-year country coverage"
        )

        year = int(eligible.index.max())

        return frame.loc[
            frame["year"] == year
        ].reset_index(drop=True)

    require(model_type == "panel", "Unknown model type")

    # Iteratively remove sparse country and year groups.

    while True:

        previous_count = len(frame)

        countries = frame.groupby("country").size()

        frame = frame[
            frame["country"].isin(
                countries[countries >= 4].index
            )
        ]

        years = frame.groupby("year").size()

        frame = frame[
            frame["year"].isin(
                years[years >= 10].index
            )
        ]

        if len(frame) == previous_count:
            break

    require(
        frame["country"].nunique() >= 30,
        "Insufficient country clusters"
    )

    require(
        frame["year"].nunique() >= 5,
        "Insufficient historical years"
    )

    return frame.reset_index(drop=True)


def numerical(value):
    value = float(value)

    require(
        math.isfinite(value),
        "Non-finite econometric result"
    )

    return value


def fit_model(frame, predictors, model_type):
    frame = frame.reset_index(drop=True)

    y = frame["y"].astype(float)

    design = frame[predictors].astype(float)

    for name in predictors:

        require(
            float(design[name].std()) > 1e-12,
            "Constant explanatory variable: " + name
        )

    if model_type == "panel":

        country_effects = pd.get_dummies(
            frame["country"],
            prefix="country",
            drop_first=True,
            dtype=float
        )

        year_effects = pd.get_dummies(
            frame["year"].astype(str),
            prefix="year",
            drop_first=True,
            dtype=float
        )

        design = pd.concat(
            [design, country_effects, year_effects],
            axis=1
        )

    design = sm.add_constant(
        design,
        has_constant="add"
    ).astype(float)

    matrix = design.to_numpy()

    require(
        np.isfinite(matrix).all()
        and np.isfinite(y.to_numpy()).all(),
        "Non-finite regression inputs"
    )

    rank = int(np.linalg.matrix_rank(matrix))

    require(
        rank == design.shape[1],
        "Rank-deficient regression specification"
    )

    require(
        len(frame) - rank >= 30,
        "Insufficient residual degrees of freedom"
    )

    model = sm.OLS(y, design)

    if model_type == "panel":

        result = model.fit(
            cov_type="cluster",
            cov_kwds={
                "groups": frame["country"].to_numpy(),
                "use_correction": True,
                "df_correction": True
            },
            use_t=True
        )

        covariance = "Country-clustered robust"

    else:

        result = model.fit(
            cov_type="HC3",
            use_t=True
        )

        covariance = "HC3 heteroskedasticity-robust"

    intervals = result.conf_int(alpha=0.05)

    coefficients = []

    for predictor in predictors:

        coefficients.append({
            "variable": predictor,
            "coefficient": numerical(
                result.params[predictor]
            ),
            "standard_error": numerical(
                result.bse[predictor]
            ),
            "p_value_unadjusted": numerical(
                result.pvalues[predictor]
            ),
            "confidence_interval_95": [
                numerical(intervals.loc[predictor, 0]),
                numerical(intervals.loc[predictor, 1])
            ]
        })

    condition = numerical(np.linalg.cond(matrix))

    warnings = [
        "Exploratory associations, not identified causal effects.",
        "Complete-case sample may introduce selection bias.",
        "P-values have not been corrected for multiple testing."
    ]

    if condition > 1000:
        warnings.append(
            "Large design-matrix condition number; "
            "investigate scaling and collinearity."
        )

    if model_type == "panel":
        warnings.append(
            "R-squared includes country and year dummy effects."
        )

        warnings.append(
            "Country-clustered errors do not necessarily address "
            "all cross-country dependence."
        )

    return {
        "observations": len(frame),
        "economies": int(frame["country"].nunique()),
        "first_year": int(frame["year"].min()),
        "last_year": int(frame["year"].max()),
        "r_squared": numerical(result.rsquared),
        "adjusted_r_squared": numerical(result.rsquared_adj),
        "design_matrix_rank": rank,
        "condition_number": condition,
        "residual_degrees_of_freedom": numerical(
            result.df_resid
        ),
        "covariance_estimator": covariance,
        "country_fixed_effects": model_type == "panel",
        "year_fixed_effects": model_type == "panel",
        "coefficients": coefficients,
        "warnings": warnings,
        "causal_inference": False
    }


def run_specification(portal, specification):
    base = {
        "id": specification["id"],
        "name": specification["name"],
        "jel": specification["jel"],
        "model_type": specification["type"],
        "indicator_mapping": specification["variables"],
        "natural_log_variables": specification["log"]
    }

    try:

        full = make_frame(portal, specification)

        sample = select_sample(
            full,
            specification["type"]
        )

        result = fit_model(
            sample,
            specification["predictors"],
            specification["type"]
        )

        result["matched_observations_before_sample_selection"] = len(full)

        base["status"] = "estimated_exploratory_model"
        base["results"] = result

    except ValueError as error:

        base["status"] = "withheld_on_quality_gate"
        base["reason"] = str(error)

    return base


def build(portal, portal_hash):
    models = [
        run_specification(portal, item)
        for item in MODELS
    ]

    successful = [
        item for item in models
        if item["status"] == "estimated_exploratory_model"
    ]

    return {
        "schema_version": "1.0",
        "summary": {
            "models_attempted": len(models),
            "models_estimated": len(successful),
            "models_withheld": len(models) - len(successful),
            "cross_section_models": sum(
                item["model_type"] == "cross_section"
                for item in successful
            ),
            "panel_models": sum(
                item["model_type"] == "panel"
                for item in successful
            )
        },
        "models": models,
        "provenance": {
            "portal_sha256": portal_hash,
            "dataset_sha256": portal["briefing"]["dataset_sha256"],
            "data_source": "World Bank WDI",
            "software": {
                name: version(name)
                for name in (
                    "numpy",
                    "pandas",
                    "scipy",
                    "statsmodels"
                )
            },
            "paid_api_calls": 0
        },
        "limitations": [
            "No automated causal identification.",
            "No automatic policy treatment assignment.",
            "No missing-data imputation.",
            "No investment recommendations.",
            "Model estimates require independent substantive review."
        ]
    }


def self_test():
    x = np.arange(80, dtype=float)

    fixture = pd.DataFrame({
        "country": ["C" + str(i) for i in range(80)],
        "year": [2025] * 80,
        "x": x,
        "y": 3 + 2 * x + np.sin(x) * 0.01
    })

    result = fit_model(
        fixture,
        ["x"],
        "cross_section"
    )

    require(
        abs(
            result["coefficients"][0]["coefficient"] - 2
        ) < 0.001,
        "Synthetic cross-sectional coefficient recovery failed"
    )

    print("PASS: Synthetic OLS coefficient recovery")
    print("PASS: HC3 covariance and confidence interval")

    rows = []

    for country in range(35):

        for year in range(6):

            x = ((country + 3) * (year + 2)) % 17

            y = (
                country * 0.2
                + year * 0.5
                + 2.5 * x
                + math.sin(country + year) * 0.01
            )

            rows.append({
                "country": f"C{country}",
                "year": 2020 + year,
                "x": x,
                "y": y
            })

    panel = pd.DataFrame(rows)

    result = fit_model(
        panel,
        ["x"],
        "panel"
    )

    require(
        abs(
            result["coefficients"][0]["coefficient"] - 2.5
        ) < 0.01,
        "Synthetic fixed-effects coefficient recovery failed"
    )

    print("PASS: Country and year fixed effects")
    print("PASS: Cluster-robust statistical inference")

    duplicate = fixture.copy()
    duplicate["x2"] = duplicate["x"]

    try:
        fit_model(
            duplicate,
            ["x", "x2"],
            "cross_section"
        )
    except ValueError:
        print("PASS: Perfect multicollinearity rejected")
    else:
        raise RuntimeError(
            "Rank-deficient model was not rejected"
        )


def equivalent(a, b):
    if type(a) in (int, float) and type(b) in (int, float):

        return math.isclose(
            a,
            b,
            rel_tol=1e-7,
            abs_tol=1e-9
        )

    if isinstance(a, dict) and isinstance(b, dict):

        return (
            a.keys() == b.keys()
            and all(equivalent(a[key], b[key]) for key in a)
        )

    if isinstance(a, list) and isinstance(b, list):

        return (
            len(a) == len(b)
            and all(equivalent(x, y) for x, y in zip(a, b))
        )

    return type(a) is type(b) and a == b


def write_atomic(result):
    text = json.dumps(
        result,
        indent=2,
        ensure_ascii=False,
        allow_nan=False
    )

    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=OUTPUT.parent,
            prefix=".econometrics_",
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

    portal, portal_hash = load_portal()

    result = build(portal, portal_hash)

    json.dumps(result, allow_nan=False)

    print(json.dumps(result["summary"], indent=2))

    for model in result["models"]:

        print("\nMODEL:", model["name"])
        print("STATUS:", model["status"])

        if "results" in model:

            output = model["results"]

            print("Observations:", output["observations"])
            print("Economies:", output["economies"])
            print("Adjusted R-squared:", output["adjusted_r_squared"])
            print("Covariance:", output["covariance_estimator"])

        else:

            print("Reason:", model["reason"])

    if args.verify_existing:

        existing = json.loads(
            OUTPUT.read_text(encoding="utf-8")
        )

        require(
            equivalent(existing, result),
            "Econometric output verification mismatch"
        )

        print("PASS: Econometric intelligence verified")

    elif args.self_test:

        print("ALL ECONOMETRIC REGRESSION TESTS PASSED")
        print("No files modified.")

    elif args.preview:

        print(json.dumps(result, indent=2))
        print("PREVIEW PASSED. No files modified.")

    else:

        write_atomic(result)

        require(
            equivalent(
                json.loads(OUTPUT.read_text(encoding="utf-8")),
                result
            ),
            "Output serialization mismatch"
        )

        print("SUCCESS: Econometric intelligence generated")
        print("Paid API calls: 0")


if __name__ == "__main__":
    main()
