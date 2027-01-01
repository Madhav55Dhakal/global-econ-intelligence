import json
import os

OUT_PATH = "docs/data/knowledge_atlas.json"

ATLAS = {
  "tabs": [
    {
      "id": "economics_branches",
      "label": "All Branches of Economics",
      "accent": "emerald",
      "groups": [
        {
          "title": "1. Core & Methodological Branches",
          "items": [
            {"name": "Microeconomics", "desc": "Individual consumers, firms, and specific market pricing."},
            {"name": "Macroeconomics", "desc": "National economies, GDP, inflation, and aggregate growth."},
            {"name": "Econometrics", "desc": "Statistical and mathematical modeling of economic data."},
            {"name": "Mathematical Economics", "desc": "Application of pure mathematical proofs to economic theory."},
            {"name": "Experimental Economics", "desc": "Controlled laboratory and field experiments testing economic behavior."},
            {"name": "Computational Economics", "desc": "Computer simulations and agent-based modeling of complex economies."},
            {"name": "Positive Economics", "desc": "Objective, fact-based economic analysis."},
            {"name": "Normative Economics", "desc": "Value-based economic policy prescriptions."}
          ]
        },
        {
          "title": "2. Behavioral, Institutional & Historical Branches",
          "items": [
            {"name": "Behavioral Economics", "desc": "Psychological and cognitive effects on decision-making."},
            {"name": "Neuroeconomics", "desc": "Brain activity and biological mechanisms behind economic choices."},
            {"name": "Institutional Economics", "desc": "Role of social norms, rules, and organizations in shaping economies."},
            {"name": "New Institutional Economics", "desc": "Transaction costs, property rights, and contract theory."},
            {"name": "Evolutionary Economics", "desc": "How economies transform over time through innovation and adaptation."},
            {"name": "Economic History", "desc": "Historical analysis of past economies, crises, and industrialization."},
            {"name": "History of Economic Thought", "desc": "Evolution of economic ideas, schools, and theorists over centuries."},
            {"name": "Comparative Economic Systems", "desc": "Capitalism, socialism, mixed economies, and transition economies."}
          ]
        },
        {
          "title": "3. Markets, Business & Finance",
          "items": [
            {"name": "Financial Economics", "desc": "Asset pricing, capital markets, and risk management."},
            {"name": "Monetary Economics", "desc": "Money supply, central banking, interest rates, and inflation."},
            {"name": "Industrial Organization", "desc": "Market structures, monopolies, oligopolies, and antitrust policy."},
            {"name": "Managerial Economics", "desc": "Application of economic theory to business management decisions."},
            {"name": "Business Economics", "desc": "Corporate strategy, forecasting, and industry dynamics."},
            {"name": "Information Economics", "desc": "How asymmetric information, signaling, and screening affect markets."},
            {"name": "Game Theory", "desc": "Strategic interaction and decision-making among rational agents."},
            {"name": "Auction Theory", "desc": "Design and bidding behavior in various auction formats."},
            {"name": "Market Design", "desc": "Engineering rules and platforms to improve market efficiency."}
          ]
        },
        {
          "title": "4. Public Policy, Law & Welfare",
          "items": [
            {"name": "Public Economics (Public Finance)", "desc": "Taxation, government budgets, and public goods."},
            {"name": "Welfare Economics", "desc": "Social well-being, income distribution, and resource allocation efficiency."},
            {"name": "Law and Economics", "desc": "Economic analysis of legal rules, property, torts, and crime."},
            {"name": "Political Economy", "desc": "Interaction between politics, government institutions, and economic outcomes."},
            {"name": "Public Choice Theory", "desc": "Application of economic principles to political voting and bureaucracy."},
            {"name": "Defense & Peace Economics", "desc": "Military spending, conflict costs, and security policy."}
          ]
        },
        {
          "title": "5. Human Capital, Labor & Social Branches",
          "items": [
            {"name": "Labor Economics", "desc": "Wages, employment, labor unions, and workforce supply/demand."},
            {"name": "Demographic Economics", "desc": "Population growth, aging, migration, and fertility impacts."},
            {"name": "Health Economics", "desc": "Healthcare systems, insurance markets, and medical resource allocation."},
            {"name": "Education Economics", "desc": "Returns on schooling, education funding, and human capital investment."},
            {"name": "Family / Household Economics", "desc": "Marriage, fertility, intra-household allocation, and unpaid labor."},
            {"name": "Cultural Economics", "desc": "Arts, heritage, media industries, and cultural impact on economic behavior."},
            {"name": "Sports Economics", "desc": "Labor markets, pricing, and competitive balance in professional sports."}
          ]
        },
        {
          "title": "6. Global, Spatial & Sector-Specific Branches",
          "items": [
            {"name": "International Economics", "desc": "Cross-border trade and global financial flows."},
            {"name": "International Trade", "desc": "Tariffs, trade agreements, comparative advantage, and supply chains."},
            {"name": "International Finance", "desc": "Exchange rates, balance of payments, and global currency crises."},
            {"name": "Development Economics", "desc": "Economic growth, poverty reduction, and structural change in developing nations."},
            {"name": "Urban Economics", "desc": "Cities, housing markets, commuting, and urban sprawl."},
            {"name": "Regional Economics", "desc": "Spatial distribution of economic activity across geographic regions."},
            {"name": "Real Estate Economics", "desc": "Property valuation, housing cycles, and land-use regulation."},
            {"name": "Environmental Economics", "desc": "Pollution control, carbon pricing, and environmental policy impacts."},
            {"name": "Ecological Economics", "desc": "Economy as a subsystem of Earth's finite ecosystem and sustainability."},
            {"name": "Natural Resource Economics", "desc": "Extraction and management of energy, fisheries, forests, and minerals."},
            {"name": "Energy Economics", "desc": "Oil, gas, electricity markets, and renewable energy transitions."},
            {"name": "Agricultural Economics", "desc": "Farming, food supply chains, commodity markets, and rural policy."},
            {"name": "Transport Economics", "desc": "Infrastructure, transit pricing, logistics, and congestion management."},
            {"name": "Tourism Economics", "desc": "Travel demand, hospitality industries, and destination economic impacts."}
          ]
        },
        {
          "title": "7. Heterodox & Alternative Schools of Thought",
          "items": [
            {"name": "Marxian Economics", "desc": "Labor theory of value, class struggle, and critiques of capitalism."},
            {"name": "Austrian Economics", "desc": "Methodological individualism, spontaneous order, and business cycle theory."},
            {"name": "Post-Keynesian Economics", "desc": "Effective demand, fundamental uncertainty, and endogenous money."},
            {"name": "Feminist Economics", "desc": "Gender inequality, care work, and critiques of traditional GDP metrics."},
            {"name": "Complexity Economics", "desc": "Non-equilibrium dynamics, networks, and emergent economic phenomena."}
          ]
        }
      ]
    },
    {
      "id": "digital_ai",
      "label": "Digital & AI Economics",
      "accent": "cyan",
      "groups": [
        {
          "title": "1. Core Digital & AI Economics",
          "items": [
            {"name": "Digital Economics", "desc": "How digitization reduces search, replication, transportation, tracking, and verification costs to near-zero."},
            {"name": "AI Economics", "desc": "Impact of machine learning and generative AI on productivity, automation, GDP growth, and labor markets."},
            {"name": "Algorithmic Economics", "desc": "How automated pricing, recommendation engines, and autonomous trading algorithms shape market competition."},
            {"name": "Data Economics", "desc": "Valuation, ownership, privacy, monetization, and market exchange of big data as an economic asset."},
            {"name": "Platform Economics", "desc": "Multi-sided markets (app stores, ride-sharing, marketplaces), network effects, and winner-take-all dynamics."},
            {"name": "Attention Economics", "desc": "Treating human attention as a scarce commodity monetized by digital media, social networks, and ad tech."},
            {"name": "Computational Economics", "desc": "Using high-power computing, machine learning, and agent-based simulations to model complex economic systems."}
          ]
        },
        {
          "title": "2. Digital Transformation & Technology Adoption",
          "items": [
            {"name": "Economics of Digital Transformation", "desc": "Cost-benefit analysis, organizational restructuring, and ROI of upgrading legacy business models to cloud/digital workflows."},
            {"name": "Technology Adoption & Diffusion Economics", "desc": "How, why, and at what speed individuals, firms, and countries adopt new technologies (S-curves, early adopters vs. laggards)."},
            {"name": "AI Adoption Economics", "desc": "Barriers, capital investment, workforce upskilling, and productivity lag ('productivity J-curve') when integrating AI."},
            {"name": "Economics of Innovation & R&D", "desc": "Patent systems, intellectual property, venture capital, and technological spillovers."},
            {"name": "Digital Divide Economics", "desc": "Economic inequality caused by uneven access to high-speed internet, computing devices, and digital literacy."}
          ]
        },
        {
          "title": "3. Digital Finance, Crypto & Web3",
          "items": [
            {"name": "FinTech Economics", "desc": "Disruption of traditional banking through mobile payments, robo-advisors, peer-to-peer lending, and neobanks."},
            {"name": "Cryptoeconomics", "desc": "Designing decentralized incentive mechanisms using cryptography and game theory to secure blockchain networks."},
            {"name": "Tokenomics", "desc": "Supply, demand, distribution, utility, and governance models of digital tokens and cryptocurrencies."},
            {"name": "DeFi (Decentralized Finance) Economics", "desc": "Automated market makers (AMMs), liquidity pools, yield farming, and lending without intermediaries."},
            {"name": "CBDC (Central Bank Digital Currency) Economics", "desc": "Monetary policy, banking stability, and privacy implications of state-backed digital currencies."}
          ]
        },
        {
          "title": "4. Sector-Specific Digital Economies",
          "items": [
            {"name": "Digital Agriculture (AgTech Economics)", "desc": "Precision farming, IoT soil sensors, drone monitoring, AI crop yield forecasting, and smart supply chains."},
            {"name": "E-Commerce & Digital Retail Economics", "desc": "Online marketplaces, dynamic pricing, last-mile logistics, and direct-to-consumer (D2C) models."},
            {"name": "Digital Health Economics", "desc": "Telemedicine, wearable health data, AI diagnostics, and electronic health record efficiency."},
            {"name": "EdTech & Digital Education Economics", "desc": "MOOCs, AI tutoring, and cost scalability in remote learning."},
            {"name": "Smart City & Digital Urban Economics", "desc": "IoT traffic management, smart grids, digital twins of cities, and urban data infrastructure."},
            {"name": "Digital Energy & Smart Grid Economics", "desc": "Automated energy trading, AI load balancing, and decentralized renewable microgrids."},
            {"name": "Green Digital Economics (Twin Transition)", "desc": "Balancing the energy/water footprint of AI data centers against digital tools that optimize carbon reduction."}
          ]
        },
        {
          "title": "5. Digital Labor, Creators & Virtual Markets",
          "items": [
            {"name": "Gig Economy Economics", "desc": "On-demand labor markets, independent contractors, algorithmic management, and flexible work platforms."},
            {"name": "Creator Economy Economics", "desc": "Monetization of independent digital content, subscriptions, patronage, and influencer marketing."},
            {"name": "Remote & Hybrid Work Economics", "desc": "Impact of telework on commercial real estate, urban migration, worker productivity, and global talent pools."},
            {"name": "Virtual & Metaverse Economics", "desc": "Digital real estate, in-game currencies, virtual goods, NFTs, and digital ownership rights."},
            {"name": "Sharing Economy Economics", "desc": "Peer-to-peer asset utilization (short-term rentals, car sharing) reducing idle capacity."}
          ]
        },
        {
          "title": "6. Digital Governance, Security & Regulation",
          "items": [
            {"name": "Digital Antitrust & Competition Economics", "desc": "Regulating Big Tech monopolies, self-preferencing, data hoarding, and killer acquisitions."},
            {"name": "Cybersecurity Economics", "desc": "Financial incentives behind cybercrime, ransomware markets, data breach costs, and optimal security investment."},
            {"name": "Digital Taxation Economics", "desc": "Taxing borderless digital services, cross-border data flows, and multinational tech giants."},
            {"name": "Economics of Privacy", "desc": "Trade-offs between consumer data protection (GDPR), targeted advertising efficiency, and personalization."},
            {"name": "Digital Trade Economics", "desc": "Cross-border e-commerce, digital tariffs, data localization laws, and global software/cloud exports."}
          ]
        }
      ]
    },
    {
      "id": "agtech_value",
      "label": "AgTech & Bioeconomy Value",
      "accent": "amber",
      "groups": [
        {
          "title": "1. Digital & AI Value Creation (AgTech & Data)",
          "items": [
            {"name": "Precision Input Optimization", "desc": "AI decision-support, variable-rate application, and smart irrigation cutting fertilizer, pesticide, and water costs while boosting yields."},
            {"name": "Farm Data Monetization & Data Co-ops", "desc": "Pooling agronomic, soil, and yield data into farmer-owned cooperatives to negotiate input pricing or sell insights."},
            {"name": "Autonomous Robotics & Labor Augmentation", "desc": "Deploying autonomous weeding robots (UV-C light systems like Saga Robotics Thorvald) and harvest-assist carriers."},
            {"name": "AI Predictive Analytics & Risk Reduction", "desc": "Localized AI advisory platforms, virtual weather stations, and satellite disease forecasting to prevent crop loss."},
            {"name": "Digital Twins of Farms", "desc": "Virtual simulations of fields and livestock operations to test planting, irrigation, and climate scenarios."}
          ]
        },
        {
          "title": "2. Natural Capital & Regenerative Value Streams",
          "items": [
            {"name": "Agricultural Carbon Markets & Insets", "desc": "Monetizing soil carbon sequestration via MRV tools with per-acre incentives for no-till and cover cropping."},
            {"name": "Biodiversity & Ecosystem Service Credits", "desc": "Generating revenue from pollinator habitat restoration, watershed protection, and soil health improvements."},
            {"name": "Regenerative Price Premiums & Co-Investment", "desc": "Partnering with food brands, banks, and certifiers paying premiums or sharing transition costs for sustainable crops."},
            {"name": "Biochar & Soil Asset Appreciation", "desc": "Converting organic matter into biochar via pyrolysis to lock carbon, improve drought resilience, and raise farmland value."}
          ]
        },
        {
          "title": "3. Circular Bioeconomy & Waste-to-Value",
          "items": [
            {"name": "Agricultural Side-Stream Valorization", "desc": "Using AI platforms to extract bioactive compounds, prebiotics, and cosmetic ingredients from crop scraps and food waste."},
            {"name": "On-Farm Bioenergy & Biogas", "desc": "Turning livestock manure and crop residues into renewable natural gas (RNG), electricity, and SAF feedstocks."},
            {"name": "Nutrient Recovery & Bio-Fertilizers", "desc": "Producing circular fertilizers from recycled organic waste and microbial solutions to replace synthetic agrochemicals."}
          ]
        },
        {
          "title": "4. Biotechnology, Genetics & Controlled Environments",
          "items": [
            {"name": "Next-Gen Seed & Trait Activation", "desc": "Non-GMO light-signaling platforms (BioLumic xTraits) and CRISPR gene editing for drought tolerance and higher nutrients."},
            {"name": "Controlled Environment Agriculture (CEA)", "desc": "Year-round, hyper-local supply chains via vertical farms, automated greenhouses, and hydroponics."},
            {"name": "Alternative Proteins & Cellular Agriculture", "desc": "Precision-fermented dairy proteins, plant-based isolates, and cultivated meat ingredients."}
          ]
        },
        {
          "title": "5. Supply Chain Disintermediation & Traceability",
          "items": [
            {"name": "D2C & B2B Digital Marketplaces", "desc": "Bypassing middlemen via online farm-to-table platforms and regional institutional food hubs for higher margins."},
            {"name": "Blockchain & IoT Provenance", "desc": "Verifiable farm-to-fork traceability for organic, fair-trade, or low-carbon export markets."},
            {"name": "On-Farm Micro-Processing", "desc": "Milling heritage grains, pressing specialty oils, or packaging ready-to-eat products on-site."}
          ]
        },
        {
          "title": "6. New Agri-Finance, Risk & Tokenization Models",
          "items": [
            {"name": "Parametric & Index-Based Crop Insurance", "desc": "Satellite weather data and smart contracts triggering instant payouts when drought or flood thresholds are crossed."},
            {"name": "Real-World Asset (RWA) Tokenization", "desc": "Fractionalizing farmland, timberland, or harvest yields on blockchain to attract global capital."},
            {"name": "Outcome-Based & Green Financing", "desc": "Lower-interest loans tied to verified sustainability KPIs, water reductions, or precision tech adoption."}
          ]
        },
        {
          "title": "7. Experiential & Multifunctional Land Use",
          "items": [
            {"name": "Agritourism & Educational Experiences", "desc": "High-margin service revenue via farm stays, culinary events, u-pick operations, and wellness retreats."},
            {"name": "Agrivoltaics (Dual-Use Solar Farming)", "desc": "Co-locating solar panels above shade-tolerant crops or pastures for dual electricity and farm income."}
          ]
        }
      ]
    },
    {
      "id": "indicators_guide",
      "label": "Indicators & AI Readiness",
      "accent": "violet",
      "groups": [
        {
          "title": "1. Core Macroeconomic Output & Income Indicators",
          "items": [
            {"name": "GDP (Gross Domestic Product)", "desc": "Total monetary value of all finished goods and services produced within a country's borders."},
            {"name": "Real GDP vs. Nominal GDP", "desc": "Output adjusted for inflation (Real) versus measured at current market prices (Nominal)."},
            {"name": "GDP Per Capita & PPP", "desc": "GDP divided by population, and Purchasing Power Parity (PPP) adjusted for living-standard comparisons."},
            {"name": "GNI / GNP & GNI Per Capita", "desc": "Total income earned by residents and businesses including abroad, used to classify low-, middle-, and high-income economies."},
            {"name": "Digital GDP", "desc": "Percentage of national economic output generated directly by digital infrastructure, e-commerce, software, and AI."}
          ]
        },
        {
          "title": "2. Financial, Stock & Money Market Indicators",
          "items": [
            {"name": "Stock Market Capitalization", "desc": "Total market value of all publicly traded companies on a nation's exchanges (NYSE, NASDAQ, etc.)."},
            {"name": "Market Cap-to-GDP Ratio (Buffett Indicator)", "desc": "Measures whether a country's stock market is overvalued or undervalued relative to economic output."},
            {"name": "Benchmark Equity Indices", "desc": "Key market health gauges including S&P 500, Dow Jones, FTSE 100, DAX, NIFTY 50, and Nikkei 225."},
            {"name": "AI Concentration Share", "desc": "Percentage of total stock market value or index gains driven by AI and semiconductor firms (~50% of US market value)."},
            {"name": "Money Market Liquidity & Supply (M1, M2, M3)", "desc": "T-bills, commercial paper, SOFR, central bank policy rates, and total circulating money supply."},
            {"name": "FDI & Venture Capital Inflows", "desc": "Cross-border capital invested into local startups, data centers, and AI infrastructure."}
          ]
        },
        {
          "title": "3. Connectivity & Infrastructure Penetration Metrics",
          "items": [
            {"name": "Internet & Smartphone Penetration", "desc": "Percentage of population actively using the internet and owning internet-capable smartphones."},
            {"name": "Broadband & 5G Penetration", "desc": "Households/individuals with high-speed fiber broadband or 5G coverage required for cloud and AI."},
            {"name": "Data Center & Compute Capacity", "desc": "Total megawatts (MW) of data center power and high-performance GPU clusters hosted domestically."},
            {"name": "Data Affordability Index", "desc": "Cost of 1GB or 5GB of mobile data expressed as a percentage of average monthly income."}
          ]
        },
        {
          "title": "4. Multi-Dimensional Literacy & Human Capital",
          "items": [
            {"name": "Basic Literacy Rate", "desc": "Percentage of people aged 15+ who can read and write a simple statement."},
            {"name": "Digital & AI Literacy Rates", "desc": "Ability to safely use digital platforms and critically prompt, evaluate, and verify AI-generated content."},
            {"name": "Financial & Data Literacy", "desc": "Understanding budgeting, investing, inflation, and interpreting data charts and analytics."},
            {"name": "Media & Information Literacy (MILE)", "desc": "Ability to verify news credibility and detect deepfakes or algorithmic misinformation (OECD PISA domain)."}
          ]
        },
        {
          "title": "5. Global Digital & AI Readiness Indices",
          "items": [
            {"name": "Government AI Readiness Index (Oxford Insights)", "desc": "Ranks 196 countries across 67 indicators on how effectively governments deploy AI for public benefit."},
            {"name": "Stanford HAI AI Index", "desc": "Tracks global frontier AI models, private AI investment, compute centers, and occupation-level impacts."},
            {"name": "BCG AI Maturity Matrix", "desc": "Evaluates 75+ economies across Ambition, Skills, Policy, Investment, Research, and Ecosystem."},
            {"name": "Network Readiness (NRI), IDI (ITU), DESI & EGDI (UN)", "desc": "Global benchmarks for ICT infrastructure, digital public services, and e-government capacity."}
          ]
        },
        {
          "title": "6. Emerging AI Adoption & Labor Metrics",
          "items": [
            {"name": "Enterprise & Population GenAI Adoption", "desc": "Share of businesses (~88% in leading economies) and working-age adults actively using AI tools."},
            {"name": "AI Occupational Exposure Index", "desc": "Percentage of a country's workforce whose job tasks can be augmented or automated by AI."},
            {"name": "Digital Payment & FinTech Adoption", "desc": "Percentage of adults making or receiving cashless digital or mobile money transactions."}
          ]
        }
      ]
    },
    {
      "id": "global_institutions",
      "label": "Global Institutions & Blocs",
      "accent": "rose",
      "groups": [
        {
          "title": "1. Core Global Financial, Monetary & Trade Institutions",
          "items": [
            {"name": "World Bank Group (WBG)", "desc": "IBRD (middle-income loans), IDA (poorest nations grants/credits), IFC (private sector), MIGA (risk insurance), ICSID (arbitration)."},
            {"name": "International Monetary Fund (IMF)", "desc": "Monitors the global monetary system, exchange rates, surveillance, and balance-of-payments crisis lending."},
            {"name": "World Trade Organization (WTO)", "desc": "Regulates international trade rules, lowers tariffs, and resolves trade disputes across 166 members."},
            {"name": "Bank for International Settlements (BIS)", "desc": "'Central bank for central banks,' fostering financial stability and hosting the Basel Committee."},
            {"name": "Financial Stability Board (FSB) & FATF", "desc": "Prevents systemic banking crises (FSB) and combats money laundering and illicit financial flows (FATF)."}
          ]
        },
        {
          "title": "2. Global Economic Policy & Research Organizations",
          "items": [
            {"name": "OECD", "desc": "Forum of 38 high-income market democracies producing benchmark economic data, tax frameworks, and policy standards."},
            {"name": "World Economic Forum (WEF)", "desc": "Public-private organization hosting Davos and publishing Global Competitiveness & Global Risks reports."},
            {"name": "World Customs Organization (WCO)", "desc": "Manages the Harmonized System (HS) tariff nomenclature classifying traded goods worldwide."},
            {"name": "IEA & OPEC", "desc": "Tracks global energy security & clean transitions (IEA) and coordinates petroleum supply (OPEC)."}
          ]
        },
        {
          "title": "3. United Nations Economic & Development Agencies",
          "items": [
            {"name": "UNCTAD & UNDP", "desc": "Supports developing nations in trade/investment (UNCTAD) and publishes the Human Development Index (UNDP)."},
            {"name": "ILO, FAO & IFAD", "desc": "Sets global labor standards (ILO), tracks food security/prices (FAO), and funds rural smallholder farmers (IFAD)."},
            {"name": "UNIDO, WIPO & ITU", "desc": "Promotes industrial development (UNIDO), administers global patents/IP (WIPO), and sets ICT/broadband standards (ITU)."},
            {"name": "UN Regional Economic Commissions", "desc": "UNECE (Europe), ESCAP (Asia-Pacific), ECLAC (Latin America), UNECA (Africa), and ESCWA (Western Asia)."}
          ]
        },
        {
          "title": "4. Regional & Multilateral Development Banks (MDBs)",
          "items": [
            {"name": "ADB & AIIB", "desc": "Asian Development Bank and Asian Infrastructure Investment Bank financing Asia-Pacific development and connectivity."},
            {"name": "AfDB, IDB & CAF", "desc": "African Development Bank, Inter-American Development Bank, and Development Bank of Latin America & Caribbean."},
            {"name": "EBRD & EIB", "desc": "European Bank for Reconstruction & Development and European Investment Bank (climate & infrastructure finance)."},
            {"name": "NDB (BRICS Bank) & IsDB", "desc": "New Development Bank for emerging markets and Islamic Development Bank (57 member countries)."}
          ]
        },
        {
          "title": "5. Major Economic Blocs, Summits & Forums",
          "items": [
            {"name": "G7 & G20", "desc": "Advanced economies bloc (G7) and premier forum representing ~85% of global GDP across 19 nations, EU, and African Union (G20)."},
            {"name": "BRICS+", "desc": "Expanded coalition of major emerging economies cooperating on trade, development finance, and payment systems."},
            {"name": "EU & ECB", "desc": "World's largest single market, with the European Central Bank managing Eurozone monetary policy."},
            {"name": "APEC, ASEAN, G24 & G77", "desc": "Pacific Rim (APEC), Southeast Asia (ASEAN), and developing-nation monetary/debt negotiation coalitions (G24/G77)."}
          ]
        }
      ]
    }
  ]
}

def main():
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w") as f:
        json.dump(ATLAS, f, separators=(",", ":"))
    total_items = sum(len(g["items"]) for t in ATLAS["tabs"] for g in t["groups"])
    print(f"SUCCESS: Built {OUT_PATH} with {len(ATLAS['tabs'])} pillars and {total_items} complete entries.")

if __name__ == "__main__":
    main()
