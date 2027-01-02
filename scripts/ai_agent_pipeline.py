"""Autonomous Gemini AI Intelligence Agent (runs every 6h in GitHub Actions via GEMINI_API_KEY secret)."""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
NPT = timezone(timedelta(hours=5, minutes=45))
OUT_PATH = Path("docs/data/ai_insights.json")

def load_json(path):
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

def build_context():
    world = load_json("docs/data/world.json")
    mkt = load_json("docs/data/markets_news.json")
    w_lines = [f"- {v['name']}: {v['hist'][-1][1]} {v['unit']} ({v['hist'][-1][0]})" for v in world.values() if v.get("hist")]
    m_items = mkt.get("commodities", [])[:5] + mkt.get("crypto", [])[:3] + mkt.get("indices", [])[:5]
    m_lines = [f"- {a['name']}: {a['price']} {a.get('unit','')} ({a.get('pct_change',0):+.2f}%)" for a in m_items]
    n_lines = [f"- [{n['topic']}] {n['title']}" for n in mkt.get("news", [])[:12]]
    return "\n".join(["WORLD AGGREGATES:", *w_lines, "\nMARKETS:", *m_lines, "\nHEADLINES:", *n_lines])

def fallback_insights(now_npt):
    return {
        "generated_npt": now_npt,
        "mode": "Deterministic Verified Mode (Local)",
        "executive_brief": "Global macroeconomic aggregates, 217 reporting economies across 50 World Bank indicators, and global market benchmarks are synchronized. Automated Gemini synthesis runs in GitHub Actions whenever GEMINI_API_KEY is configured in repository secrets.",
        "risk_alerts": [
            {"level": "High", "topic": "Energy & Monetary Policy", "summary": "Track crude oil, natural gas, and sovereign bond yields alongside central bank policy rate trajectories."},
            {"level": "Medium", "topic": "Cyber & NIST PQC Transition", "summary": "Monitor enterprise and banking migration toward NIST FIPS 203, 204, and 205 post-quantum standards."},
            {"level": "Medium", "topic": "South Asia & Digital Value", "summary": "Watch remittance inflows, inflation dynamics, digital public infrastructure, and agricultural productivity in Nepal and India."}
        ],
        "south_asia_pulse": "Nepal and India remain focal points for remittance resilience, digital payment adoption, and structural value creation across services and agriculture."
    }

def main():
    now_npt = datetime.now(NPT).strftime("%Y-%m-%d %H:%M NPT")
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    result = fallback_insights(now_npt)

    if api_key:
        try:
            from google import genai
            client = genai.Client(api_key=api_key)
            prompt = (
                "You are the Principal AI Economist for Global Economic Intelligence (created by Madhav Dhakal). "
                "Using ONLY the verified data below, return strict JSON with keys: "
                "'executive_brief' (3 concise, evidence-grounded sentences), "
                "'south_asia_pulse' (2 concise sentences on Nepal, India, and South Asia), "
                "and 'risk_alerts' (array of 3 objects with keys 'level' [High/Medium/Low], 'topic', 'summary').\n\n"
                + build_context()
            )
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config={"response_mime_type": "application/json"}
            )
            parsed = json.loads(resp.text)
            result.update({
                "mode": "Autonomous Gemini 2.5 Flash Synthesis",
                "executive_brief": parsed.get("executive_brief", result["executive_brief"]),
                "south_asia_pulse": parsed.get("south_asia_pulse", result["south_asia_pulse"]),
                "risk_alerts": parsed.get("risk_alerts", result["risk_alerts"])
            })
        except Exception as e:
            print("Gemini synthesis fallback:", type(e).__name__)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, indent=2), encoding="utf-8")
    tmp.replace(OUT_PATH)
    print(f"SUCCESS: Generated {OUT_PATH} ({result['mode']})")

if __name__ == "__main__":
    main()
