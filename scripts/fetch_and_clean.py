import json
import os
from datetime import datetime, timezone
import pandas as pd
import requests

BASE_URL = "https://api.worldbank.org/v2"
HEADERS = {"User-Agent": "GlobalEconIntelligence/1.0"}
CONFIG_PATH = "config/indicators.json"
OUTPUT_PARQUET = "data/clean_indicators.parquet"
AUDIT_LOG_PATH = "data/audit_log.json"

def fetch_country_metadata():
    """Fetch official country list to exclude regional aggregates (like 'World' or 'South Asia')."""
    url = f"{BASE_URL}/country"
    params = {"format": "json", "per_page": 400}
    r = requests.get(url, params=params, headers=HEADERS, timeout=60)
    r.raise_for_status()
    data = r.json()[1]
    valid_countries = {}
    for item in data:
        # Exclude aggregates (region id == 'NA')
        if item.get("region", {}).get("id") != "NA" and item.get("id"):
            valid_countries[item["id"]] = {
                "country_name": item["name"],
                "region": item.get("region", {}).get("value", "Unknown"),
                "income_level": item.get("incomeLevel", {}).get("value", "Unknown")
            }
    return valid_countries

def fetch_indicator(indicator_cfg, valid_countries):
    """Fetch a single indicator for all countries (2015-2026) with pagination."""
    code = indicator_cfg["code"]
    rows = []
    page = 1
    while True:
        url = f"{BASE_URL}/country/all/indicator/{code}"
        params = {"format": "json", "date": "2015:2026", "per_page": 5000, "page": page}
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
                    "domain": indicator_cfg["domain"],
                    "indicator_code": code,
                    "indicator_name": indicator_cfg["name"],
                    "year": int(rec["date"]),
                    "value": float(val),
                    "unit": indicator_cfg["unit"],
                    "source_org": "World Bank (WDI)",
                    "fetched_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
                })
        if page >= int(meta.get("pages", 1)):
            break
        page += 1
    return rows

def main():
    print("1. Fetching official country metadata...")
    valid_countries = fetch_country_metadata()
    print(f"   Found {len(valid_countries)} valid sovereign economies.")

    with open(CONFIG_PATH, "r") as f:
        indicators = json.load(f)

    all_rows = []
    audit = {
        "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "indicators_processed": 0,
        "errors": []
    }

    for cfg in indicators:
        print(f"2. Fetching [{cfg['domain']}] {cfg['name']} ({cfg['code']})...")
        try:
            ind_rows = fetch_indicator(cfg, valid_countries)
            all_rows.extend(ind_rows)
            audit["indicators_processed"] += 1
            print(f"   -> {len(ind_rows)} verified data points.")
        except Exception as e:
            print(f"   !! Error fetching {cfg['code']}: {e}")
            audit["errors"].append({"code": cfg["code"], "error": str(e)})

    df = pd.DataFrame(all_rows)
    if df.empty:
        raise RuntimeError("No data fetched. Aborting overwrite to protect existing dataset.")

    # Self-cleaning: deduplicate and sort
    df = df.drop_duplicates(subset=["country_iso3", "indicator_code", "year"])
    df = df.sort_values(by=["country_iso3", "indicator_code", "year"]).reset_index(drop=True)

    # Anomaly/outage guard: do not overwrite if row count suddenly drops >50%
    if os.path.exists(OUTPUT_PARQUET):
        old_df = pd.read_parquet(OUTPUT_PARQUET)
        if len(df) < len(old_df) * 0.5:
            raise RuntimeError(f"Row count dropped sharply ({len(old_df)} -> {len(df)}). Quarantining update.")

    df.to_parquet(OUTPUT_PARQUET, index=False)
    audit["total_verified_rows"] = len(df)
    audit["total_countries"] = int(df["country_iso3"].nunique())

    with open(AUDIT_LOG_PATH, "w") as f:
        json.dump(audit, f, indent=2)

    print(f"\nSUCCESS: Saved {len(df):,} verified records across {audit['total_countries']} countries to {OUTPUT_PARQUET}")

if __name__ == "__main__":
    main()
