"""
screener.py — Orchestration layer.

Coordinates data fetching → scoring → classification and returns a clean
DataFrame ready for display. Also owns the column definitions for the UI table.
"""

import pandas as pd
from data import fetch_all_tickers, DEFAULT_TICKERS
from scoring import apply_scores
from options_filter import apply_setup_classification


# Columns surfaced in the main results table, in display order
DISPLAY_COLUMNS = [
    "ticker",
    "price",
    "total_score",
    "momentum_score",
    "options_score",
    "fundamental_score",
    "catalyst_score",
    "risk_score",
    "risk_notes",
    "setup_type",
    "revenue_growth",
    "rs_vs_spy",
    "pct_from_52w_high",
    "avg_volume",
    "beta",
    "days_to_earnings",
    "sector",
]


def run_screener(tickers: list = None, progress_callback=None) -> pd.DataFrame:
    """
    Main entry point. Accepts an optional list of tickers; uses DEFAULT_TICKERS
    when none are provided. Returns a scored, classified DataFrame sorted by
    total_score descending.
    """
    if not tickers:
        tickers = DEFAULT_TICKERS

    # Deduplicate and normalise
    seen = set()
    clean = []
    for t in tickers:
        t = t.strip().upper()
        if t and t not in seen:
            seen.add(t)
            clean.append(t)

    df = fetch_all_tickers(clean, progress_callback=progress_callback)
    if df.empty:
        return pd.DataFrame()

    df = apply_scores(df)
    df = apply_setup_classification(df)
    df = df.sort_values("total_score", ascending=False).reset_index(drop=True)
    return df


def get_display_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    Return a UI-friendly copy of the DataFrame:
    - only display columns that exist
    - volume formatted as "X.XM"
    - percentages formatted with a % symbol
    - scores rounded to integers
    """
    cols = [c for c in DISPLAY_COLUMNS if c in df.columns]
    out = df[cols].copy()

    # Volume → human-readable
    if "avg_volume" in out.columns:
        out["avg_volume"] = out["avg_volume"].apply(
            lambda x: f"{x / 1_000_000:.1f}M" if pd.notna(x) and x else "N/A"
        )

    # Percentage columns
    for col in ("revenue_growth", "rs_vs_spy", "pct_from_52w_high"):
        if col in out.columns:
            out[col] = out[col].apply(
                lambda x: f"{x:+.1f}%" if pd.notna(x) else "N/A"
            )

    # Score columns → integers for cleaner display
    score_cols = [
        "total_score", "momentum_score", "options_score",
        "fundamental_score", "catalyst_score", "risk_score",
    ]
    for col in score_cols:
        if col in out.columns:
            out[col] = out[col].apply(lambda x: int(round(x)) if pd.notna(x) else 0)

    return out
