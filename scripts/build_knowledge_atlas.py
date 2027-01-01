"""Build the complete structured Economics, Digital/AI, Quantum/PQC, Value Creation & 2050 Encyclopedia."""
import json
from pathlib import Path

OUT_PATH = Path("docs/data/knowledge_atlas.json")

ATLAS = {
  "tabs": [
    {
      "id": "branches",
      "label": "Branches of Economics",
      "groups": [
        {
          "title": "1. The Two Core Branches",
          "items": [
            {"name": "Microeconomics", "formula": "MR = MC (Profit Maximization); MUx/Px = MUy/Py", "desc": "Studies the choices and interactions of individual consumers, households, and firms, focusing on specific markets, pricing, elasticity, and resource allocation.", "app": "Used in antitrust regulation, dynamic pricing, auction design, and corporate strategy."},
            {"name": "Macroeconomics", "formula": "Y = C + I + G + (X - M)", "desc": "Examines the economy as a whole using aggregate indicators such as national output (GDP), inflation, unemployment, business cycles, and long-term economic growth.", "app": "Guides central bank monetary policy, national fiscal budgets, and sovereign debt management."}
          ]
        },
        {
          "title": "2. Quantitative & Theoretical Methods",
          "items": [
            {"name": "Econometrics", "formula": "Y = β0 + β1X + ε", "desc": "Applies statistical methods, regression models, and empirical data to test economic theories, establish causal inference, and forecast macroeconomic outcomes.", "app": "Policy impact evaluation (RCTs, DiD), inflation forecasting, and financial risk modeling."},
            {"name": "Mathematical Economics", "desc": "Uses calculus, linear algebra, optimization, and formal mathematical proofs to represent economic relationships rigorously.", "app": "General equilibrium modeling and optimal taxation theory."},
            {"name": "Game Theory", "desc": "Analyzes strategic decision-making where one party's optimal choice depends on the actions of others (Nash equilibrium, auctions, oligopolies, bargaining).", "app": "Spectrum auctions, central bank credibility, trade negotiations, and platform competition."},
            {"name": "Information Economics", "desc": "Examines how asymmetric information, signaling, and screening affect markets, leading to adverse selection or moral hazard.", "app": "Insurance pricing, credit scoring, labor credentialing, and digital platform trust systems."}
          ]
        },
        {
          "title": "3. Policy, Public Sector & Global Fields",
          "items": [
            {"name": "Public Economics & Public Finance", "desc": "Studies government taxation, public spending, budget deficits, public goods, and how policy balances efficiency and equity.", "app": "Tax reform, social safety nets, and sovereign debt sustainability."},
            {"name": "Monetary & Financial Economics", "desc": "Focuses on money supply, banking systems, interest rates, central banks, asset pricing, and systemic financial stability.", "app": "Inflation targeting, interest rate policy, and macroprudential bank regulation."},
            {"name": "International Economics", "desc": "Covers cross-border trade, tariffs, comparative advantage, exchange rates, balance of payments, and global capital flows.", "app": "Trade agreements, FX reserve adequacy, and supply-chain resilience."},
            {"name": "Development Economics", "desc": "Investigates poverty reduction, living standards, healthcare, education, institutions, and structural transformation in developing nations.", "app": "Digital public infrastructure, remittance mobilization, and rural growth programs."},
            {"name": "Welfare Economics", "desc": "Evaluates how resource allocation affects overall social well-being, Pareto efficiency, and income distribution.", "app": "Cost-benefit analysis of public infrastructure and redistribution policies."}
          ]
        },
        {
          "title": "4. Sector & Applied Fields",
          "items": [
            {"name": "Behavioral Economics", "desc": "Integrates psychology to study cognitive biases, bounded rationality, and how framing ('nudges') influences real-world economic choices.", "app": "Auto-enrollment in retirement savings and simplified public benefit forms."},
            {"name": "Labor Economics", "desc": "Analyzes wage determination, employment dynamics, human capital, unions, migration, and AI occupational exposure.", "app": "Minimum wage policy, workforce reskilling, and labor market mobility."},
            {"name": "Industrial Organization", "desc": "Studies firm behavior, market structures, competition, monopolies, oligopolies, and digital platform antitrust regulation.", "app": "Merger review, cloud/compute competition, and anti-monopoly enforcement."},
            {"name": "Environmental & Resource Economics", "desc": "Examines natural resource extraction, carbon pricing, negative externalities, biodiversity, and climate sustainability.", "app": "Emissions trading systems (EU ETS), carbon taxes, and green bonds."},
            {"name": "Health Economics", "desc": "Evaluates healthcare spending, insurance markets, medical innovation, preventive ROI, and patient/provider incentives.", "app": "Universal health coverage design and AI-assisted early diagnostics."},
            {"name": "Urban, Regional & Real Estate Economics", "desc": "Studies spatial economics, housing cycles, city transit, zoning, agglomeration, and regional growth.", "app": "Affordable housing policy, transit-oriented development, and smart cities."},
            {"name": "Agricultural & Rural Economics", "desc": "Focuses on food production, commodity markets, farm profitability, precision AgTech, and food security.", "app": "Crop insurance, fertilizer subsidy reform, and digital farm marketplaces."},
            {"name": "Institutional & Law Economics", "desc": "Analyzes how legal rules, property rights, transaction costs, social norms, and governance institutions shape incentives.", "app": "Contract enforcement, intellectual property law, and anti-corruption reforms."},
            {"name": "Managerial Economics", "desc": "Applies microeconomic tools, pricing analytics, and demand forecasting directly to corporate strategy.", "app": "Capital budgeting, subscription pricing, and unit-economics optimization."},
            {"name": "Economic History & Demographic Economics", "desc": "Tracks historical crises, industrialization, and how aging, migration, and fertility reshape long-run growth.", "app": "Pension sustainability and youth demographic dividend planning."}
          ]
        }
      ]
    },
    {
      "id": "systems_concepts",
      "label": "Systems, Schools & Concepts",
      "groups": [
        {
          "title": "1. Major Economic Systems",
          "items": [
            {"name": "Market Economy", "desc": "Private individuals and firms own resources; allocation is driven by supply, demand, and price signals."},
            {"name": "Command Economy", "desc": "The state owns major assets and allocates output through centralized government planning and quotas."},
            {"name": "Mixed Economy", "desc": "Combines private enterprise and market pricing with public regulation, social safety nets, and state intervention."},
            {"name": "Traditional Economy", "desc": "Guided by custom, heritage, and community roles—typically centered on subsistence agriculture and barter."}
          ]
        },
        {
          "title": "2. Major Schools of Economic Thought",
          "items": [
            {"name": "Classical Economics", "desc": "Holds that free markets self-regulate via price signals and the 'invisible hand' with minimal state interference (Adam Smith, David Ricardo)."},
            {"name": "Neoclassical Economics", "desc": "Focuses on marginal utility, supply-and-demand equilibrium, and rational optimization by consumers and firms."},
            {"name": "Keynesian Economics", "desc": "Argues that aggregate demand drives short-run output and that counter-cyclical fiscal/monetary policy stabilizes recessions (John Maynard Keynes)."},
            {"name": "Monetarism", "desc": "Emphasizes that controlling the growth of the money supply is the primary lever for managing inflation and stability (Milton Friedman)."},
            {"name": "Austrian Economics", "desc": "Stresses subjective individual value, entrepreneurship, spontaneous order, and how artificial credit expansion distorts prices (Menger, Mises, Hayek)."},
            {"name": "Marxian Economics", "desc": "Critiques capitalism through class conflict, labor theory of value, and systemic inequality, advocating collective ownership (Karl Marx)."}
          ]
        },
        {
          "title": "3. Foundational, Micro & Macro Concepts",
          "items": [
            {"name": "Scarcity & Opportunity Cost", "desc": "Unlimited human wants colliding with finite resources; opportunity cost is the value of the next-best alternative forgone."},
            {"name": "Marginal Analysis & Incentives", "desc": "Weighing additional (marginal) benefit against marginal cost; incentives are rewards or penalties altering behavior."},
            {"name": "Factors of Production & PPF", "desc": "Land, labor, capital, and entrepreneurship; the Production Possibilities Frontier (PPF) maps maximum efficient output combinations."},
            {"name": "Supply, Demand & Elasticity", "formula": "Ed = (%ΔQd) / (%ΔP)", "desc": "Market-clearing equilibrium prices and the sensitivity of quantity demanded/supplied to price or income changes."},
            {"name": "Market Structures & Market Failure", "desc": "Perfect competition, monopolistic competition, oligopoly, and monopoly; failures include externalities, public goods, and asymmetric information."},
            {"name": "Comparative Advantage", "desc": "Ability to produce a good at a lower opportunity cost than another party, forming the basis for mutually beneficial trade."},
            {"name": "GDP, Inflation & Business Cycle", "desc": "Aggregate output, sustained price-level changes (CPI/PCE), and recurring cycles of expansion, peak, contraction, and trough."},
            {"name": "Fiscal & Monetary Policy", "desc": "Government tax/spending levers (Fiscal) versus central bank interest rate and liquidity operations (Monetary)."}
          ]
        }
      ]
    },
    {
      "id": "indicators_timing",
      "label": "Indicators & Timing",
      "groups": [
        {
          "title": "1. Economic Timing Classification",
          "items": [
            {"name": "Leading Indicators", "desc": "Shift before the broader economy turns; used for 3–12 month forecasting. Examples: Yield curve spread (10Y-2Y), PMI, building permits, stock indexes, consumer sentiment."},
            {"name": "Coincident Indicators", "desc": "Move simultaneously with aggregate economic activity to show current conditions. Examples: Real GDP, industrial production, non-farm payrolls, retail sales."},
            {"name": "Lagging Indicators", "desc": "Confirm trends months after an economic turning point. Examples: Unemployment rate (U-3), CPI inflation, corporate profits, interest rates."}
          ]
        },
        {
          "title": "2. Output, Inflation & Labor Indicators",
          "items": [
            {"name": "Nominal, Real & PPP GDP", "desc": "Nominal GDP uses current prices; Real GDP adjusts for inflation; PPP GDP adjusts for local cost-of-living differences."},
            {"name": "GNI / GNP & Per Capita Income", "desc": "Total income earned by residents including abroad; GNI per capita (Atlas) classifies low-, middle-, and high-income economies."},
            {"name": "CPI, Core CPI, PCE & PPI", "desc": "Consumer basket inflation (CPI), ex-food/energy (Core), Fed's preferred substitution-adjusted gauge (PCE), and wholesale producer prices (PPI)."},
            {"name": "U-3, U-6, LFPR & Non-Farm Payrolls", "desc": "Headline unemployment (U-3), broad underemployment (U-6), labor force participation, and monthly US payroll employment (including covered government workers)."}
          ]
        },
        {
          "title": "3. Monetary, Fiscal, Trade & Human Development",
          "items": [
            {"name": "Policy Rate, M1/M2 & Velocity", "desc": "Benchmark central bank rate, liquid money supply (M1 cash/checking; M2 + savings/MMFs), and spending turnover (Velocity = Nominal GDP / M2)."},
            {"name": "Debt-to-GDP, Deficit & Tax-to-GDP", "desc": "Measures sovereign solvency, annual fiscal gap, and public-sector revenue mobilization capacity."},
            {"name": "Trade Balance, Current Account & FX Reserves", "desc": "Net exports, comprehensive external balance (including remittances & income), and central bank external shock buffers."},
            {"name": "HDI, Gini, MPI & Literacy Rate", "desc": "UNDP Human Development Index (Health, Education, GNI/PPP), income inequality (Gini 0–100), Multidimensional Poverty, and adult/youth literacy."}
          ]
        }
      ]
    },
    {
      "id": "digital_ai_value",
      "label": "Digital, AI & Value Creation",
      "groups": [
        {
          "title": "1. Digital Literacy (7 Core Pillars — UNESCO DLGF / EU DigComp)",
          "items": [
            {"name": "1. Hardware & Software Operations", "desc": "Operating devices, managing files, adjusting system settings, and navigating core productivity software."},
            {"name": "2. Information & Data Literacy", "desc": "Searching effectively, fact-checking sources, spotting misinformation, and organizing structured data."},
            {"name": "3. Communication & Collaboration", "desc": "Using email, messaging, video conferencing, and cloud workspaces with digital etiquette."},
            {"name": "4. Digital Content Creation", "desc": "Authoring documents, editing media, building web tools, understanding copyright/licensing, and basic coding."},
            {"name": "5. Digital Safety & Cybersecurity Literacy", "desc": "Protecting devices from malware, managing credentials, safeguarding privacy, and digital well-being."},
            {"name": "6. Digital Problem-Solving", "desc": "Troubleshooting technical issues, identifying skill gaps, and applying digital tools creatively."},
            {"name": "7. Career & Financial Digital Literacy", "desc": "Using workplace software, digital banking, mobile money, e-commerce, and e-government portals."}
          ]
        },
        {
          "title": "2. Global Digital Economy Indexes",
          "items": [
            {"name": "ICT Development Index (IDI — ITU)", "desc": "Tracks universal and meaningful internet connectivity across countries using 10 core indicators."},
            {"name": "Digital Economy & Society Index (DESI — EU)", "desc": "Measures digital skills, broadband infrastructure, business tech adoption, and digital public services."},
            {"name": "Network Readiness Index (NRI — Portulans)", "desc": "Evaluates how nations leverage technology across Technology, People, Governance, and Impact."},
            {"name": "E-Government Development Index (EGDI — UN)", "desc": "Tracks online public service delivery, telecom infrastructure, and national human capital."},
            {"name": "GDI & DEI Global Benchmarks", "desc": "Global Digitalization Index (42 indicators on cloud/green energy) and Digital Economy Index (86 maturity indicators)."}
          ]
        },
        {
          "title": "3. AI Literacy (5 Pillars — OECD / UNESCO)",
          "items": [
            {"name": "1. Conceptual & Technical AI Literacy", "desc": "Understanding how ML trains on data and why AI outputs are probabilistic rather than conscious."},
            {"name": "2. Applied & Prompt Literacy", "desc": "Selecting the right AI tool, writing clear prompts, iterating outputs, and integrating AI into workflows."},
            {"name": "3. Critical Evaluation Literacy", "desc": "Fact-checking outputs to catch hallucinations, detecting deepfakes, and auditing algorithmic recommendations."},
            {"name": "4. Ethical & Governance Literacy", "desc": "Identifying bias, respecting IP/copyright, protecting sensitive data, and complying with AI regulation."},
            {"name": "5. Human-Centered & Design Literacy", "desc": "Maintaining human agency over automated decisions and accounting for AI's energy/water footprint."}
          ]
        },
        {
          "title": "4. Five Digital Value Creation Levers (Madhav Dhakal Framework)",
          "items": [
            {"name": "1. Operational Efficiency & Cost Reduction", "desc": "RPA/AI workflow automation, IoT predictive maintenance, supply-chain optimization, and Cloud CapEx-to-OpEx elasticity. Metrics: cost/transaction, operating margin, downtime %."},
            {"name": "2. New Business & Revenue Models", "desc": "XaaS/subscriptions, data monetization, multi-sided digital marketplaces, and freemium tiers. Metrics: ARR, take rate, ARPU."},
            {"name": "3. Customer Reach & Retention", "desc": "24/7 global e-commerce access, AI hyper-personalization, and omnichannel self-service. Metrics: CAC, LTV, churn."},
            {"name": "4. Faster Innovation & Decision Making", "desc": "Digital twins, agile/AI rapid prototyping, and real-time financial/fraud analytics. Metrics: time-to-market, ROIC."},
            {"name": "5. Macro & AgTech National Value", "desc": "Mobile financial inclusion, e-government efficiency, precision agriculture (IoT/drones/satellite), and remote talent productivity."}
          ]
        }
      ]
    },
    {
      "id": "frontier_2050",
      "label": "Quantum, PQC & 2050 Economy",
      "groups": [
        {
          "title": "1. The AI Advancement Spectrum (ANI → AGI → ASI)",
          "items": [
            {"name": "Artificial Narrow Intelligence (ANI)", "desc": "Current reality: domain-specialized systems including frontier LLMs, coding/reasoning agents, and multimodal models."},
            {"name": "Artificial General Intelligence (AGI)", "desc": "Active frontier: human-level cognitive flexibility across domains, driven by Agentic AI workflows and Test-Time Compute."},
            {"name": "Artificial Superintelligence (ASI)", "desc": "Theoretical horizon: intellect vastly surpassing collective human performance via recursive self-improvement; requires strict AI alignment & control."}
          ]
        },
        {
          "title": "2. Quantum Technologies & Quantum-AI Convergence",
          "items": [
            {"name": "Superposition, Entanglement & QEC", "desc": "Qubits explore parallel states (superposition) and correlate instantaneously (entanglement); Quantum Error Correction (QEC) groups noisy physical qubits into stable logical qubits."},
            {"name": "Three Pillars of Quantum Tech", "desc": "1) Quantum Computing (optimization, chemistry), 2) Quantum Sensing (GPS-free navigation, medical imaging), 3) Quantum Networking & QKD (physics-based eavesdrop detection)."},
            {"name": "Quantum + AI Convergence", "desc": "AI optimizes qubit control pulses to cut error rates; quantum simulators generate molecular/materials datasets for AI discovery models."}
          ]
        },
        {
          "title": "3. Post-Quantum Cryptography (NIST PQC) & Cyber Defense",
          "items": [
            {"name": "Dual Threat: HNDL & Shor's Algorithm", "desc": "'Harvest Now, Decrypt Later' captures encrypted data today for future quantum decryption via Shor's Algorithm (breaking RSA/ECC), compounded by AI-accelerated cyberattacks."},
            {"name": "NIST Standards: FIPS 203, 204 & 205", "desc": "FIPS 203 (ML-KEM key encapsulation), FIPS 204 (ML-DSA lattice signatures), and FIPS 205 (SLH-DSA hash-based backup signatures)."},
            {"name": "Accelerated PQC Transition & Defense", "desc": "NIST/NSA/CISA roadmap deprecates <384-bit ECC immediately, disallows after Dec 2027, deprecates RSA/P-384+ after Dec 2028, and targets full transition by 2032. Core controls: Crypto-Agility, CBOM, Hybrid TLS."}
          ]
        },
        {
          "title": "4. Global Economy 2050+ Structural Shifts",
          "items": [
            {"name": "Multipolar Power Shift (E7 over G7)", "desc": "China, India, US, Indonesia, Vietnam, and emerging blocs lead growth amid friend-shoring and regionalized supply chains."},
            {"name": "Agentic AI & New Scarcities", "desc": "As AI pushes routine cognitive service costs toward zero, scarcity shifts to gigawatts of clean energy, compute clusters, critical minerals, and verified human trust."},
            {"name": "Future of Work, UBI/UBS & Longevity", "desc": "Shorter workweeks, Universal Basic Income/Services, Sovereign Wealth Funds, aging Silver Economy in East Asia/Europe, and youth dividends in South Asia & Africa."},
            {"name": "Circular, Natural Capital & Space Economy", "desc": "Doubled electricity demand, closed-loop critical mineral recycling, Natural Capital balance sheets, programmable CBDC/PQC finance, and orbital commercial markets."}
          ]
        }
      ]
    },
    {
      "id": "institutions",
      "label": "Global Institutions & Blocs",
      "groups": [
        {
          "title": "1. Core Financial, Monetary & Trade Institutions",
          "items": [
            {"name": "World Bank Group (IBRD, IDA, IFC, MIGA, ICSID)", "desc": "Development loans, interest-free grants for poorest nations, private-sector finance, political risk insurance, and dispute arbitration."},
            {"name": "International Monetary Fund (IMF)", "desc": "Global monetary surveillance, exchange rate stability, World Economic Outlook, and balance-of-payments crisis lending."},
            {"name": "WTO, BIS, FSB & FATF", "desc": "Global trade rules (WTO), central bank for central banks & Basel standards (BIS), systemic stability (FSB), and anti-money laundering (FATF)."}
          ]
        },
        {
          "title": "2. UN Agencies, MDBs & Economic Blocs",
          "items": [
            {"name": "OECD, WEF, IEA & OPEC", "desc": "Benchmark policy/tax data (OECD), Davos/Global Risks (WEF), energy security (IEA), and oil supply coordination (OPEC)."},
            {"name": "UNCTAD, UNDP, ILO, FAO, WIPO & ITU", "desc": "Trade/development, HDI, global labor, food prices/FAOSTAT, patents/IP, and global telecom/ICT benchmarks."},
            {"name": "ADB, AIIB, AfDB, IDB, EBRD, EIB & NDB", "desc": "Regional and multilateral development banks financing infrastructure, climate transition, and sovereign growth."},
            {"name": "G7, G20, BRICS+, EU/ECB, ASEAN & SAARC", "desc": "Major intergovernmental economic blocs coordinating macro policy, regional trade, and alternative payment systems."}
          ]
        }
      ]
    }
  ]
}

def main():
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(ATLAS, separators=(",", ":")))
    tmp.replace(OUT_PATH)
    total = sum(len(g["items"]) for t in ATLAS["tabs"] for g in t["groups"])
    print(f"SUCCESS: Built {OUT_PATH} with {len(ATLAS['tabs'])} encyclopedic modules and {total} detailed entries.")

if __name__ == "__main__":
    main()
