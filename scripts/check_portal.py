"""Validate published JSON snapshots and non-negotiable UI/security requirements."""
import json
import math
from pathlib import Path

base = Path("docs/data")
data = json.loads((base / "portal_data.json").read_text())
meta = data["meta"]
rows = 0
assert set(data["series"]) == {x["code"] for x in data["indicators"]}
for code, series in data["series"].items():
    assert series and set(series).issubset(data["countries"])
    for iso, rec in series.items():
        hist = rec["hist"]
        years = [y for y, v in hist]
        assert years == sorted(set(years)) and all(math.isfinite(v) for y, v in hist)
        assert hist[-1] == [rec["ly"], rec["lv"]]
        rows += len(hist)
assert (rows, len(data["countries"]), len(data["series"])) == (meta["total_records"], meta["total_countries"], meta["total_indicators"])

for name in ("world", "markets_news", "knowledge_atlas", "provider_register", "economics_dictionary"):
    assert json.loads((base / f"{name}.json").read_text()), f"{name}.json empty"

html = Path("docs/index.html").read_text()
assert "streamlit.app" not in html, "External Streamlit redirect must not exist"
assert "v3.5" not in html and "v4.0" not in html, "Public version numbers must not exist"
assert "Madhav Dhakal" in html, "Creator attribution missing"
assert "Content-Security-Policy" in html, "CSP missing"
print(f"ALL CHECKS PASSED: {rows:,} records, {len(data['countries'])} economies, {len(data['series'])} indicators.")
