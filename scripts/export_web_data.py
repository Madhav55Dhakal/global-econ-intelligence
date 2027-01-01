import json
import os
import pandas as pd

DATA_PATH = "data/clean_indicators.parquet"
BRIEFING_PATH = "data/daily_briefing.json"
AUDIT_PATH = "data/audit_log.json"
OUT_PATH = "docs/data/portal_data.json"

def main():
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    df = pd.read_parquet(DATA_PATH)
    df = df.sort_values(["indicator_code", "country_iso3", "year"])

    briefing = {}
    if os.path.exists(BRIEFING_PATH):
        with open(BRIEFING_PATH, "r") as f:
            briefing = json.load(f)

    audit = {}
    if os.path.exists(AUDIT_PATH):
        with open(AUDIT_PATH, "r") as f:
            audit = json.load(f)

    countries = {}
    for iso3, grp in df.groupby("country_iso3"):
        row = grp.iloc[-1]
        countries[iso3] = {
            "name": row["country_name"],
            "region": row["region"],
            "income": row["income_level"]
        }

    indicators = []
    series = {}
    for code, grp in df.groupby("indicator_code"):
        first = grp.iloc[0]
        indicators.append({
            "code": code,
            "name": first["indicator_name"],
            "domain": first["domain"],
            "unit": first["unit"],
            "source": first["source_org"]
        })
        ind_map = {}
        for iso3, cgrp in grp.groupby("country_iso3"):
            hist = [[int(y), round(float(v), 3)] for y, v in zip(cgrp["year"], cgrp["value"])]
            latest_yr, latest_val = hist[-1]
            prev_val = hist[-2][1] if len(hist) >= 2 else None
            ind_map[iso3] = {
                "ly": latest_yr,
                "lv": latest_val,
                "pv": prev_val,
                "hist": hist
            }
        series[code] = ind_map

    indicators.sort(key=lambda x: (x["domain"], x["name"]))

    payload = {
        "meta": {
            "total_records": int(len(df)),
            "total_countries": int(len(countries)),
            "total_indicators": int(len(indicators)),
            "last_updated_utc": audit.get("run_utc", briefing.get("generated_utc", "Automated Daily Sync"))
        },
        "briefing": briefing,
        "countries": countries,
        "indicators": indicators,
        "series": series
    }

    with open(OUT_PATH, "w") as f:
        json.dump(payload, f, separators=(",", ":"))

    size_mb = os.path.getsize(OUT_PATH) / (1024 * 1024)
    print(f"SUCCESS: Exported {OUT_PATH} ({size_mb:.2f} MB)")

if __name__ == "__main__":
    main()
