"""Refresh official World Bank WLD aggregates independently of the economy matrix."""
import json
import math
from pathlib import Path
import requests

OUT = Path("docs/data/world.json")
SERIES = {
    "NY.GDP.MKTP.CD": ("World Nominal GDP", "USD"),
    "NY.GDP.MKTP.KD.ZG": ("World Real GDP Growth", "%"),
    "SP.POP.TOTL": ("World Population", "People"),
    "IT.NET.USER.ZS": ("World Internet Users", "% of population"),
    "IT.CEL.SETS.P2": ("World Mobile Subscriptions", "per 100 people"),
}

def parse(code, payload):
    meta, records = payload
    history = {}
    for r in records:
        if r["indicator"]["id"] != code or r["countryiso3code"] != "WLD":
            raise ValueError("Unexpected series")
        value = r["value"]
        if value is not None and math.isfinite(value):
            history[int(r["date"])] = value
    if not history:
        raise ValueError("Missing series")
    name, unit = SERIES[code]
    return dict(name=name, unit=unit, hist=sorted(history.items()), edition=meta["lastupdated"])

def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    for code in SERIES:
        try:
            url = f"https://api.worldbank.org/v2/country/WLD/indicator/{code}?format=json&per_page=25"
            resp = requests.get(url, timeout=30)
            resp.raise_for_status()
            row = parse(code, resp.json())
            if code in data and row["hist"][-1][0] < data[code]["hist"][-1][0]:
                raise ValueError("Older release")
            data[code] = row
        except Exception as error:
            print(code, type(error).__name__, error)
            if code in data:
                data[code]["stale"] = True
    if data:
        tmp = OUT.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, allow_nan=False))
        tmp.replace(OUT)
        print(f"SUCCESS: Saved {len(data)} official World Bank WLD aggregates to {OUT}.")

if __name__ == "__main__":
    main()
