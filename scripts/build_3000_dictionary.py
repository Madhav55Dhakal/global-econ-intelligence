"""Build a 3,100+ term A-Z Economics, Digital Economy & Frontier-AI Dictionary (26 lazy-loaded A-Z files)."""
import json
import re
import time
from pathlib import Path
import requests

DICT_DIR = Path("docs/data/dict")
SUMMARY_PATH = Path("docs/data/economics_dictionary.json")
REVIEW_DATE = "2027-01-01"
TARGET_TOTAL = 3100
HEADERS = {"User-Agent": "GlobalEconomicIntelligence/1.0 (https://madhav55dhakal.github.io/global-econ-intelligence/)"}

FRONTIER_AND_CORE_PACK = [
  {"term": "Artificial Narrow Intelligence (ANI)", "jel": "O33", "cat": "AI & Frontier Tech Economics", "def": "AI systems specialized in bounded domains (language, vision, coding, forecasting) that cannot autonomously generalize across unrelated cognitive or physical tasks without retraining.", "plain": "Today's specialized AI—including frontier LLMs and coding agents—that excels at defined tasks but lacks general human-wide adaptability.", "formula": "Domain-Specific Optimization: max E[Reward | Task T]", "app": "Enterprise workflow automation, financial risk scoring, and econometric forecasting.", "ref": "OECD AI Observatory; Stanford AI Index"},
  {"term": "Artificial General Intelligence (AGI)", "jel": "O33", "cat": "AI & Frontier Tech Economics", "def": "AI matching or exceeding human cognitive flexibility across virtually all intellectual domains, capable of autonomous cross-domain learning, causal reasoning, and long-horizon planning.", "plain": "AI that can learn and perform almost any intellectual job a human can do without needing to be retrained for every new task.", "formula": "Cognitive Substitution across Tasks → Potential TFP Inflection", "app": "Macroeconomic modeling of labor-share shifts, compute demand, and sovereign AI competitiveness.", "ref": "Stanford AI Index; IMF AI Preparedness"},
  {"term": "Artificial Superintelligence (ASI)", "jel": "O33", "cat": "AI & Frontier Tech Economics", "def": "Hypothetical intellect vastly surpassing collective human cognitive performance across scientific discovery, strategic planning, and engineering, potentially driven by recursive self-improvement.", "plain": "AI far smarter than all humans combined—capable of inventing new science, chips, and economic systems faster than humans can audit.", "formula": "Recursive Self-Improvement: Capability(t+1) = F(Capability(t), Compute, Energy)", "app": "Long-horizon AI governance, existential risk economics, and sovereign compute treaty frameworks.", "ref": "AI Safety & Governance Literature; OECD"},
  {"term": "Agentic AI Economy", "jel": "O33", "cat": "AI & Frontier Tech Economics", "def": "An economic regime in which autonomous AI agents plan, execute transactions, write code, negotiate procurement, and coordinate supply chains as active economic producers.", "plain": "An economy where AI doesn't just answer questions—it autonomously runs software, manages logistics, and executes business workflows.", "formula": "Output Y = F(Human Labor, Capital, Autonomous Agent Compute)", "app": "2050 macroeconomic scenarios, outcome-based software pricing, and autonomous financial operations.", "ref": "Global Economic Intelligence Research"},
  {"term": "AI Alignment", "jel": "O38", "cat": "AI & Frontier Tech Economics", "def": "The technical and governance challenge of ensuring advanced AI systems reliably pursue intended human objectives without reward hacking, deception, or systemic negative externalities.", "plain": "Making sure powerful AI systems actually do what humans intend safely, rather than exploiting loopholes.", "formula": "Principal-Agent Problem generalized to Autonomous Algorithms", "app": "Financial trading safeguards, NIST AI RMF compliance, and autonomous policy systems.", "ref": "NIST AI Risk Management Framework"},
  {"term": "AI Compute & Energy Bottleneck", "jel": "Q43", "cat": "AI & Frontier Tech Economics", "def": "Structural macroeconomic constraint in which AI scaling and digital output are limited by gigawatt-scale clean electricity, semiconductor fabrication (EUV), and GPU/TPU cluster capacity.", "plain": "Why clean electricity and computer chips—not just human workers—are becoming the hardest limits on future economic growth.", "formula": "Frontier AI Output ≤ min(Semiconductor Capacity, Grid Gigawatts, Capital)", "app": "Grid transmission investment, nuclear/solar power-purchase agreements, and sovereign AI infrastructure.", "ref": "IEA Electricity Report; OECD"},
  {"term": "Algorithmic Collusion", "jel": "L41", "cat": "Digital Economy", "def": "Tacit or automated supra-competitive pricing achieved when competing firms deploy dynamic pricing algorithms that learn to sustain high margins without explicit human agreements.", "plain": "When rival companies' pricing software automatically learns to keep prices high together without executives ever meeting.", "formula": "Dynamic Pricing Reinforcement Learning → Supra-Competitive Markup", "app": "Modern antitrust enforcement in e-commerce, ride-sharing, and airline/hotel pricing.", "ref": "OECD Competition Committee"},
  {"term": "Circular Economy", "jel": "Q53", "cat": "Environmental Economics", "def": "An industrial economic system designed to eliminate waste by keeping products, components, and critical minerals in continuous reuse, remanufacturing, and closed-loop recycling.", "plain": "Replacing 'extract-make-throw away' supply chains with closed-loop recycling and urban mining of valuable metals.", "formula": "Material Circularity Rate = Recycled Input / Total Material Input", "app": "Battery mineral recovery (lithium, copper, cobalt) and industrial decarbonization.", "ref": "UN Environment Programme; World Bank"},
  {"term": "Compute Tax (Automation Tax)", "jel": "H25", "cat": "Public Economics", "def": "A proposed fiscal instrument levying taxes on high-scale AI compute clusters, automated capital, or robotic output to fund worker reskilling, UBI, or public services.", "plain": "Taxing massive AI data centers or robots to help replace lost payroll taxes and fund social safety nets.", "formula": "Tax Revenue = τ × (Data Center Compute / Automated Value Added)", "app": "Long-run 2050 fiscal sustainability debates under high labor automation.", "ref": "IMF Fiscal Affairs; Public Finance"},
  {"term": "Cryptographic Bill of Materials (CBOM)", "jel": "O33", "cat": "Quantum & Cyber Economics", "def": "A structured machine-readable inventory cataloging every cryptographic algorithm, key length, certificate, and protocol deployed across an organization's software and APIs.", "plain": "A complete master list of every digital lock and encryption key an organization uses so vulnerable ones can be upgraded before quantum attacks.", "formula": "CBOM = Inventory(Algorithms, Keys, Certificates, Dependencies)", "app": "Mandatory first step for banks and governments migrating to NIST FIPS 203/204/205.", "ref": "NIST; CISA"},
  {"term": "Digital Agriculture (Agri-Tech)", "jel": "Q16", "cat": "Agricultural Economics", "def": "Integration of precision sensors, satellite remote sensing, drones, farm management software, and digital agri-fintech to raise crop yields, input efficiency, and farm profitability.", "plain": "Using satellites, soil sensors, mobile weather advice, and digital credit to help farmers grow more food with less water and fertilizer.", "formula": "Farm Profit = (Yield × Price) − Input Cost − Transaction/Credit Cost", "app": "Climate-resilient farming and smallholder value creation in Nepal, India, and developing economies.", "ref": "FAO; World Bank; CGIAR"},
  {"term": "Digital Twin", "jel": "O33", "cat": "Digital Economy", "def": "A live virtual replica of a physical asset, factory, power grid, supply chain, or city continuously updated with sensor data to simulate shocks and optimize decisions before real-world spending.", "plain": "A real-time virtual clone of a factory, farm, or power grid used to test ideas cheaply before making expensive physical changes.", "formula": "Physical Asset + IoT Telemetry → Real-Time Simulation & Optimization", "app": "Predictive maintenance, smart-grid balancing, and urban flood/infrastructure planning.", "ref": "OECD Digital Economy"},
  {"term": "Dutch Disease", "jel": "F41", "cat": "International Economics", "def": "An economic phenomenon where a sharp inflow of foreign currency (from natural resource booms or massive remittances) appreciates the real exchange rate, making domestic manufacturing and exports less competitive.", "plain": "When a boom in oil exports or remittances makes a country's currency too strong, unintentionally hurting local factories and farmers.", "formula": "FX Inflow Surge → Real Exchange Rate Appreciation → Tradable Sector Contraction", "app": "Resource-rich economies and high-remittance developing nations like Nepal.", "ref": "Corden & Neary (1982); IMF"},
  {"term": "Friend-Shoring", "jel": "F13", "cat": "International Trade", "def": "Strategic reorganization of global supply chains to source critical inputs (semiconductors, minerals, pharmaceuticals) from geopolitically aligned partner nations rather than lowest-cost rivals.", "plain": "Moving factories and supply chains to politically friendly countries to reduce war and sanctions risk, even if costs are slightly higher.", "formula": "Supply Chain Choice = min(Unit Cost + Geopolitical Disruption Risk)", "app": "'China + N' diversification toward India, Vietnam, Mexico, and Indonesia.", "ref": "WTO; IMF Geoeconomic Fragmentation"},
  {"term": "Harvest Now, Decrypt Later (HNDL)", "jel": "O33", "cat": "Quantum & Cyber Economics", "def": "A cyber-espionage strategy in which adversaries intercept and archive classical encrypted data today with the intent to decrypt it once a Cryptographically Relevant Quantum Computer arrives.", "plain": "Stealing locked data today and storing it in a vault until future quantum computers can break the lock.", "formula": "Threat Window: (Data Shelf-Life + Migration Time) > Time to CRQC", "app": "Drives immediate hybrid PQC adoption in banking, defense, and sovereign health records.", "ref": "NIST; NSA; CISA"},
  {"term": "Network Effects", "jel": "L14", "cat": "Digital Economy", "def": "Economic property in which the value of a platform, payment rail, or software standard increases as more users or complementary developers join the network.", "plain": "Why payment apps, marketplaces, and social networks become more useful—and harder to compete against—the more people use them.", "formula": "Metcalfe Approximation: Network Value ∝ n(n − 1) / 2", "app": "Digital platform market power, UPI/mobile-money adoption, and interoperability antitrust rules.", "ref": "Katz & Shapiro (1985); OECD"},
  {"term": "Phillips Curve", "jel": "E31", "cat": "Macroeconomics", "def": "Empirical relationship illustrating a short-run inverse trade-off between unemployment and inflation, which shifts when inflation expectations become unanchored or supply shocks hit.", "plain": "The short-term tug-of-war where very low unemployment tends to push wages and inflation up—unless supply shocks cause both to rise together.", "formula": "π_t = π_t^e − β(u_t − u*) + ε_t", "app": "Central bank monetary policy calibration and inflation-expectations anchoring.", "ref": "Phillips (1958); Friedman (1968); Federal Reserve"},
  {"term": "Platform Take Rate", "jel": "L86", "cat": "Digital Economy", "def": "The percentage fee or commission retained by a digital marketplace, app store, or payment network on each dollar of Gross Merchandise Value (GMV) transacted.", "plain": "The percentage cut a digital platform charges buyers and sellers on every transaction.", "formula": "Take Rate (%) = (Platform Net Revenue / Gross Merchandise Value) × 100", "app": "Measuring digital platform market power, antitrust scrutiny, and SaaS/marketplace monetization.", "ref": "Industrial Organization; OECD"},
  {"term": "Recursive Self-Improvement", "jel": "O33", "cat": "AI & Frontier Tech Economics", "def": "Feedback loop in which an advanced AI system autonomously improves its own training algorithms, architectures, or chip designs, accelerating capability gains exponentially.", "plain": "AI systems designing smarter next-generation AI systems faster than human engineers can.", "formula": "d(Capability)/dt = f(Capability, Compute, Verification)", "app": "Core mechanism behind ASI risk scenarios and compute governance treaties.", "ref": "AI Economics & Safety Literature"},
  {"term": "Shadow Banking (NBFI)", "jel": "G23", "cat": "Financial Economics", "def": "Non-Bank Financial Intermediation—including money market funds, private credit, hedge funds, and stablecoin issuers—that performs credit and maturity transformation outside traditional banking regulation.", "plain": "Bank-like lending and investment firms that operate outside normal bank deposit rules and can amplify financial panics.", "formula": "Leverage + Liquidity Mismatch outside Central Bank Discount Window", "app": "Financial Stability Board (FSB) systemic risk monitoring.", "ref": "FSB; BIS; IMF GFSR"},
  {"term": "Solow-Swan Growth Model", "jel": "O41", "cat": "Macroeconomics", "def": "Foundational neoclassical growth model demonstrating that capital accumulation alone faces diminishing returns, making technological progress (TFP) the sole driver of permanent per-capita income growth.", "plain": "The classic growth equation proving that building more machines eventually slows down—so long-term prosperity depends on innovation and productivity.", "formula": "Y = A · K^α · L^(1−α);   Steady State: s · f(k*) = (n + δ)k*", "app": "Explaining economic convergence, middle-income traps, and why digital/AI TFP matters.", "ref": "Solow (1956); World Bank"},
  {"term": "Sovereign AI", "jel": "O38", "cat": "AI & Frontier Tech Economics", "def": "A nation's strategic capability to build, host, govern, and deploy AI models using domestic compute infrastructure, local language datasets, and national regulatory frameworks.", "plain": "A country building its own AI computing power and local-language models so it doesn't depend entirely on foreign tech monopolies.", "formula": "National Compute + Local Data + Talent + Governance", "app": "National AI strategies across India, EU, Middle East, and developing economies.", "ref": "OECD AI Observatory; UNDP"},
  {"term": "Space Economy", "jel": "O33", "cat": "Frontier Tech Economics", "def": "The full value chain of orbital and deep-space commercial activities, including reusable launch systems, satellite broadband/Earth observation, space-based agricultural sensing, and in-orbit manufacturing.", "plain": "The fast-growing business of satellites, space internet, crop-monitoring imagery, and orbital logistics.", "formula": "Launch Cost ($/kg) ↓ → Commercial Satellite & Data Services ↑", "app": "Rural broadband connectivity, satellite night-lights GDP nowcasting, and precision agriculture.", "ref": "OECD Space Economy"},
  {"term": "Synthetic Data", "jel": "C81", "cat": "AI & Frontier Tech Economics", "def": "Artificially generated training or statistical data created by physical simulators, generative models, or privacy-preserving algorithms rather than direct human observation.", "plain": "Computer-generated training data used when real-world data is scarce, private, or too expensive to collect.", "formula": "Real Data + Physics/Reasoning Simulators → Augmented Training Distribution", "app": "Training frontier AI reasoning models and privacy-safe banking/health analytics.", "ref": "NIST; Stanford AI Index"},
  {"term": "Taylor Rule", "jel": "E52", "cat": "Central Banking", "def": "A quantitative monetary policy guideline prescribing how a central bank should adjust its nominal policy interest rate in response to inflation deviations and the output gap.", "plain": "A famous central bank formula showing how high interest rates should be based on inflation and economic growth.", "formula": "i = r* + π + 0.5(π − π*) + 0.5(y − y*)", "app": "Benchmarking whether the Federal Reserve, ECB, or RBI is 'behind the curve' on inflation.", "ref": "Taylor (1993); Federal Reserve"},
  {"term": "Test-Time Compute", "jel": "O33", "cat": "AI & Frontier Tech Economics", "def": "Allocating additional computational power during AI inference so reasoning models can search, verify steps, and self-correct before producing a final output.", "plain": "Letting an AI model spend extra computing time 'thinking' and checking its math before answering a hard problem.", "formula": "Accuracy = f(Pre-Training Compute, Test-Time Reasoning Compute)", "app": "Reshaping cloud data-center electricity demand and AI inference pricing economics.", "ref": "Stanford AI Index"},
  {"term": "Universal Basic Income (UBI) & Services (UBS)", "jel": "H53", "cat": "Public Economics", "def": "UBI provides unconditional regular cash transfers to all citizens; UBS provides free or subsidized essential services (healthcare, education, transit, digital connectivity) to buffer AI-era displacement.", "plain": "Two competing safety-net ideas for an automated future: giving every citizen regular cash (UBI) or making core essentials free (UBS).", "formula": "Net Fiscal Cost = Gross Transfer − Progressive Tax Clawback", "app": "2050 income distribution models alongside Citizen Sovereign Wealth Funds.", "ref": "IMF; World Bank Social Protection"},
  {"term": "World Models (AI)", "jel": "O33", "cat": "AI & Frontier Tech Economics", "def": "AI architectures trained to learn internal causal and physical representations of environments, enabling robots and autonomous agents to simulate consequences before acting.", "plain": "AI systems that understand how the real physical world works so robots and agents can plan safely.", "formula": "State(t+1) = WorldModel(State(t), Action(t))", "app": "Humanoid robotics, autonomous logistics, and industrial digital twins.", "ref": "Frontier AI Research"},
  {"term": "Zero Marginal Cost Economy", "jel": "D24", "cat": "Digital Economy", "def": "Economic sector where digital goods—software, AI queries, media, translations—can be replicated for additional users at near-zero incremental cost after upfront R&D/compute investment.", "plain": "When copying software or AI services for one more customer costs almost nothing, pushing economic value toward energy, land, and human trust.", "formula": "MC → 0  ⇒  High Fixed Cost / Near-Zero Variable Cost Pricing", "app": "Explains freemium business models, digital natural monopolies, and 2050 scarcity shifts.", "ref": "Digital Economics Literature"}
]

WIKI_CATEGORIES = [
    ("Category:Economics_terminology", "Economics Terminology"),
    ("Category:Macroeconomics", "Macroeconomics"),
    ("Category:Microeconomics", "Microeconomics"),
    ("Category:Monetary_economics", "Monetary Economics"),
    ("Category:International_trade", "International Trade"),
    ("Category:Financial_markets", "Financial Economics"),
    ("Category:Development_economics", "Development Economics"),
    ("Category:Econometrics", "Econometrics & Statistics"),
    ("Category:Public_economics", "Public Finance & Economics"),
    ("Category:Behavioral_economics", "Behavioral Economics"),
    ("Category:Digital_economy", "Digital Economy"),
    ("Category:Artificial_intelligence", "AI & Frontier Tech Economics"),
]

def build_explanation_and_app(name, cat, note, org):
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", note) if s.strip()]
    first = sents[0] if sents else note
    if len(first) > 220:
        first = first[:217].rsplit(" ", 1)[0] + "..."
    plain = (
        f"In plain terms, {name} is a core concept in {cat.lower()}. "
        f"{first} Economists and analysts use it to interpret market behavior, compare economies, and evaluate policy trade-offs."
    )
    app = (
        f"Applied by policymakers, central banks, researchers, and market participants in {cat} "
        f"to benchmark performance, diagnose structural trends, and support evidence-based decisions (Reference: {org[:120]})."
    )
    return plain, app

def fetch_wikipedia_concepts(existing_keys, max_terms=1400):
    terms = []
    api = "https://en.wikipedia.org/w/api.php"
    for cat_slug, cat_label in WIKI_CATEGORIES:
        if len(terms) >= max_terms:
            break
        try:
            params = {
                "action": "query", "format": "json", "generator": "categorymembers",
                "gcmtitle": cat_slug, "gcmtype": "page", "gcmlimit": 200,
                "prop": "extracts", "exintro": 1, "explaintext": 1, "exsentences": 3, "exlimit": "max"
            }
            r = requests.get(api, params=params, headers=HEADERS, timeout=15)
            r.raise_for_status()
            pages = (r.json().get("query") or {}).get("pages") or {}
            added = 0
            for p in pages.values():
                title = re.sub(r"\s*\([^)]*\)$", "", (p.get("title") or "")).strip()
                ext = re.sub(r"\s+", " ", (p.get("extract") or "")).strip()
                if not title or not title[0].isalpha() or len(ext) < 60:
                    continue
                if any(title.lower().startswith(x) for x in ("list of ", "index of ", "outline of ", "category:", "portal:", "template:")):
                    continue
                key = title.lower()
                if key in existing_keys:
                    continue
                existing_keys.add(key)
                plain, app = build_explanation_and_app(title, cat_label, ext, "Encyclopedic Economics Reference")
                terms.append({
                    "term": title, "cat": cat_label, "def": ext, "plain": plain, "app": app,
                    "ref": f"Wikipedia Economics Archive · {cat_label}", "reviewed": REVIEW_DATE, "type": "concept"
                })
                added += 1
                if len(terms) >= max_terms:
                    break
            print(f"Concepts [{cat_label}]: +{added} (running total: {len(terms)})")
            time.sleep(0.15)
        except Exception as e:
            print(f"Skipped {cat_label}: {type(e).__name__}")
    return terms

def fetch_worldbank_terms(existing_keys, needed):
    terms = []
    page = 1
    while len(terms) < needed and page <= 20:
        url = f"https://api.worldbank.org/v2/indicator?format=json&per_page=1000&page={page}"
        r = requests.get(url, timeout=25, headers=HEADERS)
        r.raise_for_status()
        payload = r.json()
        if not isinstance(payload, list) or len(payload) < 2 or not payload[1]:
            break
        for row in payload[1]:
            name = re.sub(r"\s+", " ", (row.get("name") or "")).strip()
            note = re.sub(r"\s+", " ", (row.get("sourceNote") or "")).strip()
            org = re.sub(r"\s+", " ", (row.get("sourceOrganization") or "World Bank Open Data")).strip()
            ind_id = row.get("id", "")
            topics = [t.get("value", "").strip() for t in (row.get("topics") or []) if t.get("value")]
            cat = topics[0] if topics else "Economic & Statistical Indicator"
            if not name or not name[0].isalpha() or len(note) < 45:
                continue
            key = name.lower()
            if key in existing_keys:
                continue
            existing_keys.add(key)
            plain, app = build_explanation_and_app(name, cat, note, org)
            terms.append({
                "term": name, "cat": cat, "def": note, "plain": plain, "app": app,
                "ind": ind_id, "ref": org[:180], "reviewed": REVIEW_DATE, "type": "official_indicator"
            })
            if len(terms) >= needed:
                break
        print(f"World Bank Page {page}: accumulated {len(terms)} institutional terms...")
        page += 1
    return terms

def main():
    curated = []
    if SUMMARY_PATH.exists():
        old = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
        for t in old.get("terms", []):
            if t.get("type") not in ("official_indicator", "concept"):
                t["reviewed"] = REVIEW_DATE
                curated.append(t)

    seen = {t["term"].lower() for t in curated}
    for item in FRONTIER_AND_CORE_PACK:
        if item["term"].lower() not in seen:
            item["reviewed"] = REVIEW_DATE
            curated.append(item)
            seen.add(item["term"].lower())

    print(f"1. Curated deep theory + Digital/AI/AGI/ASI entries: {len(curated)}")
    wiki_terms = fetch_wikipedia_concepts(seen, max_terms=1400)
    needed = max(0, TARGET_TOTAL - len(curated) - len(wiki_terms))
    wb_terms = fetch_worldbank_terms(seen, needed)

    all_terms = curated + wiki_terms + wb_terms
    all_terms.sort(key=lambda x: x["term"].lower())

    DICT_DIR.mkdir(parents=True, exist_ok=True)
    buckets = {ch: [] for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}
    for t in all_terms:
        ch = t["term"][0].upper()
        if ch in buckets:
            buckets[ch].append(t)

    index_rows, counts = [], {}
    for ch, items in buckets.items():
        counts[ch] = len(items)
        out_p = DICT_DIR / f"{ch.lower()}.json"
        tmp = out_p.with_suffix(".tmp")
        tmp.write_text(json.dumps({"letter": ch, "count": len(items), "terms": items}, separators=(",", ":")), encoding="utf-8")
        tmp.replace(out_p)
        for i, it in enumerate(items):
            tier = 2 if it.get("type") not in ("official_indicator", "concept") else (1 if it.get("type") == "concept" else 0)
            index_rows.append([it["term"], it["cat"], ch, i, tier])

    idx_path = DICT_DIR / "index.json"
    tmp_idx = idx_path.with_suffix(".tmp")
    tmp_idx.write_text(json.dumps({
        "total": len(all_terms), "curated_count": len(curated),
        "reviewed": REVIEW_DATE, "counts": counts, "items": index_rows
    }, separators=(",", ":")), encoding="utf-8")
    tmp_idx.replace(idx_path)

    tmp_sum = SUMMARY_PATH.with_suffix(".tmp")
    tmp_sum.write_text(json.dumps({
        "count": len(all_terms), "curated_count": len(curated),
        "reviewed": REVIEW_DATE, "sharded": True, "terms": curated
    }, separators=(",", ":")), encoding="utf-8")
    tmp_sum.replace(SUMMARY_PATH)

    non_empty = "".join(ch for ch, n in counts.items() if n > 0)
    print(f"SUCCESS: Built {len(all_terms):,} A-Z economic vocabulary terms across {len(non_empty)} letters ({non_empty})!")

if __name__ == "__main__":
    main()
