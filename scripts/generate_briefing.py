import json
import os
from datetime import datetime, timezone
import pandas as pd
from dotenv import load_dotenv
from google import genai

load_dotenv()

PARQUET_PATH = "data/clean_indicators.parquet"
OUTPUT_BRIEFING = "data/daily_briefing.json"

def build_verified_snapshot(df):
    """Summarize the latest verified year per indicator across all countries."""
    latest_idx = df.groupby(["country_iso3", "indicator_code"])["year"].idxmax()
    latest = df.loc[latest_idx]

    summary_lines = []
    for (domain, ind_name, unit), grp in latest.groupby(["domain", "indicator_name", "unit"]):
        median_val = grp["value"].median()
        top3 = grp.nlargest(3, "value")[["country_name", "year", "value"]].to_dict("records")
        bot3 = grp.nsmallest(3, "value")[["country_name", "year", "value"]].to_dict("records")
        top_str = ", ".join(f"{r['country_name']} ({r['value']:.2f} {unit}, {r['year']})" for r in top3)
        bot_str = ", ".join(f"{r['country_name']} ({r['value']:.2f} {unit}, {r['year']})" for r in bot3)
        summary_lines.append(
            f"- [{domain}] {ind_name}: Global Median = {median_val:.2f} {unit} | "
            f"Highest: {top_str} | Lowest: {bot_str}"
        )
    return "\n".join(summary_lines)

def main():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not found. Check your .env file or GitHub Secrets.")

    df = pd.read_parquet(PARQUET_PATH)
    snapshot = build_verified_snapshot(df)
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    prompt = f"""
You are the Chief Economist for a global economic intelligence platform.
Today's date: {today_str}.
Using ONLY the verified World Bank (WDI) data snapshot below, write a concise, executive-grade Global Economic Briefing.

STRICT RULES:
1. Do NOT invent any statistics outside the snapshot below.
2. Cite the exact country, value, unit, and year from the snapshot.
3. Return ONLY valid JSON with these exact keys:
   - "date": "{today_str}"
   - "executive_pulse": list of 3 short bullet strings summarizing the biggest global structural takeaways.
   - "domains": object with keys "Macroeconomics", "Microeconomics & Labor", "International Trade", "Development & Value Creation", "Agriculture", "Digital Economy" (each value is a 2-3 sentence analytical brief citing the verified numbers).

VERIFIED DATA SNAPSHOT:
{snapshot}
"""

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config={"response_mime_type": "application/json"}
    )

    briefing_data = json.loads(response.text)
    briefing_data["generated_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    briefing_data["source"] = "World Bank (WDI) — Verified Automated Pipeline"

    with open(OUTPUT_BRIEFING, "w") as f:
        json.dump(briefing_data, f, indent=2)

    print(f"SUCCESS: Generated daily briefing at {OUTPUT_BRIEFING}")

if __name__ == "__main__":
    main()
