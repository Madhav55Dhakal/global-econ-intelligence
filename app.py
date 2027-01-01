import json
import os
from datetime import datetime, timedelta, timezone
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
NPT = timezone(timedelta(hours=5, minutes=45))

st.set_page_config(
    page_title="Global Economic Intelligence | Madhav Dhakal",
    page_icon="🌐",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown("""
<style>
  .stApp { background-color: #070D19; color: #F1F5F9; }
  div[data-testid="stMetric"] {
    background: linear-gradient(180deg, #111A2E 0%, #0D1526 100%);
    border: 1px solid #1E293B;
    border-radius: 12px;
    padding: 14px 16px;
  }
  div[data-testid="stMetricValue"] { color: #10B981 !important; font-weight: 800; }
  .footer-credit {
    margin-top: 3rem; padding: 1.25rem; text-align: center;
    border-top: 1px solid #1E293B; color: #94A3B8; font-size: 0.85rem;
  }
</style>
""", unsafe_allow_html=True)

def fmt_val(v, unit):
    if pd.isna(v):
        return "—"
    v = float(v)
    sign = "-" if v < 0 else ""
    a = abs(v)
    if unit == "USD":
        if a >= 1e12: return f"{sign}${a/1e12:.2f}T"
        if a >= 1e9:  return f"{sign}${a/1e9:.2f}B"
        if a >= 1e6:  return f"{sign}${a/1e6:.2f}M"
        return f"{sign}${a:,.2f}"
    if unit == "People":
        if a >= 1e9: return f"{a/1e9:.2f}B"
        if a >= 1e6: return f"{a/1e6:.2f}M"
        return f"{a:,.0f}"
    return f"{sign}{a:,.2f}"

@st.cache_data(ttl=1800)
def load_all():
    df = pd.read_parquet("data/clean_indicators.parquet")
    markets = {}
    if os.path.exists("docs/data/markets_news.json"):
        with open("docs/data/markets_news.json") as f:
            markets = json.load(f)
    briefing = {}
    if os.path.exists("data/daily_briefing.json"):
        with open("data/daily_briefing.json") as f:
            briefing = json.load(f)
    return df, markets, briefing

df, markets, briefing = load_all()
now_npt = datetime.now(NPT).strftime("%Y-%m-%d %H:%M NPT")

# Compute World GDP & World Total Debt from latest country values
latest_df = df.sort_values("year").groupby(["indicator_code", "country_iso3"]).last().reset_index()
gdp_map = latest_df[latest_df["indicator_code"] == "NY.GDP.MKTP.CD"].set_index("country_iso3")["value"]
debt_pct_map = latest_df[latest_df["indicator_code"] == "GC.DOD.TOTL.GD.ZS"].set_index("country_iso3")["value"]
world_gdp = gdp_map.sum()
common_iso = gdp_map.index.intersection(debt_pct_map.index)
world_debt = (gdp_map.loc[common_iso] * (debt_pct_map.loc[common_iso] / 100.0)).sum()

# HEADER
c1, c2 = st.columns([3, 1])
with c1:
    st.title("🌐 Global Economic, Markets & Frontier-Tech Terminal")
    st.caption(f"Kathmandu Time: **{now_npt}** • Last Market Sync: **{markets.get('updated_npt', 'Auto-Sync Every 6h')}** • Created by **Madhav Dhakal**")
with c2:
    st.link_button("Open Static Web Portal ↗", "https://madhav55dhakal.github.io/global-econ-intelligence/", use_container_width=True)

# WORLD KPI STRIP
k1, k2, k3, k4 = st.columns(4)
k1.metric("World GDP (Sum of Economies)", fmt_val(world_gdp, "USD"))
k2.metric("World Total Sovereign Debt", fmt_val(world_debt, "USD"))
k3.metric("Sovereign Economies Tracked", f"{df['country_iso3'].nunique()}")
k4.metric("Verified Data Points", f"{len(df):,}")

# MAIN TABS
tab_mkt, tab_econ, tab_cb, tab_news, tab_ai = st.tabs([
    "📈 Live Markets, Crypto, Nepal & India",
    "🌍 Global Indicators, Debt, Sectors & Remittances",
    "🏦 Central Bank Rates",
    "📰 AI, AgTech & Global News Wire",
    "🤖 Hybrid AI Economist"
])

with tab_mkt:
    st.subheader("Live Cryptocurrency Market")
    cryptos = markets.get("crypto", [])
    if cryptos:
        cols = st.columns(len(cryptos))
        for col, c in zip(cols, cryptos):
            col.metric(c["name"], f"${c['price']:,.2f}", f"{c['pct_change']:+.2f}%")

    st.subheader("Live Global Commodities (Gold, Crude Oil, Petrol & Diesel)")
    comms = markets.get("commodities", [])
    if comms:
        cols = st.columns(3)
        for i, c in enumerate(comms):
            cols[i % 3].metric(f"{c['name']} ({c['unit']})", f"${c['price']:,.2f}", f"{c['pct_change']:+.2f}%")

    st.subheader("Nepali (NEPSE), Indian (NIFTY 50 / SENSEX) & Global Share Markets")
    inds = markets.get("indices", [])
    if inds:
        cols = st.columns(4)
        for i, idx in enumerate(inds):
            val_str = f"{idx['price']:,.2f}" if isinstance(idx["price"], (int, float)) else str(idx["price"])
            delta_str = f"{idx['pct_change']:+.2f}%" if isinstance(idx["price"], (int, float)) else "Official Portal"
            cols[i % 4].metric(f"{idx['name']}", val_str, delta_str)

with tab_econ:
    domains = sorted(df["domain"].unique())
    sel_domain = st.selectbox("Select Economic Section", domains)
    dom_inds = df[df["domain"] == sel_domain][["indicator_code", "indicator_name", "unit"]].drop_duplicates()
    sel_ind_name = st.selectbox("Select Indicator", dom_inds["indicator_name"].tolist())
    sel_row = dom_inds[dom_inds["indicator_name"] == sel_ind_name].iloc[0]
    code, unit = sel_row["indicator_code"], sel_row["unit"]

    sub = latest_df[latest_df["indicator_code"] == code].copy()
    if code == "GC.DOD.TOTL.GD.ZS":
        sub["Total Debt (US$)"] = sub["country_iso3"].map(gdp_map) * (sub["value"] / 100.0)
        sub["Total Debt Formatted"] = sub["Total Debt (US$)"].apply(lambda x: fmt_val(x, "USD"))

    fig = px.choropleth(
        sub, locations="country_iso3", color="value", hover_name="country_name",
        color_continuous_scale="Tealgrn", template="plotly_dark",
        title=f"{sel_ind_name} ({unit})"
    )
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", geo_bgcolor="rgba(0,0,0,0)", margin=dict(l=0, r=0, t=40, b=0))
    st.plotly_chart(fig, use_container_width=True)

    search_c = st.text_input("Filter by Country or Region (e.g., Nepal, India, United States)")
    if search_c:
        sub = sub[sub["country_name"].str.contains(search_c, case=False, na=False) | sub["region"].str.contains(search_c, case=False, na=False)]

    sub["Formatted Value"] = sub["value"].apply(lambda x: fmt_val(x, unit))
    cols_show = ["country_name", "region", "income_level", "year", "Formatted Value"]
    if "Total Debt Formatted" in sub.columns:
        cols_show.append("Total Debt Formatted")
    st.dataframe(sub.sort_values("value", ascending=False)[cols_show], use_container_width=True, hide_index=True)

with tab_cb:
    st.subheader("Global Central Bank Policy Rates")
    st.dataframe(pd.DataFrame(markets.get("central_banks", [])), use_container_width=True, hide_index=True)

with tab_news:
    st.subheader("Live News: Global Economy, AI & Digital Agriculture Value Creation, Chips & Quantum")
    news = markets.get("news", [])
    topics = ["All"] + sorted(list({n["topic"] for n in news}))
    sel_t = st.radio("Filter Topic", topics, horizontal=True)
    filtered = news if sel_t == "All" else [n for n in news if n["topic"] == sel_t]
    for n in filtered[:15]:
        st.markdown(f"- **[{n['topic']}]** [{n['title']}]({n['link']}) — *{n.get('source', '')}*")

with tab_ai:
    st.subheader("Ask the Hybrid Search-Grounded AI Economist")
    api_key = os.getenv("GEMINI_API_KEY") or st.secrets.get("GEMINI_API_KEY", None)
    q = st.text_input("Ask any question about global economics, Nepal/India markets, AI value creation, or sovereign debt:")
    if st.button("Analyze with Gemini AI") and q:
        if not api_key:
            st.error("GEMINI_API_KEY is not configured in environment or Streamlit Secrets.")
        else:
            from google import genai
            with st.spinner("Searching and analyzing global economic data..."):
                client = genai.Client(api_key=api_key)
                resp = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=f"As a principal economist, answer clearly with concrete figures ($B/$T where applicable): {q}",
                    config={"tools": [{"google_search": {}}]}
                )
                st.markdown(resp.text)

st.markdown("""
<div class="footer-credit">
  <strong>Global Economic, Markets & Frontier-Tech Intelligence Platform (v4.0)</strong><br/>
  Created by <strong>Madhav Dhakal</strong> • Timezone: Asia/Kathmandu (NPT, UTC+5:45) • Automated 24/7 Cloud Pipeline
</div>
""", unsafe_allow_html=True)
