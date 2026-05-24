# Institutional Stock Screener

A Python + Streamlit screener that flags two types of setups from a universe of liquid US stocks:

- **Potential 2x Watchlist** — High-conviction momentum + fundamental names suitable for multi-month holds
- **Swing Options Candidate** — Liquid, optionable names suited for 2–6 week directional plays

---

## Quick Start

```bash
cd stock_screener

# Recommended: create a virtual environment
python -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows

pip install -r requirements.txt

streamlit run app.py
```

The app opens in your browser at `http://localhost:8501`.

---

## Project Structure

```
stock_screener/
├── app.py              Streamlit UI — sidebar config, results table, detail view
├── data.py             yfinance data fetching — one ticker at a time, SPY relative strength
├── scoring.py          Five scoring models (0–100 each)
├── options_filter.py   Setup-type classification logic and thresholds
├── screener.py         Orchestration — ties fetch → score → classify together
├── requirements.txt
└── README.md
```

---

## Scoring Model

| Sub-score | Weight | Key inputs |
|---|---|---|
| Momentum | **30%** | Price vs 20/50/200-day MAs · RS vs SPY (3-month) · 52w high proximity · volume ratio |
| Options Fit | **25%** | Price $10–$300 · avg daily vol >1M · options listed · ATR % |
| Fundamentals | **20%** | Revenue growth · earnings growth · profit margins |
| Catalyst | **15%** | Days to next earnings · post-earnings window · sector theme |
| Risk (↑ = safer) | **10%** | Penalises penny stocks · thin volume · beta >2.5 · extreme ATR · micro-cap |

Total score = weighted composite, 0–100.

---

## Setup Types

| Label | What it means |
|---|---|
| 🟢 Potential 2x Watchlist | Total ≥ 60 + momentum ≥ 55. Best candidates for multi-month holds. |
| 🔵 Swing Options Candidate | Options score ≥ 50 + total ≥ 55 + momentum ≥ 50. 2–6 week plays. |
| 🟡 Post-Earnings Continuation | Reported within the last 7 days and momentum still strong. |
| 🔴 Avoid / Too Illiquid | Fails hard gates: vol <200K, price <$5, or risk score <40. |

---

## Using Custom Tickers

1. In the sidebar, select **Custom Tickers**
2. Paste tickers separated by commas or line breaks
3. Click **Run Screener**

One bad ticker (delisted, typo, no options data) will be silently skipped — the rest continue normally.

---

## Data Source & Limitations

All data comes from **[yfinance](https://github.com/ranaroussi/yfinance)** (free, no API key needed):

- Prices and volume may have a 15-minute delay
- Fundamental data (revenue growth, margins) is sourced from the `info` dict — quality varies by ticker
- Earnings dates are best-effort; may be missing for smaller names
- Options availability check confirms listed expiries exist, not that OI is high

Scanning 60 tickers takes roughly 60–90 seconds.

---

## Upgrade Path (v2+)

Once the MVP is validated, the highest-leverage upgrades are:

### Paid data sources
| Source | What it adds |
|---|---|
| **Polygon.io** | Real-time quotes, full options chain with bid/ask and greeks, tick data |
| **Unusual Whales / Market Chameleon** | Unusual options flow, IV rank, put/call skew |
| **Intrinio / Quandl** | Clean institutional-grade fundamentals, analyst estimate revisions |

### Feature upgrades
- **Options chain analysis** — IV rank, bid/ask spread quality, open interest filter, put/call ratio
- **Earnings transcript NLP** — sentiment scoring from management commentary
- **Alert automation** — Email / SMS / Slack when a setup crosses a score threshold
- **Watchlist persistence** — Save setups to SQLite or a CSV; track score changes over time
- **Backtesting module** — Validate scoring model against historical forward returns
- **Live scanning** — WebSocket feed + auto-refresh dashboard
- **Portfolio overlay** — Flag when current holdings show deteriorating scores
