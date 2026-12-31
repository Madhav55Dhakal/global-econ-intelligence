import json
import os
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from google import genai

load_dotenv()

st.set_page_config(page_title="Global Economic Intelligence", page_icon="🌐", layout="wide")

PARQUET_PATH = "data/clean_indicators.parquet"
BRIEFING_PATH = "data/daily_briefing.json"
AUDIT_PATH = "data/audit_log.json"

@st.cache_data(ttl=3600, max_entries=5)
def load_data():
    return pd.read_parquet(PARQUET_PATH)

@st.cache_data(ttl=3600)
def load_json(path):
    if os.path.exists(path):
        with open(path, "r") as f:
            return json.load(f)
    return None

def get_api_key():
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return st.secrets["GEMINI_API_KEY"]
    except Exception:
        pass
    return os.getenv("GEMINI_API_KEY")

df = load_data()
briefing = load_json(BRIEFING_PATH)
audit = load_json(AUDIT_PATH)

st.title("🌐 Global Economic Intelligence Platform")
st.caption("Automated, verified global data across Macroeconomics, Micro/Labor, Trade, Development, Agriculture & Digital Economy.")

if audit:
    c1, c2, c3 = st.columns(3)
    c1.metric("Verified Data Points", f"{audit.get('total_verified_rows', 0):,}")
    c2.metric("Sovereign Economies", audit.get("total_countries", 0))
    c3.metric("Last Automated Sync", audit.get("run_utc", "N/A"))

tab1, tab2, tab3, tab4 = st.tabs([
    "📰 Daily Briefing",
    "📊 Global Data Explorer",
    "📖 Economic Glossary",
    "🤖 Ask the AI Economist"
])

# --- TAB 1: DAILY BRIEFING ---
with tab1:
    if briefing:
        st.subheader(f"Executive Global Pulse — {briefing.get('date', '')}")
        for bullet in briefing.get("executive_pulse", []):
            st.markdown(f"- {bullet}")
        st.divider()
        domains = briefing.get("domains", {})
        cols = st.columns(2)
        for i, (dom_name, text) in enumerate(domains.items()):
            with cols[i % 2]:
                st.markdown(f"### {dom_name}")
                st.write(text)
        st.caption(f"Source: {briefing.get('source', 'World Bank (WDI)')} | Generated: {briefing.get('generated_utc', '')}")
    else:
        st.info("Run `python3 scripts/generate_briefing.py` to generate today's AI briefing.")

# --- TAB 2: GLOBAL DATA EXPLORER ---
with tab2:
    col_a, col_b = st.columns(2)
    selected_domain = col_a.selectbox("Select Economic Pillar", sorted(df["domain"].unique()))
    dom_df = df[df["domain"] == selected_domain]
    selected_ind = col_b.selectbox("Select Indicator", sorted(dom_df["indicator_name"].unique()))

    ind_df = dom_df[dom_df["indicator_name"] == selected_ind]
    default_countries = [c for c in ["United States", "China", "India", "Nepal", "Germany"] if c in ind_df["country_name"].values]
    selected_countries = st.multiselect(
        "Compare Countries",
        sorted(ind_df["country_name"].unique()),
        default=default_countries[:4]
    )

    if selected_countries:
        plot_df = ind_df[ind_df["country_name"].isin(selected_countries)]
        fig = px.line(
            plot_df, x="year", y="value", color="country_name", markers=True,
            title=f"{selected_ind} ({plot_df['unit'].iloc[0]})",
            labels={"value": plot_df["unit"].iloc[0], "year": "Year", "country_name": "Economy"}
        )
        st.plotly_chart(fig, width="stretch")
        st.dataframe(plot_df[["country_name", "year", "value", "unit", "source_org"]].sort_values(["country_name", "year"], ascending=[True, False]), width="stretch")

# --- TAB 3: ECONOMIC GLOSSARY ---
with tab3:
    glossary = {
        "GDP (Gross Domestic Product)": "Total monetary value of all finished goods and services produced within a country's borders in a specific period.",
        "CPI Inflation": "Annual percentage change in the cost to the average consumer of acquiring a basket of goods and services.",
        "Manufacturing Value Added (% of GDP)": "Net output of the manufacturing sector after adding up all outputs and subtracting intermediate inputs, measured as a share of GDP.",
        "Foreign Direct Investment (FDI)": "Cross-border investment by a resident entity in one economy with the objective of obtaining a lasting interest in an enterprise in another economy.",
        "ICT Service Exports": "Computer, communications, and information services exported abroad—a core indicator of digital economy value creation.",
        "Agriculture Value Added": "Net output of forestry, hunting, fishing, and crop/livestock production as a share of GDP."
    }
    search_term = st.text_input("Search an economic term:")
    for term, definition in glossary.items():
        if search_term.lower() in term.lower() or search_term.lower() in definition.lower():
            st.markdown(f"**{term}**")
            st.write(definition)
            st.divider()

# --- TAB 4: ASK THE AI ECONOMIST ---
with tab4:
    st.subheader("Zero-Hallucination AI Economist")
    st.caption("Select a country to ground the AI in verified database records, or ask about any economic concept.")

    if "chat_count" not in st.session_state:
        st.session_state.chat_count = 0

    focus_country = st.selectbox("Ground answer in verified data for:", ["Global / Concept Only"] + sorted(df["country_name"].unique()))
    user_q = st.text_input("Ask a question (e.g., 'What is GDP and how is Nepal's digital economy growing?')")

    if st.button("Ask AI Economist") and user_q:
        if st.session_state.chat_count >= 15:
            st.warning("Session limit reached (15 questions) to protect API quota. Refresh to start a new session.")
        else:
            api_key = get_api_key()
            if not api_key:
                st.error("GEMINI_API_KEY is not configured.")
            else:
                context_text = "No specific country table selected."
                if focus_country != "Global / Concept Only":
                    c_df = df[df["country_name"] == focus_country].sort_values("year", ascending=False)
                    latest_c = c_df.groupby("indicator_name").head(3)
                    context_text = latest_c[["domain", "indicator_name", "year", "value", "unit", "source_org"]].to_string(index=False)

                system_prompt = """You are the Chief Economist AI for a global economic intelligence platform.
STRICT RULES:
1. ZERO-MEMORY NUMERIC RULE: Never quote statistics from memory. Every number MUST come from the VERIFIED DATABASE CONTEXT below.
2. MANDATORY CITATIONS: Cite source_org, indicator_name, value, unit, and year.
3. HONEST FALLBACK: If a requested number is not in the context, state: "Verified official data for this specific query is not currently in the database."
4. ADAPTIVE EXPLANATION: If asked for an economic term's meaning, explain it clearly in plain language first, then connect it to verified data if available."""

                with st.spinner("Analyzing verified data..."):
                    client = genai.Client(api_key=api_key)
                    resp = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=f"{system_prompt}\n\nVERIFIED DATABASE CONTEXT ({focus_country}):\n{context_text}\n\nUSER QUESTION:\n{user_q}"
                    )
                    st.session_state.chat_count += 1
                    st.markdown(resp.text)
