"""Sample data: a portfolio modelled on the Situational Awareness fund
and a synthetic price-data generator for backtesting.

The portfolio is inspired by publicly reported 13F filings and press
coverage of Leopold Aschenbrenner's fund.  Numbers are illustrative,
not exact.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .portfolio import Portfolio, Position, Direction


# ----------------------------------------------------------------------- #
#  Sample portfolio — modelled on Situational Awareness (Q1 2026)
# ----------------------------------------------------------------------- #
# NAV ~$13.7 B (13F reported) with ~4x leverage → gross ~$54.8 B.
# We scale down to NAV = $1 B for readability; ratios are preserved.

def build_situational_awareness_portfolio(nav: float = 1_000_000_000.0) -> Portfolio:
    """Build a portfolio that mirrors the reported SA fund structure.

    Long:  AI infrastructure (semiconductors, cloud, energy, BTC miners).
    Short: Traditional software (Adobe).
    Leverage: ~4x gross.
    """
    positions = [
        # --- Semiconductors / Memory ---
        Position("000660.KS", "SK Hynix",        "Semiconductors",  Direction.LONG,
                 shares=4_500_000,  price=145.0,  avg_daily_volume=8_000_000, volatility=0.45, beta=1.3),
        Position("SNDX",      "SanDisk",         "Semiconductors",  Direction.LONG,
                 shares=3_200_000,  price=62.0,   avg_daily_volume=12_000_000, volatility=0.55, beta=1.4),
        Position("MU",        "Micron Technology","Semiconductors", Direction.LONG,
                 shares=5_800_000,  price=95.0,   avg_daily_volume=20_000_000, volatility=0.50, beta=1.35),

        # --- AI Cloud / Compute ---
        Position("NBIS",      "Nebius Group",    "AI Cloud",        Direction.LONG,
                 shares=18_000_000, price=28.0,   avg_daily_volume=15_000_000, volatility=0.70, beta=1.8),
        Position("CRWV",      "CoreWeave",       "AI Cloud",        Direction.LONG,
                 shares=12_000_000, price=42.0,   avg_daily_volume=10_000_000, volatility=0.75, beta=2.0),

        # --- Energy Infrastructure ---
        Position("BE",        "Bloom Energy",    "Energy",          Direction.LONG,
                 shares=8_500_000,  price=18.0,   avg_daily_volume=14_000_000, volatility=0.65, beta=1.5),

        # --- Chip Design / Software Infrastructure ---
        Position("ORCL",      "Oracle",          "Software",        Direction.LONG,
                 shares=3_500_000,  price=160.0,  avg_daily_volume=9_000_000,  volatility=0.35, beta=1.1),
        Position("AMD",       "AMD",             "Semiconductors",  Direction.LONG,
                 shares=4_200_000,  price=135.0,  avg_daily_volume=50_000_000, volatility=0.50, beta=1.6),

        # --- Bitcoin Miners (energy / compute infrastructure) ---
        Position("BTDR",      "Bitdeer",         "BTC Mining",      Direction.LONG,
                 shares=15_000_000, price=11.0,   avg_daily_volume=8_000_000,  volatility=0.85, beta=2.2),
        Position("HIVE",      "HIVE Digital",    "BTC Mining",      Direction.LONG,
                 shares=22_000_000, price=4.5,    avg_daily_volume=6_000_000,  volatility=0.90, beta=2.5),

        # --- Short: Traditional Software ---
        Position("ADBE",      "Adobe",           "Software",        Direction.SHORT,
                 shares=1_800_000,  price=430.0,  avg_daily_volume=3_500_000,  volatility=0.30, beta=1.05),
    ]

    return Portfolio(
        name="Situational Awareness (Reconstructed)",
        positions=positions,
        nav=nav,
        cash=0.0,
        target_volatility=0.15,
        maintenance_margin_pct=0.25,
    )


# ----------------------------------------------------------------------- #
#  Synthetic price-data generator (geometric Brownian motion)
# ----------------------------------------------------------------------- #

def generate_price_history(
    positions: list[Position],
    days: int = 252,
    drift: float = 0.0,
    seed: int | None = 42,
) -> pd.DataFrame:
    """Generate synthetic daily price history for every position.

    Uses geometric Brownian motion with each position's annualised
    volatility.  A shared market factor introduces cross-sectional
    correlation.

    Returns:
        DataFrame indexed by day (0..days-1) with one column per ticker.
    """
    rng = np.random.default_rng(seed)
    dt = 1.0 / 252.0

    # Shared market factor (explains part of the correlation)
    market_shocks = rng.standard_normal(days) * np.sqrt(dt)

    price_data: dict[str, np.ndarray] = {}
    for pos in positions:
        # Idiosyncratic component
        idio_shocks = rng.standard_normal(days) * np.sqrt(dt)
        # Combine: ~60% market, ~40% idiosyncratic (roughly matches beta)
        total_shock = pos.beta * market_shocks * 0.6 + idio_shocks * 0.4
        daily_returns = drift * dt + pos.volatility * total_shock

        prices = np.empty(days)
        prices[0] = pos.price
        for t in range(1, days):
            prices[t] = prices[t - 1] * np.exp(daily_returns[t])

        price_data[pos.ticker] = prices

    df = pd.DataFrame(price_data, index=range(days))
    df.index.name = "day"
    return df


def generate_stress_scenario(
    prices: pd.DataFrame,
    positions: list[Position],
    shock_map: dict[str, float] | None = None,
) -> pd.DataFrame:
    """Apply a one-day shock to prices to simulate a stress event.

    Args:
        prices:     Base price DataFrame (one column per ticker).
        positions:  Position list (to map tickers to sectors).
        shock_map:  Optional dict of {ticker: shock_pct}.  If None,
                     a default AI-crash scenario is applied: AI/semi
                     stocks drop 25-40%, software (shorts) rise 10%.
    """
    if shock_map is None:
        shock_map = {}
        for pos in positions:
            if pos.direction == Direction.LONG:
                if pos.sector in ("Semiconductors", "AI Cloud"):
                    shock_map[pos.ticker] = -0.35
                elif pos.sector == "Energy":
                    shock_map[pos.ticker] = -0.28
                elif pos.sector == "BTC Mining":
                    shock_map[pos.ticker] = -0.40
                else:
                    shock_map[pos.ticker] = -0.15
            else:
                # Short positions' underlyings go UP (bad for shorts)
                shock_map[pos.ticker] = 0.10

    stressed = prices.copy()
    for ticker, shock in shock_map.items():
        if ticker in stressed.columns:
            stressed[ticker] = stressed[ticker] * (1.0 + shock)

    return stressed
