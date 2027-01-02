import json
import os
from datetime import datetime, timezone
import pandas as pd
import requests
import argparse
import hashlib
import shutil
import tempfile
from pathlib import Path
import numpy as np
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

SESSION = requests.Session()

RETRY = Retry(
    total=2,
    connect=2,
    read=2,
    status=2,
    backoff_factor=1,
    status_forcelist=(429, 500, 502, 503, 504),
    allowed_methods=frozenset(["GET"]),
    respect_retry_after_header=True
)

SESSION.mount(
    "https://",
    HTTPAdapter(max_retries=RETRY)
)

WB_BASE = "https://api.worldbank.org/v2"
IMF_BASE = "https://www.imf.org/external/datamapper/api/v1"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}
CONFIG_PATH = "config/indicators.json"
OUTPUT_PARQUET = "data/clean_indicators.parquet"
AUDIT_LOG_PATH = "data/audit_log.json"

def fetch_country_metadata():
    url = f"{WB_BASE}/country"
    params = {"format": "json", "per_page": 400}
    r = SESSION.get(url, params=params, headers=HEADERS, timeout=(10, 45))
    r.raise_for_status()
    payload = r.json()

    if (
        not isinstance(payload, list)
        or len(payload) != 2
        or not isinstance(payload[0], dict)
        or not isinstance(payload[1], list)
        or int(payload[0].get("pages", 1)) != 1
    ):
        raise ValueError("Invalid or incomplete country metadata")

    data = payload[1]
    valid = {}
    for item in data:
        if item.get("region", {}).get("id") != "NA" and item.get("id"):
            valid[item["id"]] = {
                "country_name": item["name"],
                "region": item.get("region", {}).get("value", "Unknown"),
                "income_level": item.get("incomeLevel", {}).get("value", "Unknown")
            }
    return valid

def fetch_wb_indicator(cfg, valid_countries, now_utc):
    code = cfg["code"]
    rows = []
    page = 1
    while True:
        url = f"{WB_BASE}/country/all/indicator/{code}"
        params = {"format": "json", "date": f"2015:{datetime.now(timezone.utc).year}", "per_page": 5000, "page": page, "source": 2}
        r = SESSION.get(url, params=params, headers=HEADERS, timeout=(10, 45))
        r.raise_for_status()
        payload = r.json()
        if (
            not isinstance(payload, list)
            or len(payload) != 2
            or not isinstance(payload[0], dict)
            or not isinstance(payload[1], list)
            or not payload[1]
        ):
            raise ValueError(
                f"Invalid or empty World Bank response: {code}"
            )
        meta, records = payload[0], payload[1]
        for rec in records:
            iso3 = rec.get("countryiso3code")
            val = rec.get("value")
            if iso3 in valid_countries and val is not None:
                rows.append({
                    "country_iso3": iso3,
                    "country_name": valid_countries[iso3]["country_name"],
                    "region": valid_countries[iso3]["region"],
                    "income_level": valid_countries[iso3]["income_level"],
                    "domain": cfg["domain"],
                    "indicator_code": code,
                    "indicator_name": cfg["name"],
                    "year": int(rec["date"]),
                    "value": float(val),
                    "unit": cfg["unit"],
                    "source_org": "World Bank (WDI)",
                    "fetched_utc": now_utc
                })
        if page >= int(meta.get("pages", 1)):
            break
        page += 1
    return rows

def fetch_imf_indicator(cfg, valid_countries, now_utc):
    code = cfg["code"]
    url = f"{IMF_BASE}/{code}"
    r = SESSION.get(url, headers=HEADERS, timeout=(10, 45))
    r.raise_for_status()
    payload = r.json()
    values = payload.get("values", {}).get(code, {})
    rows = []
    for iso3, year_dict in values.items():
        if iso3 not in valid_countries or not isinstance(year_dict, dict):
            continue
        for yr_str, val in year_dict.items():
            if val is None:
                continue
            try:
                yr = int(yr_str)
                if 2015 <= yr <= 2030:
                    rows.append({
                        "country_iso3": iso3,
                        "country_name": valid_countries[iso3]["country_name"],
                        "region": valid_countries[iso3]["region"],
                        "income_level": valid_countries[iso3]["income_level"],
                        "domain": cfg["domain"],
                        "indicator_code": f"IMF_{code}",
                        "indicator_name": cfg["name"],
                        "year": yr,
                        "value": float(val),
                        "unit": cfg["unit"],
                        "source_org": "IMF (World Economic Outlook)",
                        "fetched_utc": now_utc
                    })
            except (ValueError, TypeError):
                continue
    return rows


def validate_snapshot(df, catalog, old=None):

    required = {
        "country_iso3",
        "country_name",
        "region",
        "income_level",
        "domain",
        "indicator_code",
        "indicator_name",
        "year",
        "value",
        "unit",
        "source_org",
        "fetched_utc"
    }

    key = [
        "country_iso3",
        "indicator_code",
        "year"
    ]

    def require(ok, message):
        if not ok:
            raise ValueError(message)

    # Historical observations and IMF forecasts must not
    # share an unqualified observation schema.

    require(
        not catalog.get("imf_weo"),
        "IMF forecast schema not yet qualified"
    )

    entries = catalog.get("world_bank", [])

    expected = {
        item["code"]: item
        for item in entries
    }

    require(
        bool(expected) and len(expected) == len(entries),
        "Empty or duplicate indicator configuration"
    )

    require(
        required.issubset(df.columns),
        "Incomplete data schema"
    )

    require(
        not df.empty,
        "Empty snapshot"
    )

    require(
        not df[list(required)].isna().any().any(),
        "Missing required fields"
    )

    require(
        not df.duplicated(key).any(),
        "Duplicate observation keys"
    )

    require(
        pd.api.types.is_numeric_dtype(df["value"]),
        "Non-numeric values"
    )

    require(
        np.isfinite(df["value"]).all(),
        "Non-finite values"
    )

    require(
        pd.api.types.is_integer_dtype(df["year"]),
        "Invalid year dtype"
    )

    require(
        df["year"].between(
            2015,
            datetime.now(timezone.utc).year
        ).all(),
        "Invalid observation year"
    )

    require(
        df["country_iso3"].str.fullmatch(
            r"[A-Z]{3}"
        ).all(),
        "Invalid economy identifier"
    )

    require(
        set(df["indicator_code"]) == set(expected),
        "Indicator coverage mismatch"
    )

    require(
        df["source_org"].eq("World Bank (WDI)").all(),
        "Unexpected provider"
    )

    # Validate indicator names, domains and units.

    for column, field in [
        ("indicator_name", "name"),
        ("domain", "domain"),
        ("unit", "unit")
    ]:

        mapping = {
            code: item[field]
            for code, item in expected.items()
        }

        require(
            df[column].eq(
                df["indicator_code"].map(mapping)
            ).all(),
            f"Configuration mismatch: {column}"
        )

    # Check selected indicators with defined percentage
    # or index boundaries.

    for code in (
        "IT.NET.USER.ZS",
        "EG.ELC.ACCS.ZS",
        "SL.UEM.TOTL.ZS",
        "SI.POV.GINI"
    ):

        values = df.loc[
            df["indicator_code"].eq(code),
            "value"
        ]

        require(
            values.between(0, 100).all(),
            f"Out-of-range values: {code}"
        )

    # Preserve historical observation coverage.
    # A new snapshot must retain at least 95% of the
    # previous observations for each existing indicator.

    if old is not None:

        old_keys = old[key].drop_duplicates()

        overlap = old_keys.merge(
            df[key],
            how="inner",
            on=key
        )

        for code, count in (
            old_keys.groupby("indicator_code")
            .size()
            .items()
        ):

            retained = int(
                overlap["indicator_code"].eq(code).sum()
            )

            require(
                retained / count >= 0.95,
                f"Coverage loss for {code}: "
                f"{retained}/{count} retained"
            )

    return {
        "rows": int(len(df)),
        "economies": int(df.country_iso3.nunique()),
        "indicators": int(df.indicator_code.nunique())
    }


def self_test(df, catalog):

    print("\nRUNNING SCIENTIFIC REGRESSION TESTS")

    validate_snapshot(df, catalog, df)

    print("PASS: Existing dataset")

    first_code = df["indicator_code"].iloc[0]

    indexes = df.loc[
        df["indicator_code"].eq(first_code)
    ].index

    duplicate = pd.concat(
        [df, df.iloc[:1]],
        ignore_index=True
    )

    missing_series = df.loc[
        df["indicator_code"].ne(first_code)
    ]

    invalid_values = df.copy()
    invalid_values.loc[
        invalid_values.index[0], "value"
    ] = np.inf

    coverage_loss = df.drop(
        indexes[:max(1, len(indexes) // 10)]
    )

    cases = [
        ("Duplicate observations", duplicate),
        ("Missing indicator", missing_series),
        ("Invalid numeric value", invalid_values),
        ("Excessive coverage loss", coverage_loss)
    ]

    for name, candidate in cases:

        try:
            validate_snapshot(candidate, catalog, df)

        except ValueError as exc:
            print(f"PASS: {name} rejected — {exc}")

        else:
            raise AssertionError(
                f"TEST FAILED: {name} was accepted"
            )

    print("ALL SCIENTIFIC REGRESSION TESTS PASSED")


def sha256(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def publish_snapshot(df, audit, catalog):

    destination = Path(OUTPUT_PARQUET)
    audit_path = Path(AUDIT_LOG_PATH)

    destination.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with tempfile.TemporaryDirectory(
        dir=destination.parent
    ) as temporary:

        stage = Path(temporary)

        staged_data = stage / "candidate.parquet"
        staged_audit = stage / "candidate_audit.json"
        previous_data = stage / "previous.parquet"

        had_previous = destination.exists()

        if had_previous:
            shutil.copy2(
                destination,
                previous_data
            )

        df.to_parquet(
            staged_data,
            index=False
        )

        # Verify that the saved Parquet data is readable
        # and passes the complete structural validation.

        persisted = pd.read_parquet(staged_data)

        validate_snapshot(
            persisted,
            catalog
        )

        audit["dataset_sha256"] = sha256(
            staged_data
        )

        audit["config_sha256"] = sha256(
            CONFIG_PATH
        )

        staged_audit.write_text(
            json.dumps(
                audit,
                indent=2,
                allow_nan=False
            ),
            encoding="utf-8"
        )

        # Each replacement is atomic for its own file.
        # Restore the previous dataset if audit replacement
        # fails during normal execution.

        os.replace(
            staged_data,
            destination
        )

        try:
            os.replace(
                staged_audit,
                audit_path
            )

        except Exception:
            if had_previous:
                os.replace(
                    previous_data,
                    destination
                )
            else:
                destination.unlink(missing_ok=True)
            raise

    print("SUCCESS: Validated snapshot saved locally")
    print("Dataset SHA-256:", audit["dataset_sha256"])


def main():

    parser = argparse.ArgumentParser(
        description="Scientific WDI ingestion and validation"
    )

    mode = parser.add_mutually_exclusive_group()

    mode.add_argument(
        "--check-existing",
        action="store_true"
    )

    mode.add_argument(
        "--self-test",
        action="store_true"
    )

    mode.add_argument(
        "--dry-run",
        action="store_true"
    )

    args = parser.parse_args()

    catalog = json.loads(
        Path(CONFIG_PATH).read_text(
            encoding="utf-8"
        )
    )

    data_path = Path(OUTPUT_PARQUET)

    old_df = (
        pd.read_parquet(data_path)
        if data_path.exists()
        else None
    )

    if args.check_existing or args.self_test:

        if old_df is None:
            raise RuntimeError(
                "Existing dataset not found"
            )

        results = validate_snapshot(
            old_df,
            catalog
        )

        print(json.dumps(results, indent=2))
        print("Dataset SHA-256:", sha256(data_path))

        if args.self_test:
            self_test(old_df, catalog)

        print("No data downloaded or files modified.")

        return

    if catalog.get("imf_weo"):
        raise RuntimeError(
            "IMF ingestion requires the forecast-aware schema."
        )

    configured = catalog.get("world_bank", [])

    if not configured:
        raise RuntimeError(
            "No World Bank indicators configured."
        )

    now_utc = datetime.now(
        timezone.utc
    ).strftime("%Y-%m-%d %H:%M:%S UTC")

    print("Fetching official economy metadata")

    valid_countries = fetch_country_metadata()

    if not valid_countries:
        raise RuntimeError(
            "Economy metadata unavailable"
        )

    print(
        f"{len(valid_countries)} economies and territories"
    )

    all_rows = []
    failures = []
    coverage = {}

    for item in configured:

        code = item["code"]

        print(f"Fetching {code} — {item['name']}")

        try:

            rows = fetch_wb_indicator(
                item,
                valid_countries,
                now_utc
            )

            if not rows:
                raise ValueError(
                    "Provider returned no observations"
                )

            all_rows.extend(rows)

            coverage[code] = {
                "records": len(rows),
                "status": "success"
            }

            print(f"  {len(rows):,} observations")

        except Exception as exc:

            failures.append({
                "code": code,
                "error": str(exc)
            })

            print(f"  FAILED: {exc}")

    # No incomplete publication is allowed.

    if failures:

        print(json.dumps(failures, indent=2))

        raise RuntimeError(
            "Ingestion incomplete. "
            "Previous data retained. "
            "Nothing published."
        )

    if not all_rows:
        raise RuntimeError(
            "No economic observations downloaded"
        )

    df = pd.DataFrame(all_rows)

    df = df.sort_values([
        "country_iso3",
        "indicator_code",
        "year"
    ]).reset_index(drop=True)

    results = validate_snapshot(
        df,
        catalog,
        old_df
    )

    audit = {
        "run_utc": now_utc,
        "schema_version": "1.1",
        "validation_status": "passed",
        "indicators_processed": len(configured),
        "errors": [],
        "total_verified_rows": results["rows"],
        "total_countries": results["economies"],
        "total_indicators": results["indicators"],
        "sources": sorted(
            df.source_org.unique().tolist()
        ),
        "coverage_by_indicator": coverage,
        "coverage_retention_threshold": 0.95,
        "first_observation_year": int(df.year.min()),
        "last_observation_year": int(df.year.max()),
        "paid_api_calls": 0
    }

    print("\nVALIDATION SUMMARY")
    print(json.dumps(results, indent=2))

    if args.dry_run:

        print("DRY RUN PASSED")
        print("No existing data files modified.")

        return

    publish_snapshot(
        df,
        audit,
        catalog
    )



# ==== GEI IMF PILOT V1 ====

IMF_PILOT_BASE = (
    "https://www.imf.org/external/datamapper/api/v2"
)

IMF_PILOT_COUNTRIES = (
    "NPL",
    "IND",
    "USA"
)

IMF_PILOT_YEARS = tuple(
    range(2023, 2032)
)

IMF_PILOT_CODES = {

    "NGDP_RPCH": "Real GDP growth",

    "PCPIPCH": "Average consumer price inflation",

    "GGXWDG_NGDP": "General government gross debt"
}

IMF_PILOT_PATH = Path(
    "data/imf_weo_pilot.json"
)


def imf_pilot_require(condition, message):

    if not condition:

        raise ValueError(message)


def imf_pilot_hash(raw):

    return hashlib.sha256(raw).hexdigest()


def imf_pilot_json(obj):

    return json.dumps(

        obj,

        sort_keys=True,

        ensure_ascii=False,

        allow_nan=False

    ).encode("utf-8")


def imf_pilot_get(endpoint, params=None):

    url = IMF_PILOT_BASE + "/" + endpoint

    with SESSION.get(

        url,

        params=params,

        headers=HEADERS,

        timeout=(10, 35),

        stream=True,

        allow_redirects=False

    ) as response:

        imf_pilot_require(

            response.status_code == 200,

            f"IMF endpoint returned HTTP "
            f"{response.status_code}: {endpoint}"
        )

        parts = bytearray()

        for chunk in response.iter_content(16384):

            parts.extend(chunk)

            imf_pilot_require(

                len(parts) <= 2_000_000,

                "IMF response exceeded size budget"
            )

        raw = bytes(parts)

    obj = json.loads(raw)

    imf_pilot_require(

        isinstance(obj, dict),

        "IMF response is not a JSON object"
    )

    return obj, imf_pilot_hash(raw)


def imf_pilot_parse(code, metadata, response):

    entry = metadata.get(
        "indicators",
        metadata
    ).get(code)

    imf_pilot_require(

        isinstance(entry, dict),

        f"Missing IMF indicator metadata: {code}"
    )

    source_name = entry.get("source")

    unit = entry.get("unit")

    label = entry.get("label")

    imf_pilot_require(

        isinstance(source_name, str)

        and "world economic outlook" in source_name.lower(),

        f"Unverified WEO source: {code}"
    )

    imf_pilot_require(

        isinstance(unit, str) and unit.strip(),

        f"Missing unit: {code}"
    )

    imf_pilot_require(

        isinstance(label, str) and label.strip(),

        f"Missing label: {code}"
    )

    values = response.get(
        "values", {}
    ).get(code)

    imf_pilot_require(

        isinstance(values, dict),

        f"Missing IMF values: {code}"
    )

    records = []

    missing = []

    for iso in IMF_PILOT_COUNTRIES:

        annual = values.get(iso, {})

        imf_pilot_require(

            isinstance(annual, dict),

            f"Malformed country series: {iso}"
        )

        for year in IMF_PILOT_YEARS:

            value = annual.get(str(year))

            if value is None:

                missing.append([iso, year])

                continue

            imf_pilot_require(

                isinstance(
                    value,
                    (str, int, float)
                )

                and not isinstance(value, bool),

                f"Invalid numeric type: {code} {iso} {year}"
            )

            value = float(value)

            imf_pilot_require(

                np.isfinite(value),

                f"Non-finite IMF value: {code} {iso} {year}"
            )

            records.append({

                "country_iso3": iso,

                "indicator_code": code,

                "year": year,

                "value": value,

                # No actual/forecast classification is
                # invented from the calendar year.

                "observation_status": "unclassified_weo"
            })

    imf_pilot_require(

        {
            item["country_iso3"]

            for item in records

        } == set(IMF_PILOT_COUNTRIES),

        f"One or more requested economies unavailable: {code}"
    )

    return {

        "indicator_code": code,

        "label": label,

        "unit": unit,

        "source": source_name,

        "source_url": (

            "https://www.imf.org/external/datamapper/"

            + code

            + "@WEO"
        ),

        "records": records,

        "missing": missing
    }


def imf_pilot_validate(payload):

    imf_pilot_require(

        set(payload["indicators"])

        == set(IMF_PILOT_CODES),

        "Indicator coverage mismatch"
    )

    editions = {

        item["source"]

        for item in payload["indicators"].values()
    }

    imf_pilot_require(

        len(editions) == 1,

        "Mixed WEO editions"
    )

    expected = {

        (iso, year)

        for iso in IMF_PILOT_COUNTRIES

        for year in IMF_PILOT_YEARS
    }

    total = 0

    for code, item in payload["indicators"].items():

        seen = set()

        for row in item["records"]:

            key = (
                row["country_iso3"],
                row["year"]
            )

            imf_pilot_require(

                key in expected

                and key not in seen,

                "Duplicate or unexpected observation"
            )

            imf_pilot_require(

                row["indicator_code"] == code,

                "Indicator mismatch"
            )

            imf_pilot_require(

                row["observation_status"]
                == "unclassified_weo",

                "Unsafe actual/forecast label"
            )

            imf_pilot_require(

                np.isfinite(row["value"]),

                "Non-finite observation"
            )

            seen.add(key)

        absent = {

            tuple(pair)

            for pair in item["missing"]
        }

        imf_pilot_require(

            len(absent) == len(item["missing"])

            and not (seen & absent)

            and seen | absent == expected,

            "Missingness accounting mismatch"
        )

        imf_pilot_require(

            {iso for iso, year in seen}

            == set(IMF_PILOT_COUNTRIES),

            "Country coverage mismatch"
        )

        total += len(seen)

    return total


def imf_pilot_self_test():

    import copy

    metadata = {

        "indicators": {

            code: {

                "source": "World Economic Outlook (test fixture)",

                "unit": "test unit",

                "label": label
            }

            for code, label in IMF_PILOT_CODES.items()
        }
    }

    payload = {"indicators": {}}

    for code in IMF_PILOT_CODES:

        response = {

            "values": {

                code: {

                    iso: {

                        "2025": 1.5,

                        "2026": None,

                        "2027": 0
                    }

                    for iso in IMF_PILOT_COUNTRIES
                }
            }
        }

        payload["indicators"][code] = imf_pilot_parse(

            code,

            metadata,

            response
        )

    imf_pilot_require(

        imf_pilot_validate(payload) == 18,

        "Fixture count mismatch"
    )

    for name in (

        "duplicate",

        "forecast mislabel",

        "mixed edition",

        "nonfinite",

        "missingness"
    ):

        bad = copy.deepcopy(payload)

        item = bad["indicators"]["NGDP_RPCH"]

        if name == "duplicate":

            item["records"].append(
                item["records"][0]
            )

        elif name == "forecast mislabel":

            item["records"][0][
                "observation_status"
            ] = "actual"

        elif name == "mixed edition":

            item["source"] = (
                "World Economic Outlook (other)"
            )

        elif name == "nonfinite":

            item["records"][0][
                "value"
            ] = float("inf")

        else:

            item["missing"].pop()

        try:

            imf_pilot_validate(bad)

        except ValueError as exc:

            print(f"PASS: {name} rejected: {exc}")

        else:

            raise RuntimeError(
                f"Invalid fixture accepted: {name}"
            )

    print(
        "PASS: IMF pilot fixture preserved "
        "zeros and missing observations"
    )

    print("PASS: No network requests or files modified")


def imf_pilot_run(save=False):

    # Four bounded logical API requests:
    # one metadata request and three indicator requests.

    metadata, metadata_hash = imf_pilot_get(
        "indicators"
    )

    payload = {

        "schema_version": "1.0",

        "provider": "International Monetary Fund",

        "dataset": "World Economic Outlook",

        "dataset_url": (
            "https://data.imf.org/datasets/WEO"
        ),

        "terms_url": (
            "https://www.imf.org/en/About/"
            "copyright-and-terms"
        ),

        "api_version": "v2",

        "retrieved_utc": datetime.now(
            timezone.utc
        ).isoformat(),

        "status_note": (

            "WEO values may be actuals, estimates "
            "or projections. Per-series latest actual "
            "year not confirmed; do not label as actual "
            "or blend into WDI."
        ),

        "publication_status": "local_pilot_only",

        "metadata_response_sha256": metadata_hash,

        "indicators": {},

        "paid_api_calls": 0
    }

    for code in IMF_PILOT_CODES:

        endpoint = "/".join(
            (code, *IMF_PILOT_COUNTRIES)
        )

        response, response_hash = imf_pilot_get(

            endpoint,

            {
                "periods": ",".join(
                    map(str, IMF_PILOT_YEARS)
                )
            }
        )

        item = imf_pilot_parse(

            code,

            metadata,

            response
        )

        item["response_sha256"] = response_hash

        payload["indicators"][code] = item

    total = imf_pilot_validate(payload)

    payload["total_observations"] = total

    payload["payload_sha256"] = imf_pilot_hash(
        imf_pilot_json(payload)
    )

    print("\nIMF WEO DATA VALIDATION")

    print(

        "WEO edition:",

        next(
            iter(payload["indicators"].values())
        )["source"]
    )

    for code, item in payload["indicators"].items():

        print(

            code,

            "|", item["unit"],

            "| Observations:", len(item["records"]),

            "| Missing:", len(item["missing"])
        )

    print("Total observations:", total)

    print("Economies:", ", ".join(IMF_PILOT_COUNTRIES))

    print("Classification: unclassified WEO values")

    print("Paid API calls: 0")

    if not save:

        print("PREVIEW PASSED. No files written.")

        return

    if IMF_PILOT_PATH.exists():

        print(
            "STOP: Pilot snapshot already exists; "
            "not overwritten."
        )

        return

    temporary = None

    try:

        with tempfile.NamedTemporaryFile(

            dir=IMF_PILOT_PATH.parent,

            delete=False

        ) as handle:

            temporary = Path(handle.name)

            handle.write(
                imf_pilot_json(payload)
            )

        os.replace(

            temporary,

            IMF_PILOT_PATH
        )

    finally:

        if temporary is not None:

            temporary.unlink(missing_ok=True)

    print("SUCCESS:", IMF_PILOT_PATH)

    print(
        "Local pilot only. "
        "Do not commit or push this dataset yet."
    )


def imf_pilot_verify():

    payload = json.loads(
        IMF_PILOT_PATH.read_bytes()
    )

    expected_hash = payload.pop(
        "payload_sha256"
    )

    imf_pilot_require(

        imf_pilot_hash(
            imf_pilot_json(payload)
        ) == expected_hash,

        "Pilot fingerprint mismatch"
    )

    count = imf_pilot_validate(payload)

    imf_pilot_require(

        count == payload["total_observations"],

        "Pilot count mismatch"
    )

    print(
        "PASS: Local pilot integrity and structure;",
        count,
        "observations"
    )



# ==== GEI IMF SDMX AUTO V1 ====

IMF_SDMX_URL = (
    "https://api.imf.org/external/sdmx/3.0/data/"
    "dataflow/IMF.RES/WEO/~/"
    "NPL+IND+USA.NGDP_RPCH+PCPIPCH+GGXWDG_NGDP.A"
)

IMF_SDMX_DATA = Path(
    "data/imf_weo_sdmx.json"
)

IMF_SDMX_STATUS = Path(
    "data/imf_weo_sdmx_status.json"
)

IMF_SDMX_UNITS = {

    "NGDP_RPCH": "Annual percent change",

    "PCPIPCH": "Annual percent change",

    "GGXWDG_NGDP": "Percent of GDP"
}

IMF_SDMX_YEARS = range(
    2023,
    2032
)


def imf_sdmx_assert(condition, message):

    if not condition:

        raise ValueError(message)


def imf_sdmx_parse(raw):

    import io
    import re

    frame = pd.read_csv(

        io.BytesIO(raw),

        dtype=str,

        keep_default_na=False
    )

    frame.columns = [

        str(c).strip().upper().split(":")[0]

        for c in frame.columns
    ]

    required = {

        "COUNTRY",

        "INDICATOR",

        "FREQUENCY",

        "TIME_PERIOD",

        "OBS_VALUE"
    }

    imf_sdmx_assert(

        required.issubset(frame.columns)

        and not frame.columns.duplicated().any(),

        f"Unexpected SDMX CSV headers: {list(frame.columns)}"
    )

    seen = set()

    cutoffs = {}

    records = []

    for row in frame.to_dict("records"):

        iso, code, frequency = (

            row[key].split(":")[0].strip()

            for key in (

                "COUNTRY",

                "INDICATOR",

                "FREQUENCY"
            )
        )

        imf_sdmx_assert(

            iso in IMF_PILOT_COUNTRIES

            and code in IMF_PILOT_CODES

            and frequency == "A",

            f"Unexpected country, indicator or frequency: "
            f"{iso} {code} {frequency}"
        )

        match = re.fullmatch(

            r"(\d{4})(?:-01(?:-01)?)?",

            row["TIME_PERIOD"].strip()
        )

        imf_sdmx_assert(

            match is not None,

            "Unrecognized annual time period"
        )

        year = int(match.group(1))

        if year not in IMF_SDMX_YEARS:

            continue

        key = (iso, code, year)

        imf_sdmx_assert(

            key not in seen,

            f"Duplicate SDMX observation: {key}"
        )

        seen.add(key)

        cutoff_raw = row.get(

            "LATEST_ACTUAL_ANNUAL_DATA",

            ""

        ).strip()

        cutoff = None

        if re.fullmatch(

            r"\d{4}|0",

            cutoff_raw
        ):

            candidate = int(cutoff_raw)

            if (

                candidate == 0

                or 1980 <= candidate

                <= datetime.now(timezone.utc).year
            ):

                cutoff = candidate

        if cutoff_raw:

            imf_sdmx_assert(

                (iso, code) not in cutoffs

                or cutoffs[(iso, code)] == cutoff_raw,

                f"Conflicting actual-year metadata: {iso} {code}"
            )

            cutoffs[(iso, code)] = cutoff_raw

        value_raw = row["OBS_VALUE"].strip()

        if value_raw.lower() in {

            "",

            "..",

            "...",

            "na",

            "n/a"
        }:

            continue

        value = float(value_raw)

        imf_sdmx_assert(

            np.isfinite(value),

            f"Non-finite observation: {key}"
        )

        records.append({

            "country_iso3": iso,

            "indicator_code": code,

            "year": year,

            "value": value,

            "unit": IMF_SDMX_UNITS[code],

            "latest_actual_annual_data": cutoff,

            "latest_actual_raw": cutoff_raw or None,

            "observation_status": (

                "unclassified_weo"

                if cutoff is None

                else "historical_at_or_before_actual_cutoff"

                if cutoff > 0 and year <= cutoff

                else "estimate_or_projection"
            )
        })

    imf_sdmx_validate(records)

    return sorted(

        records,

        key=lambda r: (

            r["country_iso3"],

            r["indicator_code"],

            r["year"]
        )
    )


def imf_sdmx_validate(records):

    expected = {

        (iso, code)

        for iso in IMF_PILOT_COUNTRIES

        for code in IMF_PILOT_CODES
    }

    actual = set()

    seen = set()

    for record in records:

        pair = (

            record["country_iso3"],

            record["indicator_code"]
        )

        key = (*pair, record["year"])

        imf_sdmx_assert(

            pair in expected

            and key not in seen

            and record["year"] in IMF_SDMX_YEARS,

            "Invalid or duplicate key"
        )

        imf_sdmx_assert(

            isinstance(record["value"], (int, float))

            and not isinstance(record["value"], bool)

            and np.isfinite(record["value"]),

            "Invalid numeric value"
        )

        imf_sdmx_assert(

            record["unit"] == IMF_SDMX_UNITS[pair[1]],

            "Unit mismatch"
        )

        cutoff = record["latest_actual_annual_data"]

        imf_sdmx_assert(

            cutoff is None

            or (

                type(cutoff) is int

                and (

                    cutoff == 0

                    or 1980 <= cutoff

                    <= datetime.now(timezone.utc).year
                )
            ),

            "Invalid latest actual year"
        )

        status = (

            "unclassified_weo"

            if cutoff is None

            else "historical_at_or_before_actual_cutoff"

            if cutoff > 0 and record["year"] <= cutoff

            else "estimate_or_projection"
        )

        imf_sdmx_assert(

            record["observation_status"] == status,

            "Classification mismatch"
        )

        seen.add(key)

        actual.add(pair)

    imf_sdmx_assert(

        actual == expected,

        f"Missing country-indicator pairs: "
        f"{sorted(expected - actual)}"
    )

    return len(seen)


def imf_sdmx_write(path, payload):

    raw = imf_pilot_json(payload)

    temporary = None

    try:

        with tempfile.NamedTemporaryFile(

            dir=path.parent,

            delete=False

        ) as handle:

            temporary = Path(handle.name)

            handle.write(raw)

        os.replace(

            temporary,

            path
        )

    finally:

        if temporary is not None:

            temporary.unlink(missing_ok=True)


def imf_sdmx_read():

    result = json.loads(
        IMF_SDMX_DATA.read_bytes()
    )

    saved = result.pop("payload_sha256")

    imf_sdmx_assert(

        imf_pilot_hash(imf_pilot_json(result)) == saved,

        "Existing IMF snapshot fingerprint mismatch"
    )

    imf_sdmx_assert(

        imf_sdmx_validate(result["records"])

        == result["total_observations"],

        "Count mismatch"
    )

    return result


def imf_sdmx_refresh(preview=False, scheduled=False):

    now = datetime.now(timezone.utc)

    # Enforce cache and access-denial safeguards for
    # unattended scheduled runs.

    if scheduled and IMF_SDMX_STATUS.exists():

        previous = json.loads(
            IMF_SDMX_STATUS.read_text()
        )

        if previous.get("status") in {

            "access_denied",

            "authorization_required"
        }:

            print(

                "IMF refresh suspended following "
                "access denial. Cached data retained."
            )

            return

        last = datetime.fromisoformat(
            previous["attempted_utc"]
        )

        if (now - last).total_seconds() < 7 * 86400:

            print(
                "IMF cache/cooldown active. No network request."
            )

            return

    status = {

        "attempted_utc": now.isoformat(),

        "provider": "IMF WEO",

        "endpoint": IMF_SDMX_URL
    }

    old = None

    if IMF_SDMX_DATA.exists():

        old = imf_sdmx_read()

    try:

        # One targeted request. No unrestricted bulk query
        # and no repeated requests on access denial.

        with requests.get(

            IMF_SDMX_URL,

            params={
                "c[TIME_PERIOD]": "ge:2023"
            },

            headers={

                "Accept": "text/csv",

                "User-Agent": "GlobalEconomicIntelligence/1.0"
            },

            timeout=(10, 40),

            stream=True,

            allow_redirects=False

        ) as response:

            status["http_status"] = response.status_code

            print(
                "IMF SDMX HTTP:",
                response.status_code
            )

            if response.status_code in (401, 403):

                status["status"] = (

                    "authorization_required"

                    if response.status_code == 401

                    else "access_denied"
                )

                raise RuntimeError(

                    "IMF access refused; no retry or "
                    "alternate host attempted"
                )

            imf_sdmx_assert(

                response.status_code == 200,

                f"IMF response HTTP {response.status_code}"
            )

            body = bytearray()

            for chunk in response.iter_content(16384):

                body.extend(chunk)

                imf_sdmx_assert(

                    len(body) <= 1_000_000,

                    "Response exceeded targeted query size limit"
                )

            raw = bytes(body)

            actual_url = response.url

        records = imf_sdmx_parse(raw)

        if old:

            previous_keys = {

                (
                    observation["country_iso3"],

                    observation["indicator_code"],

                    observation["year"]
                )

                for observation in old["records"]
            }

            current_keys = {

                (
                    observation["country_iso3"],

                    observation["indicator_code"],

                    observation["year"]
                )

                for observation in records
            }

            imf_sdmx_assert(

                len(previous_keys & current_keys)

                == len(previous_keys),

                "Previously available observations disappeared"
            )

        payload = {

            "provider": "International Monetary Fund",

            "dataset": "World Economic Outlook",

            "dataset_url": (
                "https://data.imf.org/Datasets/WEO"
            ),

            "terms_url": (
                "https://www.imf.org/en/About/copyright-and-terms"
            ),

            "query_url": actual_url,

            "retrieved_utc": now.isoformat(),

            "source_sha256": imf_pilot_hash(raw),

            "release_vintage": "not independently established",

            "publication_status": "local_only_pending_review",

            "classification_note": (

                "Only numeric provider cutoffs are classified. "
                "Missing or fiscal-text cutoffs remain "
                "unclassified. Post-cutoff values are estimates "
                "or projections."
            ),

            "total_observations": len(records),

            "paid_api_calls": 0,

            "records": records
        }

        payload["payload_sha256"] = imf_pilot_hash(

            imf_pilot_json(payload)
        )

        if not preview:

            imf_sdmx_write(

                IMF_SDMX_DATA,

                payload
            )

        status["status"] = "success"

        print(

            "Validated observations:",

            len(records),

            "of at most 81"
        )

        print(

            "Observation classes:",

            pd.Series([

                record["observation_status"]

                for record in records

            ]).value_counts().to_dict()
        )

        print(

            "PREVIEW: no files written"

            if preview

            else f"SUCCESS: {IMF_SDMX_DATA} (local only)"
        )

    except Exception as exc:

        status.setdefault(

            "status",

            "refresh_failed"
        )

        status["error"] = str(exc)

        print("IMF unavailable:", exc)

        print(

            "No change to last-known-good IMF data "

            "or WDI data."
        )

        if not scheduled:

            raise

    finally:

        if not preview:

            imf_sdmx_write(

                IMF_SDMX_STATUS,

                status
            )


def imf_sdmx_self_test():

    import copy

    rows = [

        "COUNTRY,INDICATOR,FREQUENCY,TIME_PERIOD,"
        "OBS_VALUE,LATEST_ACTUAL_ANNUAL_DATA"
    ]

    for iso in IMF_PILOT_COUNTRIES:

        for code in IMF_PILOT_CODES:

            rows.extend([

                f"{iso},{code},A,2024,0,2024",

                f"{iso},{code},A,2025,2,2024"
            ])

    fixture = (

        "\n".join(rows) + "\n"

    ).encode()

    result = imf_sdmx_parse(fixture)

    imf_sdmx_assert(

        len(result) == 18

        and sum(r["value"] == 0 for r in result) == 9,

        "Fixture mismatch"
    )

    imf_sdmx_assert(

        sum(

            r["observation_status"]
            == "estimate_or_projection"

            for r in result

        ) == 9,

        "Cutoff classification mismatch"
    )

    unknown = imf_sdmx_parse(

        fixture.replace(

            b",2024\n",

            b",FY2024/25\n"
        )
    )

    imf_sdmx_assert(

        all(

            r["observation_status"] == "unclassified_weo"

            for r in unknown
        ),

        "Unknown cutoff guessed"
    )

    for label in (

        "duplicate",

        "missing pair",

        "forecast mislabel"
    ):

        bad = copy.deepcopy(result)

        if label == "duplicate":

            bad.append(bad[0])

        elif label == "missing pair":

            bad = bad[2:]

        else:

            bad[1]["observation_status"] = (
                "historical_at_or_before_actual_cutoff"
            )

        try:

            imf_sdmx_validate(bad)

        except ValueError as exc:

            print(f"PASS: {label} rejected: {exc}")

        else:

            raise RuntimeError(

                f"Invalid test accepted: {label}"
            )

    print(

        "PASS: Zero preservation, cutoff classification, "
        "unknown fiscal cutoff"
    )

    print("PASS: Offline test; no network or file changes")


if __name__ == "__main__":

    import sys

    if sys.argv[1:] == ["--imf-sdmx-self-test"]:

        imf_sdmx_self_test()

    elif sys.argv[1:] == ["--imf-sdmx-preview"]:

        imf_sdmx_refresh(preview=True)

    elif sys.argv[1:] == ["--imf-sdmx-refresh"]:

        imf_sdmx_refresh()

    elif sys.argv[1:] == ["--imf-sdmx-auto"]:

        imf_sdmx_refresh(scheduled=True)

    elif sys.argv[1:] == ["--imf-sdmx-verify"]:

        result = imf_sdmx_read()

        print(

            "PASS: IMF snapshot integrity;",

            result["total_observations"],

            "observations"
        )

    elif sys.argv[1:] in (

        ["--imf-preview"],

        ["--imf-pilot"]
    ):

        raise SystemExit(

            "Old DataMapper API mode suspended. "
            "Use the official SDMX integration."
        )

    else:
        import sys

        if sys.argv[1:] == ["--imf-self-test"]:

            imf_pilot_self_test()

        elif sys.argv[1:] == ["--imf-preview"]:

            imf_pilot_run(save=False)

        elif sys.argv[1:] == ["--imf-pilot"]:

            imf_pilot_run(save=True)

        elif sys.argv[1:] == ["--imf-verify"]:

            imf_pilot_verify()

        else:

            # Original World Bank ingestion and tests.

            main()
