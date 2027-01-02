"""Fetch daily market snapshots across Equities, Commodities, Forex, Bonds, Crypto, and AI/Quantum/Cyber tickers."""
import json
import math
import os
from datetime import datetime, timedelta, timezone
import feedparser
import requests
import yfinance as yf

OUT_MARKETS = "docs/data/markets_news.json"
OUT_PROVIDERS = "docs/data/provider_register.json"
NPT = timezone(timedelta(hours=5, minutes=45))

COMMODITIES = [
    {"symbol": "GC=F", "name": "Gold Futures", "unit": "$/oz", "cat": "Metals"},
    {"symbol": "SI=F", "name": "Silver Futures", "unit": "$/oz", "cat": "Metals"},
    {"symbol": "HG=F", "name": "Copper Futures", "unit": "$/lb", "cat": "Metals"},
    {"symbol": "CL=F", "name": "WTI Crude Oil", "unit": "$/bbl", "cat": "Energy"},
    {"symbol": "BZ=F", "name": "Brent Crude Oil", "unit": "$/bbl", "cat": "Energy"},
    {"symbol": "NG=F", "name": "Natural Gas", "unit": "$/MMBtu", "cat": "Energy"},
    {"symbol": "RB=F", "name": "RBOB Gasoline Futures", "unit": "$/gal", "cat": "Energy"},
    {"symbol": "HO=F", "name": "Heating Oil Futures", "unit": "$/gal", "cat": "Energy"},
    {"symbol": "ZW=F", "name": "Wheat Futures", "unit": "¢/bu", "cat": "Agriculture"},
    {"symbol": "ZC=F", "name": "Corn Futures", "unit": "¢/bu", "cat": "Agriculture"},
    {"symbol": "ZS=F", "name": "Soybeans Futures", "unit": "¢/bu", "cat": "Agriculture"},
    {"symbol": "KC=F", "name": "Coffee Futures", "unit": "¢/lb", "cat": "Agriculture"}
]

FOREX_BONDS = [
    {"symbol": "DX-Y.NYB", "name": "US Dollar Index (DXY)", "unit": "Index"},
    {"symbol": "EURUSD=X", "name": "EUR / USD", "unit": "Rate"},
    {"symbol": "GBPUSD=X", "name": "GBP / USD", "unit": "Rate"},
    {"symbol": "JPY=X", "name": "USD / JPY", "unit": "Rate"},
    {"symbol": "INR=X", "name": "USD / INR", "unit": "Rate"},
    {"symbol": "CNY=X", "name": "USD / CNY", "unit": "Rate"},
    {"symbol": "^TNX", "name": "US 10-Year Treasury Yield", "unit": "%"},
    {"symbol": "^TYX", "name": "US 30-Year Treasury Yield", "unit": "%"}
]

CRYPTO = [
    {"symbol": "BTC-USD", "name": "Bitcoin (BTC)", "unit": "$"},
    {"symbol": "ETH-USD", "name": "Ethereum (ETH)", "unit": "$"},
    {"symbol": "SOL-USD", "name": "Solana (SOL)", "unit": "$"},
    {"symbol": "BNB-USD", "name": "BNB", "unit": "$"},
    {"symbol": "XRP-USD", "name": "XRP", "unit": "$"}
]

FRONTIER_TECH = [
    {"symbol": "NVDA", "name": "NVIDIA (AI Compute)", "unit": "$"},
    {"symbol": "TSM", "name": "TSMC (Foundry)", "unit": "$"},
    {"symbol": "ASML", "name": "ASML (Lithography)", "unit": "$"},
    {"symbol": "IONQ", "name": "IonQ (Quantum)", "unit": "$"},
    {"symbol": "RGTI", "name": "Rigetti (Quantum)", "unit": "$"},
    {"symbol": "QBTS", "name": "D-Wave (Quantum)", "unit": "$"},
    {"symbol": "PANW", "name": "Palo Alto Networks (Cyber)", "unit": "$"},
    {"symbol": "CRWD", "name": "CrowdStrike (Cyber)", "unit": "$"}
]

INDICES = [
    {"symbol": "^NSEI", "name": "NIFTY 50", "country": "India"},
    {"symbol": "^BSESN", "name": "BSE SENSEX", "country": "India"},
    {"symbol": "^GSPC", "name": "S&P 500", "country": "United States"},
    {"symbol": "^IXIC", "name": "NASDAQ Composite", "country": "United States"},
    {"symbol": "^DJI", "name": "Dow Jones", "country": "United States"},
    {"symbol": "^FTSE", "name": "FTSE 100", "country": "United Kingdom"},
    {"symbol": "^GDAXI", "name": "DAX", "country": "Germany"},
    {"symbol": "^FCHI", "name": "CAC 40", "country": "France"},
    {"symbol": "^N225", "name": "Nikkei 225", "country": "Japan"},
    {"symbol": "^HSI", "name": "Hang Seng", "country": "Hong Kong"},
    {"symbol": "000001.SS", "name": "Shanghai Composite", "country": "China"},
    {"symbol": "^KS11", "name": "KOSPI", "country": "South Korea"},
    {"symbol": "^AXJO", "name": "ASX 200", "country": "Australia"},
    {"symbol": "^BVSP", "name": "Bovespa", "country": "Brazil"}
]

NEWS_FEEDS = {
    "Global Economy": "https://news.google.com/rss/search?q=global+economy+IMF+central+bank+debt+inflation&hl=en-US&gl=US&ceid=US:en",
    "AI & Digital Value": "https://news.google.com/rss/search?q=AI+digital+transformation+economic+value+productivity&hl=en-US&gl=US&ceid=US:en",
    "Digital Agriculture": "https://news.google.com/rss/search?q=AI+digital+agriculture+AgTech+precision+farming&hl=en-US&gl=US&ceid=US:en",
    "Quantum & Cyber PQC": "https://news.google.com/rss/search?q=quantum+computing+post-quantum+cryptography+NIST+cybersecurity&hl=en-US&gl=US&ceid=US:en",
    "Geopolitics & Chips": "https://news.google.com/rss/search?q=semiconductor+AI+chips+geopolitics+trade+tariffs&hl=en-US&gl=US&ceid=US:en"
}

PROVIDER_REGISTER = [
    {"provider": "World Bank Group", "dataset": "World Development Indicators (WDI & WLD)", "license": "CC BY 4.0", "status": "Integrated and verified", "frequency": "Annual", "url": "https://data.worldbank.org/"},
    {"provider": "Yahoo Finance (yfinance)", "dataset": "Equities, Futures, Forex, Yields, Crypto & Frontier Tech", "license": "Non-commercial / Research Prototype", "status": "Integrated (delayed daily snapshots)", "frequency": "6-hour sync", "url": "https://finance.yahoo.com/"},
    {"provider": "Nepal Stock Exchange (NEPSE)", "dataset": "NEPSE Benchmark Index", "license": "Official Exchange Reference", "status": "Reference-only link (no fabricated quote)", "frequency": "Daily", "url": "https://www.nepalstock.com/"},
    {"provider": "IMF / OECD / BIS / FAOSTAT", "dataset": "Forecasts, Policy Rates & Food Price Index", "license": "Official Institutional Portals", "status": "Directory linked (SDMX API expansion planned)", "frequency": "Periodic", "url": "https://data.imf.org/"},
    {"provider": "Google News RSS", "dataset": "Global Economics, AI, AgTech & Quantum Wire", "license": "Headline links to original publishers", "status": "Integrated and verified", "frequency": "6-hour sync", "url": "https://news.google.com/"}
]

def fetch_quote(item):
    try:
        series = yf.Ticker(item["symbol"]).history(period="1y", timeout=12)["Close"].dropna()
        points = [[d.date().isoformat(), float(v)] for d, v in series.items() if math.isfinite(v)]
        if len(points) >= 2 and points[-2][1] > 0:
            a, b = points[-2][1], points[-1][1]
            return dict(item, hist=points, price=b, change=b - a, pct_change=(b - a) * 100.0 / a,
                        asof=points[-1][0], provider="Yahoo Finance via yfinance")
    except Exception as error:
        print(item["symbol"], type(error).__name__)
    return None

def fetch_news():
    alerts, seen = [], set()
    headers = {"User-Agent": "Mozilla/5.0"}
    for topic, url in NEWS_FEEDS.items():
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            feed = feedparser.parse(resp.text)
            for entry in feed.entries[:6]:
                title = entry.get("title", "").strip()
                if not title or title in seen:
                    continue
                seen.add(title)
                alerts.append({
                    "topic": topic, "published": entry.get("published", ""),
                    "title": title, "link": entry.get("link", ""),
                    "source": entry.get("source", {}).get("title", "Global Wire") if isinstance(entry.get("source"), dict) else "Global Wire"
                })
        except Exception:
            continue
    return alerts


CONFLICT_FEEDS = {
    "Active Wars & Military Attacks": "https://news.google.com/rss/search?q=war+military+attack+missile+strike+conflict+economy&hl=en-US&gl=US&ceid=US:en",
    "Shipping & Chokepoint Shocks": "https://news.google.com/rss/search?q=Red+Sea+Hormuz+shipping+disruption+oil+supply+shock&hl=en-US&gl=US&ceid=US:en",
    "Sanctions & Trade Wars": "https://news.google.com/rss/search?q=sanctions+tariffs+trade+war+export+controls+semiconductors&hl=en-US&gl=US&ceid=US:en"
}

def fetch_conflicts():
    alerts, seen = [], set()
    headers = {"User-Agent": "Mozilla/5.0"}
    for channel, url in CONFLICT_FEEDS.items():
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            feed = feedparser.parse(resp.text)
            for entry in feed.entries[:6]:
                title = entry.get("title", "").strip()
                if not title or title in seen:
                    continue
                seen.add(title)
                tl = title.lower()
                impact = "Energy & Oil" if any(k in tl for k in ["oil", "gas", "hormuz", "energy", "pipeline"]) else "Shipping & Trade" if any(k in tl for k in ["ship", "red sea", "tariff", "sanction", "export"]) else "Sovereign & Safe-Haven Risk"
                alerts.append({
                    "channel": channel, "impact": impact,
                    "published": entry.get("published", ""),
                    "title": title, "link": entry.get("link", ""),
                    "source": entry.get("source", {}).get("title", "Global Wire") if isinstance(entry.get("source"), dict) else "Global Wire"
                })
        except Exception:
            continue
    return alerts

def main():
    os.makedirs(os.path.dirname(OUT_MARKETS), exist_ok=True)
    previous = json.loads(open(OUT_MARKETS).read()) if os.path.exists(OUT_MARKETS) else {}
    payload = {
        "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "updated_npt": datetime.now(NPT).strftime("%Y-%m-%d %H:%M NPT")
    }
    groups = [("commodities", COMMODITIES), ("indices", INDICES), ("forex_bonds", FOREX_BONDS),
              ("crypto", CRYPTO), ("frontier_tech", FRONTIER_TECH)]
    for key, items in groups:
        old = {q["symbol"]: q for q in previous.get(key, [])}
        payload[key] = []
        for item in items:
            quote = fetch_quote(item)
            last = old.get(item["symbol"])
            if last and (not quote or last.get("asof", "") > quote["asof"]):
                quote = dict(last, stale=True)
            if quote:
                payload[key].append(quote)
    news = fetch_news()
    for topic in NEWS_FEEDS:
        if not any(n["topic"] == topic for n in news):
            news.extend(dict(n, stale=True) for n in previous.get("news", []) if n["topic"] == topic)
    payload["news"] = news
    conflicts = fetch_conflicts()
    payload["geopolitics_conflicts"] = conflicts if conflicts else previous.get("geopolitics_conflicts", [])

    with open(OUT_MARKETS + ".tmp", "w") as f:
        json.dump(payload, f, allow_nan=False, separators=(",", ":"))
    os.replace(OUT_MARKETS + ".tmp", OUT_MARKETS)

    with open(OUT_PROVIDERS + ".tmp", "w") as f:
        json.dump({"updated_utc": payload["updated_utc"], "providers": PROVIDER_REGISTER}, f, indent=2)
    os.replace(OUT_PROVIDERS + ".tmp", OUT_PROVIDERS)
    print(f"SUCCESS: Saved {len(payload['commodities'])} commodities, {len(payload['indices'])} indices, {len(payload['forex_bonds'])} FX/bonds, {len(payload['crypto'])} cryptos, {len(payload['frontier_tech'])} frontier tech, and {len(news)} news.")

if __name__ == "__main__":
    main()
