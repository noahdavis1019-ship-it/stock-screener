"""
app.py — Streamlit UI for the Institutional Stock Screener.

Layout:
  Sidebar  : ticker source, run button, post-run filters
  Main top : scoring explainer, summary metrics
  Main body: sortable results table + detailed single-stock view
"""

import time
import streamlit as st
import pandas as pd

from screener import run_screener, get_display_df
from data import DEFAULT_TICKERS
from options_filter import filter_by_setup

# ─────────────────────────────────────────────────────────────────────────────
# Page config
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Stock Screener",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────────────────
# Header
# ─────────────────────────────────────────────────────────────────────────────
st.title("📈 Institutional Stock Screener")
st.caption(
    "Identifies **Potential 2x Opportunities** and **Swing Options Candidates** "
    "using free market data (yfinance). Scores update each time you run the screener."
)

# ─────────────────────────────────────────────────────────────────────────────
# Sidebar — configuration
# ─────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("Configuration")

    mode = st.radio(
        "Ticker Source",
        ["Default Universe", "Custom Tickers"],
        help=f"Default universe = {len(DEFAULT_TICKERS)} liquid US stocks.",
    )

    tickers_to_scan = DEFAULT_TICKERS

    if mode == "Custom Tickers":
        raw_input = st.text_area(
            "Tickers (comma or line-separated)",
            placeholder="AAPL, MSFT, NVDA\nAMD\nTSLA",
            height=160,
        )
        if raw_input.strip():
            tickers_to_scan = [
                t.strip()
                for t in raw_input.replace("\n", ",").split(",")
                if t.strip()
            ]
            st.caption(f"{len(tickers_to_scan)} tickers queued.")

    st.divider()
    st.subheader("Filters (applied after scan)")

    setup_filter = st.multiselect(
        "Setup Type",
        options=[
            "Potential 2x Watchlist",
            "Swing Options Candidate",
            "Post-Earnings Continuation Watch",
            "Avoid / Too Illiquid",
        ],
        default=[],
        help="Leave empty to show all types.",
    )

    min_total = st.slider("Min Total Score", 0, 100, 0)
    min_momentum = st.slider("Min Momentum Score", 0, 100, 0)
    min_options = st.slider("Min Options Score", 0, 100, 0)

    st.divider()
    run_btn = st.button("Run Screener", type="primary", use_container_width=True)

# ─────────────────────────────────────────────────────────────────────────────
# Scoring explainer
# ─────────────────────────────────────────────────────────────────────────────
with st.expander("How Scoring Works", expanded=False):
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Momentum", "30%", help="Price vs 20/50/200-day MAs · RS vs SPY · 52w high proximity · volume ratio")
    c2.metric("Options Fit", "25%", help="Price range $10–$300 · avg vol >1M · options listed · daily ATR")
    c3.metric("Fundamentals", "20%", help="Revenue growth · earnings growth · profit margins")
    c4.metric("Catalyst", "15%", help="Days to earnings · post-earnings window · sector theme")
    c5.metric("Risk (↑ = safer)", "10%", help="Penalises penny stocks · thin volume · high beta · extreme ATR")

    st.markdown("""
| Setup Label | What it means |
|---|---|
| **Potential 2x Watchlist** | High total score + strong momentum. Best candidates for a multi-month hold. |
| **Swing Options Candidate** | Good options liquidity + momentum. Suitable for 2–6 week directional options plays. |
| **Post-Earnings Continuation Watch** | Within 7 days of reporting; momentum still strong. Watch for follow-through. |
| **Avoid / Too Illiquid** | Fails volume, price, or risk gates. Wide spreads, thin OI, or extreme volatility. |
    """)

# ─────────────────────────────────────────────────────────────────────────────
# Run screener
# ─────────────────────────────────────────────────────────────────────────────
SETUP_EMOJI = {
    "Potential 2x Watchlist": "🟢",
    "Swing Options Candidate": "🔵",
    "Post-Earnings Continuation Watch": "🟡",
    "Avoid / Too Illiquid": "🔴",
}

if run_btn:
    if not tickers_to_scan:
        st.error("No tickers selected. Add some tickers or switch to Default Universe.")
    else:
        progress_bar = st.progress(0)
        status_text = st.empty()

        def on_progress(idx, total, ticker):
            progress_bar.progress(int((idx / total) * 100))
            status_text.text(f"Fetching {ticker} … ({idx + 1}/{total})")

        t0 = time.time()
        with st.spinner("Running screener — this takes ~1–2 seconds per ticker …"):
            result_df = run_screener(tickers=tickers_to_scan, progress_callback=on_progress)
        elapsed = time.time() - t0

        progress_bar.progress(100)
        status_text.text(
            f"Scanned {len(tickers_to_scan)} tickers · {len(result_df)} returned data · "
            f"{elapsed:.0f}s elapsed"
        )

        if result_df.empty:
            st.error("No data returned. Check ticker symbols or your internet connection.")
        else:
            st.session_state["results_df"] = result_df
            st.session_state["scan_time"] = elapsed

# ─────────────────────────────────────────────────────────────────────────────
# Display results
# ─────────────────────────────────────────────────────────────────────────────
if "results_df" in st.session_state:
    raw_df = st.session_state["results_df"]

    # Apply sidebar filters
    filtered = raw_df.copy()
    if setup_filter:
        filtered = filter_by_setup(filtered, setup_filter)
    filtered = filtered[filtered["total_score"] >= min_total]
    filtered = filtered[filtered["momentum_score"] >= min_momentum]
    filtered = filtered[filtered["options_score"] >= min_options]

    st.divider()

    # ── Summary metrics ───────────────────────────────────────────────────────
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        "2x Watchlist",
        len(filtered[filtered["setup_type"] == "Potential 2x Watchlist"]),
    )
    c2.metric(
        "Swing Options",
        len(filtered[filtered["setup_type"] == "Swing Options Candidate"]),
    )
    c3.metric(
        "Post-Earnings Watch",
        len(filtered[filtered["setup_type"] == "Post-Earnings Continuation Watch"]),
    )
    c4.metric(
        "Avoid / Illiquid",
        len(filtered[filtered["setup_type"] == "Avoid / Too Illiquid"]),
    )

    # ── Results table ─────────────────────────────────────────────────────────
    st.subheader(f"Results — {len(filtered)} stocks")

    display = get_display_df(filtered)

    # Add emoji prefix to setup type column
    if "setup_type" in display.columns:
        display["setup_type"] = display["setup_type"].apply(
            lambda x: f"{SETUP_EMOJI.get(x, '')} {x}"
        )

    # Column renames for the UI table
    RENAME = {
        "ticker": "Ticker",
        "price": "Price ($)",
        "total_score": "Total",
        "momentum_score": "Momentum",
        "options_score": "Options",
        "fundamental_score": "Fundamentals",
        "catalyst_score": "Catalyst",
        "risk_score": "Risk",
        "risk_notes": "Risk Notes",
        "setup_type": "Setup Type",
        "revenue_growth": "Rev Growth",
        "rs_vs_spy": "RS vs SPY",
        "pct_from_52w_high": "vs 52w High",
        "avg_volume": "Avg Vol",
        "beta": "Beta",
        "days_to_earnings": "Days to EPS",
        "sector": "Sector",
    }
    display = display.rename(columns={k: v for k, v in RENAME.items() if k in display.columns})

    st.dataframe(
        display,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Total": st.column_config.ProgressColumn("Total", min_value=0, max_value=100, format="%d"),
            "Momentum": st.column_config.ProgressColumn("Momentum", min_value=0, max_value=100, format="%d"),
            "Options": st.column_config.ProgressColumn("Options", min_value=0, max_value=100, format="%d"),
        },
    )

    # Download
    st.download_button(
        label="Download CSV",
        data=filtered.to_csv(index=False),
        file_name="screener_results.csv",
        mime="text/csv",
    )

    # ── Detailed single-stock view ────────────────────────────────────────────
    st.divider()
    st.subheader("Single-Stock Detail")

    ticker_list = filtered["ticker"].tolist() if "ticker" in filtered.columns else []
    if ticker_list:
        selected_ticker = st.selectbox("Select ticker", ticker_list)
        row = filtered[filtered["ticker"] == selected_ticker].iloc[0]

        # Score gauges
        col1, col2, col3, col4, col5 = st.columns(5)
        col1.metric("Total Score", f"{row['total_score']:.0f} / 100")
        col2.metric("Momentum", f"{row['momentum_score']:.0f} / 100")
        col3.metric("Options Fit", f"{row['options_score']:.0f} / 100")
        col4.metric("Fundamentals", f"{row['fundamental_score']:.0f} / 100")
        col5.metric("Catalyst", f"{row['catalyst_score']:.0f} / 100")

        # Key data
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Price", f"${row['price']:.2f}")
        col2.metric("Beta", f"{row['beta']:.2f}" if row.get("beta") else "N/A")
        col3.metric(
            "RS vs SPY (3M)",
            f"{row['rs_vs_spy']:+.1f}%" if row.get("rs_vs_spy") is not None else "N/A",
        )
        col4.metric(
            "vs 52w High",
            f"{row['pct_from_52w_high']:+.1f}%" if row.get("pct_from_52w_high") is not None else "N/A",
        )

        col1, col2, col3, col4 = st.columns(4)
        col1.metric(
            "Revenue Growth",
            f"{row['revenue_growth']:+.1f}%" if row.get("revenue_growth") is not None else "N/A",
        )
        col2.metric(
            "Earnings Growth",
            f"{row['earnings_growth']:+.1f}%" if row.get("earnings_growth") is not None else "N/A",
        )
        col3.metric(
            "Days to Earnings",
            str(row["days_to_earnings"]) if row.get("days_to_earnings") is not None else "Unknown",
        )
        col4.metric("Setup Type", row.get("setup_type", "—"))

        st.info(
            f"**Risk Notes:** {row.get('risk_notes', 'Clean')}  ·  "
            f"**Sector:** {row.get('sector', '—')}  ·  "
            f"**Industry:** {row.get('industry', '—')}"
        )

    else:
        st.caption("No tickers match current filters.")

else:
    # Pre-run landing state
    st.info(
        "Configure the screener in the sidebar and click **Run Screener**.\n\n"
        f"Default universe: **{len(DEFAULT_TICKERS)} liquid US stocks** across tech, "
        "financials, healthcare, energy, and consumer sectors."
    )
    with st.expander("Default universe preview"):
        st.code(", ".join(DEFAULT_TICKERS))
