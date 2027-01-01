import json
import os
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

st.set_page_config(
    page_title="Global Economic Intelligence Platform",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded"
)

DATA_PATH = "data/clean_indicators.parquet"
BRIEFING_PATH = "data/daily_briefing.json"
AUDIT_PATH = "data/audit_log.json"

def get_api_key():
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return st.secrets["GEMINI_API_KEY"]
    except Exception:
        pass
    return os.getenv("GEMINI_API_KEY")

@st.cache_data(ttl=3600)
def load_data():
    if not os.path.exists(DATA_PATH):
        return pd.DataFrame()
    return pd.read_parquet(DATA_PATH)

@st.cache_data(ttl=3600)
def load_json(path):
    if not os.path.exists(path):
        return {}
    with open(path, "r") as f:
        return json.load(f)

df = load_data()
briefing = load_json(BRIEFING_PATH)
audit = load_json(AUDIT_PATH)

# --- SIDEBAR ---
st.sidebar.title("🌍 Global Econ Intel")
st.sidebar.caption("v2.0 • World Bank + IMF WEO + Hybrid AI")

if not df.empty:
    st.sidebar.metric("Verified Records", f"{len(df):,}")
    st.sidebar.metric("Sovereign Economies", f"{df['country_iso3'].nunique()}")
    st.sidebar.metric("Indicators Tracked", f"{df['indicator_code'].nunique()}")
    if audit.get("run_utc"):
        st.sidebar.caption(f"Last Pipeline Sync:\n{audit['run_utc']}")

st.sidebar.markdown("---")
st.sidebar.markdown("**Coverage Domains:**")
st.sidebar.markdown(
    "- Macroeconomics & IMF Forecasts\n"
    "- Microeconomics & Labor\n"
    "- International Trade & Finance\n"
    "- AI Economics & Innovation\n"
    "- Digital Transformation & Value Creation\n"
    "- Agriculture & Food Systems"
)

# --- HEADER ---
st.title("Global Economic & Digital Value Creation Intelligence")
st.caption("Official multi-source economic data (World Bank WDI & IMF World Economic Outlook) paired with Search-Grounded AI analysis.")

if df.empty:
    st.error("Database not found. Run `python3 scripts/fetch_and_clean.py` first.")
    st.stop()

# --- TABS ---
tab1, tab2, tab3, tab4 = st.tabs([
    "📰 Daily Briefing",
    "📊 Global Matrix & Search",
    "🗺️ World Map & Trends",
    "🤖 Hybrid AI Economist"
])

# ==========================================
# TAB 1: DAILY BRIEFING
# ==========================================
with tab1:
    if briefing:
        st.subheader(briefing.get("headline", "Global Economic Intelligence Briefing"))
        st.caption(f"Generated: {briefing.get('generated_utc', 'N/A')} | Source: {briefing.get('source', 'Verified Pipeline')}")
        st.markdown(briefing.get("executive_summary", ""))

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("### 🌐 Key Global Signals")
            for item in briefing.get("key_highlights", []):
                st.markdown(f"- {item}")
        with col2:
            st.markdown("### ⚠️ Risks & Policy Watch")
            for item in briefing.get("risks_to_watch", []):
                st.markdown(f"- {item}")
    else:
        st.info("No daily briefing generated yet. Run `python3 scripts/generate_briefing.py`.")

# ==========================================
# TAB 2: TRADINGECONOMICS-STYLE GLOBAL MATRIX
# ==========================================
with tab2:
    st.subheader("Universal Indicator Search & Country Matrix")

    c1, c2, c3 = st.columns([2, 2, 2])
    with c1:
        search_q = st.text_input("🔍 Search country, domain, or indicator", placeholder="e.g., Nepal, Inflation, R&D, ICT, IMF...")
    with c2:
        domains = ["All Domains"] + sorted(df["domain"].unique().tolist())
        sel_domain = st.selectbox("Filter by Branch / Domain", domains)
    with c3:
        filtered_ind_df = df if sel_domain == "All Domains" else df[df["domain"] == sel_domain]
        indicators = sorted(filtered_ind_df["indicator_name"].unique().tolist())
        sel_indicator = st.selectbox("Select Indicator for Matrix", indicators)

    sub = df[df["indicator_name"] == sel_indicator].sort_values(["country_iso3", "year"])

    # Compute Latest, Previous, and YoY Change per country
    latest = sub.groupby("country_iso3").tail(1).set_index("country_iso3")
    prev = sub.groupby("country_iso3").nth(-2).set_index("country_iso3")

    matrix = latest[["country_name", "region", "income_level", "year", "value", "unit", "source_org"]].copy()
    matrix["prev_value"] = prev["value"]
    matrix["yoy_change"] = matrix["value"] - matrix["prev_value"]
    matrix = matrix.reset_index(drop=True)
    matrix.columns = ["Country", "Region", "Income Level", "Latest Year", "Latest Value", "Unit", "Source", "Previous Value", "YoY Change"]

    if search_q:
        mask = (
            matrix["Country"].str.contains(search_q, case=False, na=False) |
            matrix["Region"].str.contains(search_q, case=False, na=False) |
            matrix["Source"].str.contains(search_q, case=False, na=False)
        )
        matrix = matrix[mask]

    st.dataframe(
        matrix.sort_values("Latest Value", ascending=False),
        width="stretch",
        hide_index=True
    )

    csv_bytes = matrix.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Download Matrix as CSV",
        data=csv_bytes,
        file_name=f"{sel_indicator[:30].replace(' ', '_')}_matrix.csv",
        mime="text/csv"
    )

# ==========================================
# TAB 3: WORLD MAP & MULTI-COUNTRY TRENDS
# ==========================================
with tab3:
    st.subheader("Interactive Global Map & Historical Comparison")

    m1, m2 = st.columns([2, 1])
    with m1:
        map_ind = st.selectbox("Indicator to Map Globally", sorted(df["indicator_name"].unique().tolist()), key="map_ind")
    with m2:
        ind_years = sorted(df[df["indicator_name"] == map_ind]["year"].unique().tolist(), reverse=True)
        map_year = st.selectbox("Select Year (includes IMF Forecasts if applicable)", ind_years, key="map_yr")

    map_df = df[(df["indicator_name"] == map_ind) & (df["year"] == map_year)]
    if not map_df.empty:
        fig_map = px.choropleth(
            map_df,
            locations="country_iso3",
            color="value",
            hover_name="country_name",
            hover_data={"value": ":.2f", "unit": True, "source_org": True, "country_iso3": False},
            color_continuous_scale="Tealgrn",
            title=f"{map_ind} ({map_year})"
        )
        fig_map.update_layout(
            margin=dict(l=0, r=0, t=40, b=0),
            paper_bgcolor="rgba(0,0,0,0)",
            geo=dict(bgcolor="rgba(0,0,0,0)", showframe=False, showcoastlines=True, coastlinecolor="#334155")
        )
        st.plotly_chart(fig_map, width="stretch")

    st.markdown("---")
    st.subheader("Multi-Country Time Series Comparison")
    all_countries = sorted(df["country_name"].unique().tolist())
    default_countries = [c for c in ["Nepal", "India", "United States", "China"] if c in all_countries]
    sel_countries = st.multiselect("Select Economies to Compare", all_countries, default=default_countries)

    if sel_countries:
        trend_df = df[(df["indicator_name"] == map_ind) & (df["country_name"].isin(sel_countries))].sort_values("year")
        fig_line = px.line(
            trend_df,
            x="year",
            y="value",
            color="country_name",
            markers=True,
            title=f"{map_ind} — Multi-Country Trajectory",
            labels={"value": trend_df["unit"].iloc[0] if not trend_df.empty else "Value", "year": "Year"}
        )
        fig_line.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_line, width="stretch")

# ==========================================
# TAB 4: HYBRID AI ECONOMIST
# ==========================================
with tab4:
    st.subheader("Chief Economist AI (Verified Database + Live Web Grounding)")
    st.caption("Ask about any economy, IMF forecast, AI economics, digital transformation, or breaking central bank policy.")

    col_a, col_b = st.columns([2, 1])
    with col_a:
        focus_countries = st.multiselect(
            "Focus Economies (injected from your verified database)",
            sorted(df["country_name"].unique().tolist()),
            default=[c for c in ["Nepal", "United States"] if c in df["country_name"].unique()]
        )
    with col_b:
        enable_live_search = st.toggle("🌐 Enable Live Google Search Grounding", value=True, help="Pulls real-time 2026/2027 data and central bank news with citations.")

    user_q = st.text_area(
        "Ask your economic intelligence question:",
        placeholder="e.g., Compare Nepal and India's ICT service exports and IMF 2026-2027 GDP growth forecasts, and summarize recent AI digital transformation policies."
    )

    if st.button("Generate AI Analysis", type="primary"):
        api_key = get_api_key()
        if not api_key:
            st.error("GEMINI_API_KEY not found. Add it to Streamlit Secrets or your local .env file.")
        elif not user_q.strip():
            st.warning("Please enter a question.")
        else:
            # Build compact verified context for selected countries
            if focus_countries:
                ctx_df = df[df["country_name"].isin(focus_countries)].sort_values("year").groupby(["country_name", "indicator_name"]).tail(3)
                context_text = ctx_df[["country_name", "domain", "indicator_name", "year", "value", "unit", "source_org"]].to_string(index=False)
            else:
                context_text = "No specific country pre-selected."

            system_prompt = """You are the Principal Economist AI for a world-class Global Economic & Digital Value Creation Intelligence Platform.
RULES:
1. Prioritize the VERIFIED DATABASE CONTEXT below for all historical and IMF WEO forecast statistics, citing exact source_org, indicator_name, value, unit, and year.
2. If Live Google Search is enabled and the user asks about real-time 2026/2027 developments, central bank rates, AI economics, or indicators not in the database, use Google Search to provide accurate, current figures with clear source attributions.
3. Structure your answer cleanly with executive clarity (key numbers first, then economic mechanism, then policy/value-creation implications)."""

            full_prompt = f"{system_prompt}\n\nVERIFIED DATABASE CONTEXT:\n{context_text}\n\nUSER QUESTION:\n{user_q}"

            with st.spinner("Synthesizing verified database & live intelligence..."):
                client = genai.Client(api_key=api_key)
                try:
                    if enable_live_search:
                        resp = client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=full_prompt,
                            config=types.GenerateContentConfig(
                                tools=[types.Tool(google_search=types.GoogleSearch())]
                            )
                        )
                    else:
                        resp = client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=full_prompt
                        )
                    st.markdown(resp.text)
                except Exception as e:
                    # Graceful fallback if search grounding hits a quota or model restriction
                    st.warning(f"Live Search Grounding unavailable ({e}). Falling back to Verified Database mode...")
                    resp = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=full_prompt
                    )
                    st.markdown(resp.text)
