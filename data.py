"""
data.py — Market data fetching via yfinance.

Pulls price, volume, moving averages, fundamental metrics, earnings dates,
and relative strength vs. SPY for each ticker. One bad ticker silently returns
None so the rest of the scan continues uninterrupted.
"""

import yfinance as yf
import pandas as pd
from datetime import datetime


# Default scan universe: liquid US names across major sectors
DEFAULT_TICKERS = [
    # Mega-cap tech
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA",
    # High-growth tech
    "AMD", "NFLX", "CRM", "SNOW", "PLTR", "RBLX", "COIN", "SOFI", "UPST",
    "ROKU", "DKNG", "UBER", "ABNB", "DASH", "SPOT", "PINS", "SNAP",
    "ZM", "DOCU", "OKTA", "CRWD", "NET", "DDOG", "MDB", "BILL",
    "APP", "ZS", "PANW", "FTNT", "ANET", "SMCI", "ARM", "AVGO",
    # Semiconductors
    "QCOM", "TXN", "INTC", "MU", "MRVL", "KLAC", "LRCX", "AMAT", "ON",
    # Clean energy
    "ENPH", "SEDG", "FSLR", "RUN",
    # Energy
    "XOM", "CVX", "COP", "SLB", "OXY", "DVN",
    # Financials
    "JPM", "BAC", "GS", "MS", "SCHW",
    # Healthcare / biotech
    "UNH", "LLY", "PFE", "ABBV", "GILD", "AMGN", "BIIB",
    # Consumer
    "HD", "TGT", "WMT", "COST", "NKE", "LULU", "ETSY",
]


def fetch_spy_data() -> pd.DataFrame:
    """Fetch one year of SPY history for relative-strength calculations."""
    try:
        return yf.Ticker("SPY").history(period="1y")
    except Exception as e:
        print(f"[data] SPY fetch failed: {e}")
        return pd.DataFrame()


def _safe_calendar_date(stock: yf.Ticker):
    """
    Extract next earnings date from yfinance calendar object.
    yfinance returns either a dict or a DataFrame depending on version.
    Returns a date object or None.
    """
    try:
        cal = stock.calendar
        if cal is None:
            return None

        # Dict form: {'Earnings Date': [Timestamp, ...], ...}
        if isinstance(cal, dict):
            dates = cal.get("Earnings Date", [])
            if dates:
                return pd.Timestamp(dates[0]).date()

        # DataFrame form (older yfinance)
        if isinstance(cal, pd.DataFrame):
            if "Earnings Date" in cal.index:
                raw = cal.loc["Earnings Date"].values
                if len(raw):
                    return pd.Timestamp(raw[0]).date()
    except Exception:
        pass
    return None


def fetch_ticker_data(ticker: str, spy_data: pd.DataFrame) -> dict | None:
    """
    Fetch all metrics for a single ticker.
    Returns a flat dict of metrics, or None if data is unavailable / insufficient.
    """
    try:
        stock = yf.Ticker(ticker)

        # Need at least 50 days of history for moving averages
        hist = stock.history(period="1y")
        if hist.empty or len(hist) < 50:
            return None

        info = stock.info  # may be slow or throttled; wrapped in try/except below

        current_price = float(hist["Close"].iloc[-1])

        # --- Volume ---
        avg_volume = float(hist["Volume"].rolling(20).mean().iloc[-1])
        current_volume = float(hist["Volume"].iloc[-1])
        volume_ratio = current_volume / avg_volume if avg_volume > 0 else 0.0

        # --- Moving averages ---
        ma20 = float(hist["Close"].rolling(20).mean().iloc[-1])
        ma50 = float(hist["Close"].rolling(50).mean().iloc[-1])
        ma200 = float(hist["Close"].rolling(200).mean().iloc[-1]) if len(hist) >= 200 else None

        # --- 52-week range ---
        high_52w = float(hist["High"].max())
        low_52w = float(hist["Low"].min())
        pct_from_52w_high = ((current_price - high_52w) / high_52w) * 100
        pct_from_52w_low = ((current_price - low_52w) / low_52w) * 100

        # --- ATR approximation (14-day) ---
        hl = hist["High"] - hist["Low"]
        hc = (hist["High"] - hist["Close"].shift()).abs()
        lc = (hist["Low"] - hist["Close"].shift()).abs()
        true_range = pd.concat([hl, hc, lc], axis=1).max(axis=1)
        atr = float(true_range.rolling(14).mean().iloc[-1])
        atr_pct = (atr / current_price) * 100

        # --- Relative strength vs SPY (63-day / ~3-month return delta) ---
        rs_vs_spy = None
        if not spy_data.empty:
            try:
                periods = min(63, len(hist) - 1, len(spy_data) - 1)
                ticker_ret = (hist["Close"].iloc[-1] / hist["Close"].iloc[-periods] - 1) * 100
                spy_ret = (spy_data["Close"].iloc[-1] / spy_data["Close"].iloc[-periods] - 1) * 100
                rs_vs_spy = float(ticker_ret - spy_ret)
            except Exception:
                pass

        # --- Fundamental fields from info dict ---
        market_cap = info.get("marketCap")
        beta = info.get("beta")

        # yfinance returns ratios (e.g. 0.25 = 25%); convert to percentage
        revenue_growth = info.get("revenueGrowth")
        if revenue_growth is not None:
            revenue_growth = revenue_growth * 100

        earnings_growth = info.get("earningsGrowth")
        if earnings_growth is not None:
            earnings_growth = earnings_growth * 100

        profit_margin = info.get("profitMargins")
        if profit_margin is not None:
            profit_margin = profit_margin * 100

        gross_margin = info.get("grossMargins")
        if gross_margin is not None:
            gross_margin = gross_margin * 100

        sector = info.get("sector", "Unknown")
        industry = info.get("industry", "Unknown")
        target_price = info.get("targetMeanPrice")
        analyst_count = info.get("numberOfAnalystOpinions")

        # --- Earnings date ---
        earnings_date = _safe_calendar_date(stock)
        days_to_earnings = None
        if earnings_date is not None:
            try:
                days_to_earnings = (earnings_date - datetime.now().date()).days
            except Exception:
                pass

        # --- Options availability ---
        has_options = False
        try:
            has_options = len(stock.options) > 0
        except Exception:
            pass

        return {
            "ticker": ticker,
            "price": round(current_price, 2),
            "market_cap": market_cap,
            "beta": round(beta, 2) if beta is not None else None,
            "avg_volume": avg_volume,
            "current_volume": current_volume,
            "volume_ratio": round(volume_ratio, 2),
            "ma20": round(ma20, 2),
            "ma50": round(ma50, 2),
            "ma200": round(ma200, 2) if ma200 else None,
            "high_52w": round(high_52w, 2),
            "low_52w": round(low_52w, 2),
            "pct_from_52w_high": round(pct_from_52w_high, 2),
            "pct_from_52w_low": round(pct_from_52w_low, 2),
            "atr": round(atr, 2),
            "atr_pct": round(atr_pct, 2),
            "rs_vs_spy": round(rs_vs_spy, 2) if rs_vs_spy is not None else None,
            "revenue_growth": round(revenue_growth, 2) if revenue_growth is not None else None,
            "earnings_growth": round(earnings_growth, 2) if earnings_growth is not None else None,
            "profit_margin": round(profit_margin, 2) if profit_margin is not None else None,
            "gross_margin": round(gross_margin, 2) if gross_margin is not None else None,
            "earnings_date": earnings_date,
            "days_to_earnings": days_to_earnings,
            "has_options": has_options,
            "sector": sector,
            "industry": industry,
            "target_price": target_price,
            "analyst_count": analyst_count,
        }

    except Exception as e:
        print(f"[data] {ticker} failed: {e}")
        return None


def fetch_all_tickers(tickers: list, progress_callback=None) -> pd.DataFrame:
    """
    Fetch data for every ticker in the list. Skips failures silently.
    progress_callback(current_index, total, current_ticker) is called each iteration.
    """
    spy_data = fetch_spy_data()
    results = []

    for i, ticker in enumerate(tickers):
        if progress_callback:
            progress_callback(i, len(tickers), ticker)

        row = fetch_ticker_data(ticker.strip().upper(), spy_data)
        if row is not None:
            results.append(row)

    return pd.DataFrame(results) if results else pd.DataFrame()
