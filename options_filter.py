"""
options_filter.py — Setup-type classification.

Each ticker is labelled with one of four setup types based on score thresholds
and hard liquidity gates. Classification order matters: harder gates are checked
first so the most meaningful label wins.
"""

import pandas as pd


# Thresholds — tweak these to tighten or loosen each category
THRESHOLDS = {
    "illiquid_risk_max": 40,       # risk_score below this → always Avoid
    "illiquid_volume_min": 200_000, # avg_volume below this → always Avoid
    "illiquid_price_min": 5,        # price below this → always Avoid

    "post_earnings_window": (-7, 0),        # days_to_earnings range
    "post_earnings_min_momentum": 55,
    "post_earnings_min_total": 55,

    "swing_options_min_options": 50,        # options_score threshold
    "swing_options_min_total": 55,
    "swing_options_min_momentum": 50,

    "watchlist_min_total": 60,
    "watchlist_min_momentum": 55,
}


def classify_setup(row: pd.Series) -> str:
    """
    Assign a setup type to a single row.

    Priority order:
      1. Avoid / Too Illiquid  — hard gates (liquidity / price)
      2. Post-Earnings Continuation Watch
      3. Swing Options Candidate
      4. Potential 2x Watchlist
      5. Swing Options Candidate (fallback for decent-but-unclassified names)
      6. Avoid (default)
    """
    risk = row.get("risk_score", 0)
    total = row.get("total_score", 0)
    momentum = row.get("momentum_score", 0)
    options = row.get("options_score", 0)
    price = row.get("price", 0)
    avg_vol = row.get("avg_volume", 0)
    dte = row.get("days_to_earnings")

    t = THRESHOLDS

    # ── Hard gates ────────────────────────────────────────────────────────────
    if risk < t["illiquid_risk_max"]:
        return "Avoid / Too Illiquid"
    if price and price < t["illiquid_price_min"]:
        return "Avoid / Too Illiquid"
    if avg_vol and avg_vol < t["illiquid_volume_min"]:
        return "Avoid / Too Illiquid"

    # ── Post-earnings continuation ────────────────────────────────────────────
    lo, hi = t["post_earnings_window"]
    if dte is not None and lo <= dte <= hi:
        if momentum >= t["post_earnings_min_momentum"] and total >= t["post_earnings_min_total"]:
            return "Post-Earnings Continuation Watch"

    # ── Swing options ─────────────────────────────────────────────────────────
    if (
        options >= t["swing_options_min_options"]
        and total >= t["swing_options_min_total"]
        and momentum >= t["swing_options_min_momentum"]
    ):
        return "Swing Options Candidate"

    # ── 2x watchlist ──────────────────────────────────────────────────────────
    if total >= t["watchlist_min_total"] and momentum >= t["watchlist_min_momentum"]:
        return "Potential 2x Watchlist"

    # ── Fallback swing (decent score, not enough momentum for 2x) ─────────────
    if total >= 50 and options >= 45:
        return "Swing Options Candidate"

    return "Avoid / Too Illiquid"


def apply_setup_classification(df: pd.DataFrame) -> pd.DataFrame:
    """Apply setup classification to every row in the DataFrame."""
    df = df.copy()
    df["setup_type"] = df.apply(classify_setup, axis=1)
    return df


def filter_by_setup(df: pd.DataFrame, setup_types: list) -> pd.DataFrame:
    """Return only rows whose setup_type is in the provided list."""
    if not setup_types:
        return df
    return df[df["setup_type"].isin(setup_types)]
