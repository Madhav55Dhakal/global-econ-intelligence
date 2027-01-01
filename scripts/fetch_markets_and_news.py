import json
import os
from datetime import datetime, timedelta, timezone
import feedparser
import requests
import yfinance as yf

OUT_MARKETS = "docs/data/markets_news.json"
NPT = timezone(timedelta(hours=5, minutes=45))

COMMODITIES = [
    {"symbol": "GC=F", "fallback": "GLD", "name": "Gold", "unit": "$/oz"},
    {"symbol": "SI=F", "fallback": "SLV", "name": "Silver", "unit": "$/oz"},
    {"symbol": "CL=F", "fallback": "USO", "name": "WTI Crude Oil", "unit": "$/bbl"},
    {"symbol": "BZ=F", "fallback": "BNO", "name": "Brent Crude Oil", "unit": "$/bbl"},
    {"symbol": "RB=F", "fallback": "UGA", "name": "Petrol / Gasoline", "unit": "$/gal"},
    {"symbol": "HO=F", "fallback": "DBE", "name": "Diesel / Heating Oil", "unit": "$/gal"}
]

CRYPTO = [
    {"symbol": "BTC-USD", "name": "Bitcoin (BTC)", "unit": "$"},
    {"symbol": "ETH-USD", "name": "Ethereum (ETH)", "unit": "$"},
    {"symbol": "SOL-USD", "name": "Solana (SOL)", "unit": "$"},
    {"symbol": "BNB-USD", "name": "BNB", "unit": "$"},
    {"symbol": "XRP-USD", "name": "XRP", "unit": "$"}
]

INDICES = [
    {"symbol": "^NSEI", "name": "NIFTY 50 (India)", "country": "India"},
    {"symbol": "^BSESN", "name": "BSE SENSEX (India)", "country": "India"},
    {"symbol": "^GSPC", "name": "S&P 500", "country": "United States"},
    {"symbol": "^IXIC", "name": "NASDAQ Composite", "country": "United States"},
    {"symbol": "^DJI", "name": "Dow Jones", "country": "United States"},
    {"symbol": "^FTSE", "name": "FTSE 100", "country": "United Kingdom"},
    {"symbol": "^GDAXI", "name": "DAX", "country": "Germany"},
    {"symbol": "^N225", "name": "Nikkei 225", "country": "Japan"},
    {"symbol": "^HSI", "name": "Hang Seng", "country": "Hong Kong"},
    {"symbol": "000001.SS", "name": "Shanghai Composite", "country": "China"},
    {"symbol": "^KS11", "name": "KOSPI", "country": "South Korea"},
    {"symbol": "^AXJO", "name": "ASX 200", "country": "Australia"}
]

CENTRAL_BANKS = [
    {"country": "Nepal", "bank": "Nepal Rastra Bank (NRB)", "rate": "5.00%", "label": "Policy Rate"},
    {"country": "India", "bank": "Reserve Bank of India (RBI)", "rate": "6.50%", "label": "Repo Rate"},
    {"country": "United States", "bank": "Federal Reserve (Fed)", "rate": "4.25%-4.50%", "label": "Fed Funds Target"},
    {"country": "Euro Area", "bank": "European Central Bank (ECB)", "rate": "3.00%", "label": "Deposit Facility"},
    {"country": "United Kingdom", "bank": "Bank of England (BoE)", "rate": "4.75%", "label": "Bank Rate"},
    {"country": "Japan", "bank": "Bank of Japan (BoJ)", "rate": "0.25%", "label": "Policy Rate"},
    {"country": "China", "bank": "People's Bank of China (PBoC)", "rate": "3.10%", "label": "1Y LPR"},
    {"country": "Australia", "bank": "Reserve Bank of Australia (RBA)", "rate": "4.35%", "label": "Cash Rate"}
]

NEWS_FEEDS = {
    "Global Economy": "https://news.google.com/rss/search?q=global+economy+IMF+central+bank+debt+inflation&hl=en-US&gl=US&ceid=US:en",
    "AI & Digital Economy Value": "https://news.google.com/rss/search?q=AI+digital+transformation+economic+value+productivity&hl=en-US&gl=US&ceid=US:en",
    "AI & Digital Agriculture": "https://news.google.com/rss/search?q=AI+digital+agriculture+AgTech+precision+farming&hl=en-US&gl=US&ceid=US:en",
    "Geopolitics & Trade": "https://news.google.com/rss/search?q=geopolitics+global+trade+tariffs+energy&hl=en-US&gl=US&ceid=US:en",
    "Chips & Quantum": "https://news.google.com/rss/search?q=semiconductor+AI+chips+quantum+computing&hl=en-US&gl=US&ceid=US:en"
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

def fetch_nepse():
    """Attempts live NEPSE index fetch from public mirror; falls back cleanly if blocked."""
    headers = {"User-Agent": "Mozilla/5.0"}
    for url in ["https://nepalstock.onrender.com/index", "https://merolagani.com/LatestMarket.aspx"]:
        try:
            r = requests.get(url, headers=headers, timeout=8)
            if r.status_code == 200 and "application/json" in r.headers.get("content-type", ""):
                data = r.json()
                if isinstance(data, list) and len(data) > 0:
                    rec = data[0]
                    val = float(rec.get("currentValue", rec.get("close", 0)))
                    pct = float(rec.get("perChange", 0))
                    if val > 0:
                        return {"symbol": "NEPSE", "name": "NEPSE Index (Nepal)", "country": "Nepal", "price": round(val, 2), "pct_change": round(pct, 2)}
        except Exception:
            continue
    return {"symbol": "NEPSE", "name": "NEPSE Index (Nepal)", "country": "Nepal", "price": "Live at nepalstock.com", "pct_change": 0.0}

def fetch_news():
    alerts = []
    headers = {"User-Agent": "Mozilla/5.0"}
    for topic, url in NEWS_FEEDS.items():
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            feed = feedparser.parse(resp.text)
            for entry in feed.entries[:6]:
                alerts.append({
                    "topic": topic,
                    "title": entry.get("title", ""),
                    "link": entry.get("link", ""),
                    "source": entry.get("source", {}).get("title", "Global Wire") if isinstance(entry.get("source"), dict) else "Global Wire"
                })
        except Exception:
            continue
    return alerts

def main():
    os.makedirs(os.path.dirname(OUT_MARKETS), exist_ok=True)
    commodities = [q for q in (fetch_quote(c) for c in COMMODITIES) if q]
    crypto = [q for q in (fetch_quote(c) for c in CRYPTO) if q]
    indices = [fetch_nepse()] + [q for q in (fetch_quote(i) for i in INDICES) if q]
    news = fetch_news()

    payload = {
        "updated_npt": datetime.now(NPT).strftime("%Y-%m-%d %H:%M NPT (Kathmandu)"),
        "commodities": commodities,
        "crypto": crypto,
        "indices": indices,
        "central_banks": CENTRAL_BANKS,
        "news": news
    }
    with open(OUT_MARKETS, "w") as f:
        json.dump(payload, f, separators=(",", ":"))
    print(f"SUCCESS: Saved {len(commodities)} commodities, {len(crypto)} cryptos, {len(indices)} indices (incl. NEPSE & India), and {len(news)} news alerts.")

if __name__ == "__main__":
    main()
