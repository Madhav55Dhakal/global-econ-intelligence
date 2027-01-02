import json
import os
from datetime import datetime, timezone
import pandas as pd
import requests

WB_BASE = "https://api.worldbank.org/v2"
IMF_BASE = "https://www.imf.org/external/datamapper/api/v1"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}
CONFIG_PATH = "config/indicators.json"
OUTPUT_PARQUET = "data/clean_indicators.parquet"
AUDIT_LOG_PATH = "data/audit_log.json"

def fetch_country_metadata():
    url = f"{WB_BASE}/country"
    params = {"format": "json", "per_page": 400}
    r = requests.get(url, params=params, headers=HEADERS, timeout=60)
    r.raise_for_status()
    data = r.json()[1]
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
        params = {"format": "json", "date": f"2015:{datetime.now(timezone.utc).year}", "per_page": 5000, "page": page}
        r = requests.get(url, params=params, headers=HEADERS, timeout=120)
        r.raise_for_status()
        payload = r.json()
        if not isinstance(payload, list) or len(payload) < 2 or not payload[1]:
            break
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
    r = requests.get(url, headers=HEADERS, timeout=120)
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

def main():
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    print("1. Fetching official sovereign country metadata...")
    valid_countries = fetch_country_metadata()
    print(f"   Found {len(valid_countries)} sovereign economies.")

    with open(CONFIG_PATH, "r") as f:
        catalog = json.load(f)

    all_rows = []
    audit = {"run_utc": now_utc, "indicators_processed": 0, "errors": []}

    for cfg in catalog.get("world_bank", []):
        print(f"2. [WB] {cfg['domain']} -> {cfg['name']}...")
        try:
            ind_rows = fetch_wb_indicator(cfg, valid_countries, now_utc)
            all_rows.extend(ind_rows)
            audit["indicators_processed"] += 1
            print(f"   -> {len(ind_rows):,} rows")
        except Exception as e:
            print(f"   !! Error: {e}")
            audit["errors"].append({"source": "WB", "code": cfg["code"], "error": str(e)})

    for cfg in catalog.get("imf_weo", []):
        print(f"3. [IMF] {cfg['domain']} -> {cfg['name']}...")
        try:
            ind_rows = fetch_imf_indicator(cfg, valid_countries, now_utc)
            all_rows.extend(ind_rows)
            audit["indicators_processed"] += 1
            print(f"   -> {len(ind_rows):,} rows")
        except Exception as e:
            print(f"   !! Error: {e}")
            audit["errors"].append({"source": "IMF", "code": cfg["code"], "error": str(e)})

    df = pd.DataFrame(all_rows)
    if df.empty:
        raise RuntimeError("No data fetched. Aborting overwrite.")

    df = df.drop_duplicates(subset=["country_iso3", "indicator_code", "year"])
    df = df.sort_values(by=["country_iso3", "indicator_code", "year"]).reset_index(drop=True)

    if os.path.exists(OUTPUT_PARQUET):
        old_df = pd.read_parquet(OUTPUT_PARQUET)
        if len(df) < len(old_df) * 0.5:
            raise RuntimeError(f"Row count dropped sharply ({len(old_df)} -> {len(df)}). Quarantining.")

    df.to_parquet(OUTPUT_PARQUET, index=False)
    audit["total_verified_rows"] = len(df)
    audit["total_countries"] = int(df["country_iso3"].nunique())
    audit["total_indicators"] = int(df["indicator_code"].nunique())
    audit["sources"] = sorted(df["source_org"].unique().tolist())

    with open(AUDIT_LOG_PATH, "w") as f:
        json.dump(audit, f, indent=2)

    print(f"\nSUCCESS: Saved {len(df):,} verified records across {audit['total_countries']} countries and {audit['total_indicators']} indicators.")

if __name__ == "__main__":
    main()
