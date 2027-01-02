"""Fetch 15 official high-frequency macroeconomic indicators from FRED (no API key required)."""
import csv
import io
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
import requests

OUT_PATH = Path("docs/data/highfreq_macro.json")
NPT = timezone(timedelta(hours=5, minutes=45))

SERIES = [
    {"id": "CPIAUCSL", "name": "Consumer Price Index (Headline CPI)", "cat": "Inflation & Prices", "timing": "Lagging", "unit": "Index (1982-84=100)"},
    {"id": "CPILFESL", "name": "Core CPI (Excl. Food & Energy)", "cat": "Inflation & Prices", "timing": "Lagging", "unit": "Index (1982-84=100)"},
    {"id": "PCEPI", "name": "PCE Price Index (Fed Preferred Gauge)", "cat": "Inflation & Prices", "timing": "Lagging", "unit": "Index (2017=100)"},
    {"id": "PPIACO", "name": "Producer Price Index (PPI All Commodities)", "cat": "Inflation & Prices", "timing": "Leading", "unit": "Index (1982=100)"},
    {"id": "UNRATE", "name": "Unemployment Rate (U-3)", "cat": "Labor & Employment", "timing": "Lagging", "unit": "%"},
    {"id": "U6RATE", "name": "Underemployment Rate (U-6)", "cat": "Labor & Employment", "timing": "Lagging", "unit": "%"},
    {"id": "PAYEMS", "name": "Total Non-Farm Payrolls (NFP)", "cat": "Labor & Employment", "timing": "Coincident", "unit": "Thousands of Persons"},
    {"id": "ICSA", "name": "Initial Jobless Claims (Weekly)", "cat": "Labor & Employment", "timing": "Leading", "unit": "Persons"},
    {"id": "INDPRO", "name": "Industrial Production Index (IPI)", "cat": "Output & Growth", "timing": "Coincident", "unit": "Index (2017=100)"},
    {"id": "RSAFS", "name": "Advance Retail Sales", "cat": "Output & Growth", "timing": "Coincident", "unit": "Millions of USD"},
    {"id": "FEDFUNDS", "name": "Federal Funds Effective Policy Rate", "cat": "Monetary & Financial", "timing": "Lagging", "unit": "%"},
    {"id": "M2SL", "name": "M2 Money Supply", "cat": "Monetary & Financial", "timing": "Leading", "unit": "Billions of USD"},
    {"id": "T10Y2Y", "name": "10-Year Minus 2-Year Treasury Yield Spread", "cat": "Leading & Sentiment", "timing": "Leading", "unit": "% Points"},
    {"id": "HOUST", "name": "Housing Starts (New Private Units)", "cat": "Leading & Sentiment", "timing": "Leading", "unit": "Thousands (SAAR)"},
    {"id": "UMCSENT", "name": "Consumer Sentiment Index (U. of Michigan)", "cat": "Leading & Sentiment", "timing": "Leading", "unit": "Index (1966=100)"}
]

def fetch_series(item):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={item['id']}"
    r = requests.get(url, timeout=20, headers={"User-Agent": "GlobalEconomicIntelligence/1.0"})
    r.raise_for_status()
    rows = []
    reader = csv.reader(io.StringIO(r.text))
    next(reader, None)
    for dt, val in reader:
        if not val or val == ".":
            continue
        try:
            v = float(val)
            if math.isfinite(v) and dt >= "2020-01-01":
                rows.append([dt, v])
        except ValueError:
            continue
    if len(rows) < 2:
        return None
    latest_dt, latest_v = rows[-1]
    prev_dt, prev_v = rows[-2]
    chg = latest_v - prev_v
    return dict(item, latest_date=latest_dt, latest_val=latest_v, prev_date=prev_dt, prev_val=prev_v,
                change=round(chg, 4), hist=rows[-60:], source=f"https://fred.stlouisfed.org/series/{item['id']}")

def main():
    prev = json.loads(OUT_PATH.read_text(encoding="utf-8")) if OUT_PATH.exists() else {}
    old_map = {x["id"]: x for x in prev.get("indicators", [])}
    out = []
    consecutive_timeouts = 0
    for item in SERIES:
        if consecutive_timeouts >= 2:
            if item['id'] in old_map: out.append(dict(old_map[item['id']], stale=True))
            continue
        try:
            rec = fetch_series(item)
            if rec:
                out.append(rec)
                consecutive_timeouts = 0
            elif item["id"] in old_map:
                out.append(dict(old_map[item["id"]], stale=True))
        except Exception as e:
            print(item["id"], type(e).__name__)
            consecutive_timeouts += 1
            if item["id"] in old_map:
                out.append(dict(old_map[item["id"]], stale=True))
    payload = {
        "updated_npt": datetime.now(NPT).strftime("%Y-%m-%d %H:%M NPT"),
        "count": len(out),
        "indicators": out
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, allow_nan=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(OUT_PATH)
    print(f"SUCCESS: Saved {len(out)} live high-frequency FRED indicators (latest dates through late 2026) to {OUT_PATH}.")

if __name__ == "__main__":
    main()
