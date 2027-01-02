"""Fetch daily market snapshots across Equities, Commodities, Forex, Bonds, Crypto, and AI/Quantum/Cyber tickers."""
import json
import math
import os
import hashlib
import tempfile
from pathlib import Path
from datetime import datetime, timedelta, timezone
import requests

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


def fetch_quote(item):
    import yfinance as yf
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
    import feedparser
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
    import feedparser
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

    registry_write()
    print(f"SUCCESS: Saved {len(payload['commodities'])} commodities, {len(payload['indices'])} indices, {len(payload['forex_bonds'])} FX/bonds, {len(payload['crypto'])} cryptos, {len(payload['frontier_tech'])} frontier tech, and {len(news)} news.")



# ==== GEI GLOBAL PROVIDER REGISTRY V1 ====

PROVIDER_ONTOLOGY = {

    "source_reported_observation": (
        "Published source value; not necessarily final "
        "or independently verified."
    ),

    "historical_at_or_before_actual_cutoff": (
        "WEO observation at or before provider "
        "latest-actual-year cutoff."
    ),

    "estimate_or_projection": (
        "WEO value after provider cutoff; "
        "do not label as confirmed actual."
    ),

    "unclassified_weo": (
        "WEO observation lacking a usable actual-year cutoff."
    ),

    "missing": (
        "No observation available; never substitute zero."
    ),

    "retrieval_age": (
        "Age of downloaded snapshot, not the age "
        "of each economic observation."
    )
}


PLANNED_PROVIDERS = [

    (
        "ILOSTAT",
        "International Labour Organization",
        "Employment, wages and labor statistics",
        "https://ilostat.ilo.org/"
    ),

    (
        "FAOSTAT",
        "Food and Agriculture Organization",
        "Agricultural and food-system statistics",
        "https://www.fao.org/faostat/"
    ),

    (
        "UN_SDG",
        "United Nations Statistics Division",
        "SDG indicators",
        "https://unstats.un.org/sdgs/"
    ),

    (
        "UN_COMTRADE",
        "UN Comtrade",
        "Bilateral merchandise trade",
        "https://comtradeplus.un.org/"
    ),

    (
        "WTO",
        "World Trade Organization",
        "Trade and policy statistics",
        "https://stats.wto.org/"
    ),

    (
        "OECD",
        "OECD",
        "Economic policy, productivity and innovation",
        "https://data-explorer.oecd.org/"
    ),

    (
        "BIS",
        "Bank for International Settlements",
        "Banking and financial statistics",
        "https://data.bis.org/"
    ),

    (
        "UNESCO_UIS",
        "UNESCO Institute for Statistics",
        "Education and science statistics",
        "https://uis.unesco.org/"
    ),

    (
        "ITU",
        "International Telecommunication Union",
        "Connectivity and telecommunications",
        "https://datahub.itu.int/"
    ),

    (
        "WIPO",
        "World Intellectual Property Organization",
        "Intellectual property statistics",
        "https://www.wipo.int/ipstats/"
    ),

    (
        "IRENA",
        "International Renewable Energy Agency",
        "Renewable energy statistics",
        "https://www.irena.org/Data"
    ),

    (
        "OPENALEX",
        "OpenAlex",
        "Scholarly metadata",
        "https://openalex.org/"
    ),

    (
        "CROSSREF",
        "Crossref",
        "Publication and DOI metadata",
        "https://www.crossref.org/"
    ),

    (
        "VDEM",
        "Varieties of Democracy",
        "Governance and institutions",
        "https://www.v-dem.net/"
    ),

    (
        "NRB",
        "Nepal Rastra Bank",
        "Nepal monetary, banking and macroeconomic statistics",
        "https://www.nrb.org.np/"
    ),

    (
        "RBI",
        "Reserve Bank of India",
        "India monetary and financial statistics",
        "https://www.rbi.org.in/"
    )
]


def registry_hash(path):

    return hashlib.sha256(

        Path(path).read_bytes()

    ).hexdigest()


def registry_read(path):

    return json.loads(

        Path(path).read_bytes()
    )


def registry_optional(path):

    path = Path(path)

    if not path.exists():

        return {}, "missing"

    try:

        result = registry_read(path)

        if not isinstance(result, dict):

            raise ValueError("Expected JSON object")

        return result, "present"

    except (OSError, ValueError):

        return {}, "invalid"


def registry_require(condition, message):

    if not condition:

        raise ValueError(message)


def registry_age(timestamp, now):

    try:

        if not timestamp:

            return None

        parsed = datetime.fromisoformat(

            timestamp.replace(
                " UTC", "+00:00"
            ).replace(
                "Z", "+00:00"
            )
        )

        if parsed.tzinfo is None:

            return None

        hours = (

            now - parsed

        ).total_seconds() / 3600

        return (

            round(hours, 2)

            if hours >= 0

            else None
        )

    except (ValueError, TypeError, AttributeError):

        return None


def registry_wdi():

    portal = registry_read(
        "docs/data/portal_data.json"
    )

    audit = registry_read(
        "data/audit_log.json"
    )

    meta = portal["meta"]

    # Verify the entire WDI publication provenance.

    for key, path in {

        "dataset_sha256": "data/clean_indicators.parquet",

        "config_sha256": "config/indicators.json",

        "briefing_sha256": "data/daily_briefing.json",

        "audit_sha256": "data/audit_log.json"

    }.items():

        registry_require(

            meta.get(key) == registry_hash(path),

            f"Portal input hash mismatch: {key}"
        )

    registry_require(

        audit.get("dataset_sha256")
        == meta["dataset_sha256"]

        and audit.get("config_sha256")
        == meta["config_sha256"],

        "Ingestion audit not hash-bound"
    )

    registry_require(

        not audit.get("errors")

        and audit.get("validation_status") == "passed",

        "Ingestion audit not passed"
    )

    registry_require(

        audit["run_utc"] == meta["last_updated_utc"],

        "Retrieval timestamp mismatch"
    )

    for a, b in [

        ("total_verified_rows", "total_records"),

        ("total_countries", "total_countries"),

        ("total_indicators", "total_indicators")
    ]:

        registry_require(

            audit[a] == meta[b],

            f"Audit coverage mismatch: {a}"
        )

    return meta


def registry_imf():

    path = Path("data/imf_weo_sdmx.json")

    status, status_file = registry_optional(

        "data/imf_weo_sdmx_status.json"
    )

    if not path.exists():

        return {}, "missing", status, status_file

    try:

        from fetch_and_clean import imf_sdmx_read

        cached = imf_sdmx_read()

        return cached, "validated", status, status_file

    except (

        ValueError,

        OSError,

        KeyError,

        TypeError

    ) as error:

        print("IMF registry warning:", error)

        return {}, "invalid", status, status_file


def registry_build(

    meta,

    imf,

    imf_state,

    imf_attempt,

    market,

    market_state,

    fred,

    fred_state,

    now
):

    providers = []

    def add(

        pid,

        provider,

        dataset,

        url,

        status_code,

        status,

        frequency,

        license_note,

        evidence=None,

        access="not_qualified",

        observations=None
    ):

        providers.append({

            "id": pid,

            "provider": provider,

            "dataset": dataset,

            "url": url,

            "status_code": status_code,

            "status": status,

            "frequency": frequency,

            "license": license_note,

            "access": access,

            "observations": observations,

            "evidence": evidence or {}
        })

    # WORLD BANK

    wdi_age = registry_age(

        meta.get("last_updated_utc"),

        now
    )

    wdi_fresh = (

        wdi_age is not None

        and wdi_age <= 48
    )

    add(

        "WDI",

        "World Bank Group",

        "World Development Indicators",

        "https://data.worldbank.org/",

        "verified_snapshot"

        if wdi_fresh

        else "verified_snapshot_age_warning",

        "Validated local WDI snapshot"

        if wdi_fresh

        else "Validated WDI snapshot; retrieval age warning",

        "Annual observations; daily refresh target",

        "World Bank data terms; dataset-specific exceptions apply",

        {

            "economies": meta["total_countries"],

            "indicators": meta["total_indicators"],

            "first_year": meta["first_year"],

            "last_year": meta["last_year"],

            "dataset_sha256": meta["dataset_sha256"],

            "retrieved_utc": meta["last_updated_utc"],

            "retrieval_age_hours": wdi_age,

            "observation_status": "source_reported_observation"
        },

        "automated",

        meta["total_records"]
    )

    # IMF WEO

    rows = imf.get("records", [])

    classes = {}

    for record in rows:

        key = record["observation_status"]

        classes[key] = classes.get(key, 0) + 1

    imf_age = registry_age(

        imf.get("retrieved_utc"),

        now
    )

    attempt = imf_attempt.get(
        "status",
        "unknown"
    )

    if imf_state == "validated":

        code = "validated_local_pilot"

        if (

            attempt in {

                "access_denied",

                "authorization_required",

                "refresh_failed"
            }

            or imf_age is None

            or imf_age > 14 * 24
        ):

            code = "cached_pilot_warning"

    else:

        code = (

            "blocked"

            if attempt in {

                "access_denied",

                "authorization_required"
            }

            else "not_available"

            if imf_state == "missing"

            else "invalid_snapshot"
        )

    add(

        "IMF_WEO",

        "International Monetary Fund",

        "World Economic Outlook (SDMX 3.0 pilot)",

        "https://data.imf.org/Datasets/WEO",

        code,

        (

            "Validated local pilot; not public data integration"

            if code == "validated_local_pilot"

            else "Cached pilot; refresh/age warning"

            if code == "cached_pilot_warning"

            else "No qualified IMF snapshot"
        ),

        "Semiannual dataset; weekly retrieval check target",

        "IMF statistical data terms; automated bulk download "
        "requires permission",

        {

            "economies": len({

                r["country_iso3"]

                for r in rows
            }),

            "indicators": len({

                r["indicator_code"]

                for r in rows
            }),

            "observation_status_counts": classes,

            "retrieved_utc": imf.get("retrieved_utc"),

            "retrieval_age_hours": imf_age,

            "last_attempt_status": attempt,

            "last_http_status": imf_attempt.get("http_status"),

            "last_attempt_utc": imf_attempt.get("attempted_utc"),

            "source_sha256": imf.get("source_sha256"),

            "publication_status": "local_only_pending_review"
        },

        "targeted_automated",

        len(rows) if imf_state == "validated" else None
    )

    # FINANCIAL MARKETS

    quotes = [

        record

        for key in (

            "commodities",

            "indices",

            "forex_bonds",

            "crypto",

            "frontier_tech"
        )

        for record in market.get(key, [])

        if isinstance(record, dict)

        and record.get("provider")
        == "Yahoo Finance via yfinance"
    ]

    add(

        "YAHOO",

        "Yahoo Finance (yfinance)",

        "Market snapshots",

        "https://finance.yahoo.com/",

        "cache_unqualified" if quotes else "not_available",

        "Cached market data; redistribution and "
        "freshness not qualified"

        if quotes else "No verified market cache",

        "Market-dependent",

        "Redistribution rights review required",

        {

            "quotes": len(quotes),

            "stale_flagged": sum(

                bool(r.get("stale"))

                for r in quotes
            ),

            "latest_reported_asof": max(

                (str(r.get("asof", "")) for r in quotes),

                default=None
            ),

            "cache_state": market_state
        },

        "existing_adapter",

        len(quotes)
    )

    # NEWS

    news = market.get("news", [])

    add(

        "GOOGLE_NEWS",

        "Google News RSS",

        "News headline and publisher links",

        "https://news.google.com/",

        "cache_unqualified" if news else "not_available",

        "Cached headline links; not independent fact verification",

        "Periodic",

        "Link attribution; publisher content rights apply",

        {

            "headlines": len(news),

            "cache_state": market_state
        },

        "existing_adapter",

        len(news)
    )

    # FRED

    fred_items = fred.get("indicators", [])

    add(

        "FRED",

        "Federal Reserve Bank of St. Louis (FRED)",

        "High-frequency macro indicators",

        "https://fred.stlouisfed.org/",

        "cache_unqualified" if fred_items else "not_available",

        "Existing adapter; coverage and series rights not qualified",

        "Series-dependent",

        "Series-specific terms and source attribution required",

        {

            "series": len(fred_items),

            "cache_state": fred_state
        },

        "existing_adapter",

        len(fred_items)
    )

    # NEPAL STOCK EXCHANGE REFERENCE

    add(

        "NEPSE",

        "Nepal Stock Exchange",

        "Exchange reference",

        "https://www.nepalstock.com/",

        "reference_only",

        "Reference link only; no quote claimed",

        "Market-dependent",

        "Permission review required",

        access="reference"
    )

    # INTERNATIONAL EXPANSION REGISTRY

    for pid, name, dataset, url in PLANNED_PROVIDERS:

        add(

            pid,

            name,

            dataset,

            url,

            "planned",

            "Planned; not connected or validated",

            "Dataset-dependent",

            "Terms and API review required"
        )

    registry_require(

        len({p["id"] for p in providers})
        == len(providers),

        "Duplicate provider"
    )

    return {

        "schema_version": "2.0",

        "updated_utc": now.strftime(
            "%Y-%m-%d %H:%M UTC"
        ),

        "providers": providers,

        "observation_ontology": PROVIDER_ONTOLOGY,

        "policy": {

            "paid_api_required": False,

            "bulk_access_requires_provider_permission": True,

            "planned_sources_are_not_operational": True,

            "unclassified_weo_excluded_from_historical_aggregates": True
        }
    }


def registry_current():

    meta = registry_wdi()

    imf, imf_state, attempt, status_state = registry_imf()

    market, market_state = registry_optional(
        OUT_MARKETS
    )

    fred, fred_state = registry_optional(

        "docs/data/highfreq_macro.json"
    )

    return registry_build(

        meta,

        imf,

        imf_state,

        attempt,

        market,

        market_state,

        fred,

        fred_state,

        datetime.now(timezone.utc)
    )


def registry_write():

    result = registry_current()

    target = Path(OUT_PROVIDERS)

    target.parent.mkdir(

        parents=True,

        exist_ok=True
    )

    temporary = None

    try:

        with tempfile.NamedTemporaryFile(

            mode="w",

            encoding="utf-8",

            dir=target.parent,

            delete=False

        ) as handle:

            temporary = Path(handle.name)

            json.dump(

                result,

                handle,

                indent=2,

                ensure_ascii=False,

                allow_nan=False
            )

        os.replace(

            temporary,

            target
        )

    finally:

        if temporary is not None:

            temporary.unlink(missing_ok=True)

    print(

        f"SUCCESS: {len(result['providers'])} "
        f"provider records saved to {target}"
    )


def registry_self_test():

    now = datetime(

        2027, 1, 2,

        tzinfo=timezone.utc
    )

    meta = {

        "total_records": 9,

        "total_countries": 3,

        "total_indicators": 3,

        "first_year": 2023,

        "last_year": 2025,

        "dataset_sha256": "fixture",

        "last_updated_utc": "2027-01-01 20:00:00 UTC"
    }

    imf = {

        "records": [{

            "country_iso3": "NPL",

            "indicator_code": "NGDP_RPCH",

            "observation_status": "unclassified_weo"
        }],

        "retrieved_utc": "2027-01-01T20:00:00+00:00"
    }

    def build(state, attempt, data=imf):

        result = registry_build(

            meta,

            data,

            state,

            attempt,

            {},

            "missing",

            {},

            "missing",

            now
        )

        return {

            provider["id"]: provider

            for provider in result["providers"]
        }

    active = build(

        "validated",

        {"status": "success"}
    )

    assert active["WDI"]["status_code"] == "verified_snapshot"

    assert active["IMF_WEO"]["status_code"] == "validated_local_pilot"

    assert active["IMF_WEO"]["evidence"][

        "observation_status_counts"

    ] == {"unclassified_weo": 1}

    assert active["FAOSTAT"]["status_code"] == "planned"

    assert build(

        "validated",

        {"status": "access_denied"}

    )["IMF_WEO"]["status_code"] == "cached_pilot_warning"

    assert build(

        "missing",

        {"status": "access_denied"},

        {}

    )["IMF_WEO"]["status_code"] == "blocked"

    assert build(

        "invalid",

        {},

        {}

    )["IMF_WEO"]["status_code"] == "invalid_snapshot"

    print("PASS: Verified WDI status")

    print("PASS: Validated local IMF status")

    print("PASS: Unclassified WEO preserved")

    print("PASS: Cached provider warning")

    print("PASS: Blocked provider status")

    print("PASS: Invalid snapshot status")

    print("PASS: Planned provider transparency")

    print("No network requests or files modified.")


if __name__ == "__main__":

    import sys

    if sys.argv[1:] == ["--registry-self-test"]:

        registry_self_test()

    elif sys.argv[1:] == ["--registry-preview"]:

        result = registry_current()

        for provider in result["providers"]:

            print(

                provider["id"],

                "|",

                provider["status_code"],

                "|",

                provider["observations"]
            )

        print(

            "Provider count:",

            len(result["providers"])
        )

        print("PREVIEW PASSED. No files modified.")

    elif sys.argv[1:] == ["--registry-only"]:

        registry_write()

    else:

        main()
