"""
scoring.py — All scoring models, each returning 0–100.

Five sub-scores feed into a weighted composite (total_score):
  momentum      30%  — price action, relative strength, volume
  options_score 25%  — suitability for options trading
  fundamentals  20%  — revenue/earnings growth, margins
  catalyst      15%  — earnings proximity, sector theme
  risk          10%  — safety qualifier (higher = safer)
"""

import pandas as pd


# ─────────────────────────────────────────────────────────────────────────────
# Individual scoring functions
# ─────────────────────────────────────────────────────────────────────────────

def score_fundamentals(row: pd.Series) -> float:
    """Fundamental acceleration: revenue growth, earnings growth, profitability."""
    score = 50  # neutral baseline

    rev = row.get("revenue_growth")
    if rev is not None:
        if rev > 50:
            score += 25
        elif rev > 30:
            score += 20
        elif rev > 20:
            score += 15
        elif rev > 10:
            score += 10
        elif rev > 0:
            score += 5
        elif rev < -10:
            score -= 15
        elif rev < 0:
            score -= 5

    earn = row.get("earnings_growth")
    if earn is not None:
        if earn > 50:
            score += 15
        elif earn > 25:
            score += 10
        elif earn > 10:
            score += 5
        elif earn < -10:
            score -= 10

    margin = row.get("profit_margin")
    if margin is not None:
        if margin > 20:
            score += 10
        elif margin > 10:
            score += 5
        elif margin < 0:
            score -= 10

    return max(0.0, min(100.0, score))


def score_momentum(row: pd.Series) -> float:
    """
    Price momentum: alignment with moving averages, RS vs SPY,
    nearness to 52-week high, volume expansion.
    """
    score = 0.0
    price = row.get("price")
    if not price:
        return 0.0

    # Moving average alignment (35 pts)
    if row.get("ma20") and price > row["ma20"]:
        score += 12
    if row.get("ma50") and price > row["ma50"]:
        score += 13
    if row.get("ma200") and price > row["ma200"]:
        score += 10

    # Relative strength vs SPY 3-month (25 pts)
    rs = row.get("rs_vs_spy")
    if rs is not None:
        if rs > 20:
            score += 25
        elif rs > 10:
            score += 20
        elif rs > 5:
            score += 15
        elif rs > 0:
            score += 10
        elif rs > -5:
            score += 5

    # Proximity to 52-week high (25 pts) — closer = stronger trend
    pct_high = row.get("pct_from_52w_high")
    if pct_high is not None:
        if pct_high > -5:
            score += 25
        elif pct_high > -10:
            score += 20
        elif pct_high > -20:
            score += 15
        elif pct_high > -30:
            score += 10
        elif pct_high > -40:
            score += 5

    # Volume expansion (15 pts)
    vol_ratio = row.get("volume_ratio")
    if vol_ratio is not None:
        if vol_ratio > 2.0:
            score += 15
        elif vol_ratio > 1.5:
            score += 10
        elif vol_ratio > 1.2:
            score += 7
        elif vol_ratio > 1.0:
            score += 5

    return max(0.0, min(100.0, score))


def score_options(row: pd.Series) -> float:
    """
    Options suitability: price range, average daily volume, options availability,
    and daily ATR range (needs movement but not chaos).
    """
    score = 0.0
    price = row.get("price", 0)
    avg_vol = row.get("avg_volume", 0)
    has_options = row.get("has_options", False)

    # Options listed (25 pts)
    if has_options:
        score += 25

    # Price range — sweet spot $20–$150 for smaller accounts (30 pts)
    if 20 <= price <= 150:
        score += 30
    elif 10 <= price < 20 or 150 < price <= 300:
        score += 20
    elif price > 300:
        score += 10  # tradeable but expensive contracts
    else:
        score -= 20  # sub-$10 / penny — wide spreads, low OI

    # Average daily volume (35 pts)
    if avg_vol:
        avg_vol_m = avg_vol / 1_000_000
        if avg_vol_m > 5:
            score += 35
        elif avg_vol_m > 2:
            score += 25
        elif avg_vol_m > 1:
            score += 15
        elif avg_vol_m > 0.5:
            score += 5
        else:
            score -= 20  # too illiquid for options

    # ATR % — need daily movement to make options viable (10 pts)
    atr_pct = row.get("atr_pct", 0)
    if atr_pct:
        if 2 <= atr_pct <= 5:
            score += 10  # ideal daily range
        elif atr_pct > 5:
            score += 5  # moveable but wide spreads likely
        elif atr_pct < 1:
            score -= 5  # too dead for options

    return max(0.0, min(100.0, score))


def score_catalyst(row: pd.Series) -> float:
    """
    Catalyst potential: earnings timing and sector theme alignment.
    14-day pre-earnings window scores highest (options premium expansion).
    """
    score = 40.0  # baseline — most stocks have some catalyst eventually

    dte = row.get("days_to_earnings")
    if dte is not None:
        if 7 < dte <= 14:
            score += 40  # prime pre-earnings setup window
        elif 0 < dte <= 7:
            score += 30  # imminent — higher gamma risk
        elif 14 < dte <= 30:
            score += 20  # setup building
        elif 30 < dte <= 60:
            score += 10
        elif dte > 60:
            score += 3
        elif -5 <= dte <= 0:
            score += 20  # fresh post-earnings continuation
        elif -15 <= dte < -5:
            score += 10

    # Hot sector / theme bonus
    sector = (row.get("sector") or "").lower()
    industry = (row.get("industry") or "").lower()
    combined = sector + " " + industry

    hot_themes = [
        "technology", "semiconductor", "software", "artificial intelligence",
        "cloud", "cybersecurity", "biotechnology", "healthcare technology",
        "electric vehicle", "clean energy", "defense", "aerospace",
    ]
    if any(t in combined for t in hot_themes):
        score += 10

    # Analyst coverage as signal quality indicator
    if (row.get("analyst_count") or 0) > 10:
        score += 5

    return max(0.0, min(100.0, score))


def score_risk(row: pd.Series) -> float:
    """
    Risk score — HIGHER means SAFER. Deductions for known red flags.
    Used as a qualifier: low risk scores gate certain setup classifications.
    """
    score = 100.0

    price = row.get("price", 0)
    avg_vol = row.get("avg_volume", 0)
    beta = row.get("beta")
    atr_pct = row.get("atr_pct", 0)
    market_cap = row.get("market_cap")

    # Penny / low-priced stock
    if price < 5:
        score -= 40
    elif price < 10:
        score -= 20

    # Thin average volume
    if avg_vol:
        avg_vol_m = avg_vol / 1_000_000
        if avg_vol_m < 0.1:
            score -= 40
        elif avg_vol_m < 0.5:
            score -= 20
        elif avg_vol_m < 1.0:
            score -= 10

    # High beta penalty
    if beta:
        if beta > 3.0:
            score -= 25
        elif beta > 2.5:
            score -= 15
        elif beta > 2.0:
            score -= 5

    # Extreme daily volatility
    if atr_pct:
        if atr_pct > 8:
            score -= 20
        elif atr_pct > 6:
            score -= 10

    # Micro-cap liquidity risk
    if market_cap:
        cap_b = market_cap / 1_000_000_000
        if cap_b < 0.1:
            score -= 30
        elif cap_b < 0.5:
            score -= 15
        elif cap_b < 1.0:
            score -= 5

    return max(0.0, min(100.0, score))


def get_risk_notes(row: pd.Series) -> str:
    """Human-readable summary of the main risk flags for a ticker."""
    notes = []

    price = row.get("price", 0)
    avg_vol = row.get("avg_volume", 0)
    beta = row.get("beta")
    atr_pct = row.get("atr_pct", 0)
    market_cap = row.get("market_cap")

    if price and price < 5:
        notes.append("Penny stock")
    elif price and price < 10:
        notes.append("Low-priced")

    if avg_vol:
        avg_vol_m = avg_vol / 1_000_000
        if avg_vol_m < 0.5:
            notes.append("Thin volume")
        elif avg_vol_m < 1.0:
            notes.append("Low volume")

    if beta and beta > 2.5:
        notes.append(f"High beta ({beta:.1f})")

    if atr_pct and atr_pct > 6:
        notes.append(f"Extreme ATR ({atr_pct:.1f}%/day)")

    if market_cap:
        cap_b = market_cap / 1_000_000_000
        if cap_b < 0.5:
            notes.append("Micro-cap")

    return " | ".join(notes) if notes else "Clean"


# ─────────────────────────────────────────────────────────────────────────────
# Composite scorer
# ─────────────────────────────────────────────────────────────────────────────

def calculate_total_score(row: pd.Series) -> float:
    """Weighted composite of all five sub-scores."""
    return round(
        row.get("momentum_score", 50) * 0.30
        + row.get("options_score", 50) * 0.25
        + row.get("fundamental_score", 50) * 0.20
        + row.get("catalyst_score", 50) * 0.15
        + row.get("risk_score", 50) * 0.10,
        1,
    )


def apply_scores(df: pd.DataFrame) -> pd.DataFrame:
    """Apply all scoring functions to a DataFrame of raw stock data."""
    df = df.copy()
    df["fundamental_score"] = df.apply(score_fundamentals, axis=1)
    df["momentum_score"] = df.apply(score_momentum, axis=1)
    df["options_score"] = df.apply(score_options, axis=1)
    df["catalyst_score"] = df.apply(score_catalyst, axis=1)
    df["risk_score"] = df.apply(score_risk, axis=1)
    df["risk_notes"] = df.apply(get_risk_notes, axis=1)
    df["total_score"] = df.apply(calculate_total_score, axis=1)
    return df
