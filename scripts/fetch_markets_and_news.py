import json
import os
from datetime import datetime, timezone
import feedparser
import requests
import yfinance as yf

OUT_MARKETS = "docs/data/markets_news.json"

COMMODITIES = [
    {"symbol": "GC=F", "fallback": "GLD", "name": "Gold", "unit": "$/oz", "category": "Precious Metals"},
    {"symbol": "SI=F", "fallback": "SLV", "name": "Silver", "unit": "$/oz", "category": "Precious Metals"},
    {"symbol": "CL=F", "fallback": "USO", "name": "WTI Crude Oil", "unit": "$/bbl", "category": "Energy"},
    {"symbol": "BZ=F", "fallback": "BNO", "name": "Brent Crude Oil", "unit": "$/bbl", "category": "Energy"},
    {"symbol": "RB=F", "fallback": "UGA", "name": "Petrol / Gasoline (RBOB)", "unit": "$/gal", "category": "Fuel"},
    {"symbol": "HO=F", "fallback": "DBE", "name": "Diesel / Heating Oil (ULSD)", "unit": "$/gal", "category": "Fuel"},
    {"symbol": "NG=F", "fallback": "UNG", "name": "Natural Gas", "unit": "$/MMBtu", "category": "Energy"},
    {"symbol": "HG=F", "fallback": "CPER", "name": "Copper", "unit": "$/lb", "category": "Industrial Metals"}
]

INDICES = [
    {"symbol": "^GSPC", "name": "S&P 500", "country": "United States", "region": "Americas"},
    {"symbol": "^IXIC", "name": "NASDAQ Composite", "country": "United States", "region": "Americas"},
    {"symbol": "^DJI", "name": "Dow Jones", "country": "United States", "region": "Americas"},
    {"symbol": "^FTSE", "name": "FTSE 100", "country": "United Kingdom", "region": "Europe"},
    {"symbol": "^GDAXI", "name": "DAX", "country": "Germany", "region": "Europe"},
    {"symbol": "^FCHI", "name": "CAC 40", "country": "France", "region": "Europe"},
    {"symbol": "^N225", "name": "Nikkei 225", "country": "Japan", "region": "Asia-Pacific"},
    {"symbol": "^NSEI", "name": "NIFTY 50", "country": "India", "region": "Asia-Pacific"},
    {"symbol": "^HSI", "name": "Hang Seng", "country": "Hong Kong", "region": "Asia-Pacific"},
    {"symbol": "000001.SS", "name": "Shanghai Composite", "country": "China", "region": "Asia-Pacific"},
    {"symbol": "^KS11", "name": "KOSPI", "country": "South Korea", "region": "Asia-Pacific"},
    {"symbol": "^AXJO", "name": "ASX 200", "country": "Australia", "region": "Asia-Pacific"},
    {"symbol": "^BVSP", "name": "Bovespa", "country": "Brazil", "region": "Americas"}
]

NEWS_FEEDS = {
    "Global Economy": "https://news.google.com/rss/search?q=global+economy+IMF+central+bank+inflation&hl=en-US&gl=US&ceid=US:en",
    "Geopolitics & Trade": "https://news.google.com/rss/search?q=geopolitics+global+trade+tariffs+energy+crisis&hl=en-US&gl=US&ceid=US:en",
    "AI & AI Agents": "https://news.google.com/rss/search?q=artificial+intelligence+AI+agents+economy&hl=en-US&gl=US&ceid=US:en",
    "Chips & Semiconductors": "https://news.google.com/rss/search?q=semiconductor+AI+chips+TSMC+NVIDIA&hl=en-US&gl=US&ceid=US:en",
    "Quantum Computing": "https://news.google.com/rss/search?q=quantum+computing+breakthrough&hl=en-US&gl=US&ceid=US:en"
}

def fetch_quote(item):
    symbols = [item["symbol"]] + ([item["fallback"]] if item.get("fallback") else [])
    for idx, sym in enumerate(symbols):
        try:
            hist = yf.Ticker(sym).history(period="1mo")
            if hist is not None and not hist.empty:
                close = float(hist["Close"].iloc[-1])
                prev = float(hist["Close"].iloc[-2]) if len(hist) >= 2 else close
                chg = close - prev
                pct = (chg / prev * 100.0) if prev else 0.0
                res = dict(item)
                if idx == 1:
                    res["unit"] = "$ (ETF)"
                res["price"] = round(close, 2)
                res["change"] = round(chg, 2)
                res["pct_change"] = round(pct, 2)
                return res
        except Exception:
            continue
    return None

def fetch_news():
    alerts = []
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
    for topic, url in NEWS_FEEDS.items():
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            feed = feedparser.parse(resp.text)
            for entry in feed.entries[:6]:
                alerts.append({
                    "topic": topic,
                    "title": entry.get("title", ""),
                    "link": entry.get("link", ""),
                    "published": entry.get("published", ""),
                    "source": entry.get("source", {}).get("title", "Global Wire") if isinstance(entry.get("source"), dict) else "Global Wire"
                })
        except Exception:
            continue
    return alerts

def main():
    os.makedirs(os.path.dirname(OUT_MARKETS), exist_ok=True)
    commodities = [q for q in (fetch_quote(c) for c in COMMODITIES) if q]
    indices = [q for q in (fetch_quote(i) for i in INDICES) if q]
    news = fetch_news()
    payload = {
        "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "commodities": commodities,
        "indices": indices,
        "news": news
    }
    with open(OUT_MARKETS, "w") as f:
        json.dump(payload, f, separators=(",", ":"))
    print(f"SUCCESS: Saved {len(commodities)} commodities, {len(indices)} stock indices, and {len(news)} live news alerts.")

if __name__ == "__main__":
    main()
