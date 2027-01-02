"""Generate machine-readable /llms.txt and /api/state.json endpoints for AI agents."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

NPT = timezone(timedelta(hours=5, minutes=45))
BASE = Path("docs/data")

def load(name):
    p = BASE / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

def main():
    portal = load("portal_data")
    world = load("world")
    mkt = load("markets_news")
    ai = load("ai_insights")
    now_npt = datetime.now(NPT).strftime("%Y-%m-%d %H:%M NPT")

    # 1. Build /api/state.json
    state = {
        "platform": "Global Economic Intelligence",
        "creator": "Madhav Dhakal",
        "url": "https://madhav55dhakal.github.io/global-econ-intelligence/",
        "schema_version": "1.0",
        "updated_npt": now_npt,
        "meta": portal.get("meta", {}),
        "world_aggregates": {k: {"name": v["name"], "latest": v["hist"][-1], "unit": v["unit"]} for k, v in world.items() if v.get("hist")},
        "markets_summary": {
            "commodities": [{k: a[k] for k in ("symbol", "name", "price", "pct_change", "unit", "asof") if k in a} for a in mkt.get("commodities", [])],
            "crypto": [{k: a[k] for k in ("symbol", "name", "price", "pct_change", "asof") if k in a} for a in mkt.get("crypto", [])],
            "indices": [{k: a[k] for k in ("symbol", "name", "price", "pct_change", "asof") if k in a} for a in mkt.get("indices", [])]
        },
        "ai_executive_brief": ai.get("executive_brief", ""),
        "endpoints": {
            "state_json": "api/state.json",
            "portal_data": "data/portal_data.json",
            "markets_news": "data/markets_news.json",
            "knowledge_atlas": "data/knowledge_atlas.json",
            "llms_txt": "llms.txt"
        }
    }
    api_dir = Path("docs/api")
    api_dir.mkdir(parents=True, exist_ok=True)
    tmp_json = api_dir / "state.json.tmp"
    tmp_json.write_text(json.dumps(state, indent=2), encoding="utf-8")
    tmp_json.replace(api_dir / "state.json")

    # 2. Build /llms.txt
    w_lines = [f"- {v['name']}: {v['latest'][1]} {v['unit']} ({v['latest'][0]})" for v in state["world_aggregates"].values()]
    m_lines = [f"- {a['name']} ({a['symbol']}): {a['price']} ({a.get('pct_change', 0):+.2f}%)" for a in (state["markets_summary"]["commodities"][:4] + state["markets_summary"]["crypto"][:2])]
    llms_txt = "\n".join([
        "# Global Economic Intelligence",
        "> Autonomous economic, financial markets, digital value creation, and frontier-tech intelligence platform created by Madhav Dhakal.",
        f"> Last Updated: {now_npt}",
        "",
        "## Machine-Readable Endpoints",
        "- Full State JSON: https://madhav55dhakal.github.io/global-econ-intelligence/api/state.json",
        "- Sovereign Indicators (217 economies, 50 series): https://madhav55dhakal.github.io/global-econ-intelligence/data/portal_data.json",
        "- Markets & News Wire: https://madhav55dhakal.github.io/global-econ-intelligence/data/markets_news.json",
        "- Economics & Frontier-Tech Atlas: https://madhav55dhakal.github.io/global-econ-intelligence/data/knowledge_atlas.json",
        "",
        "## Official World Aggregates (World Bank WLD)",
        *w_lines,
        "",
        "## Key Market Benchmarks",
        *m_lines,
        "",
        "## Browser WebMCP Tools",
        "- `get_live_metrics`: Returns current World Bank WLD aggregates and key market benchmarks.",
        "- `compare_economies`: Compares 2 to 5 economies by ISO3 code on any World Bank indicator.",
        "- `search_economics_atlas`: Searches the Economics, Digital/AI, Quantum/PQC, and 2050 Encyclopedia."
    ])
    tmp_txt = Path("docs/llms.txt.tmp")
    tmp_txt.write_text(llms_txt, encoding="utf-8")
    tmp_txt.replace(Path("docs/llms.txt"))
    print("SUCCESS: Generated docs/api/state.json and docs/llms.txt")

if __name__ == "__main__":
    main()
