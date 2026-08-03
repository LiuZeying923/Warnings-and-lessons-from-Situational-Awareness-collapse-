"""Module 1 — Dynamic Leverage Monitor.

Monitors effective leverage against a volatility-adjusted dynamic cap.

Core formula:
    Max Safe Leverage = Target Volatility / Realised Volatility

When realised vol rises (e.g. during an AI sector sell-off), the
allowable leverage shrinks automatically.  If the fund's actual
gross leverage exceeds this dynamic cap, a breach is flagged.

This directly addresses the failure of Situational Awareness, which
ran ~4x leverage into a rising-volatility environment without an
automatic de-leveraging mechanism.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import config
from src.portfolio import Portfolio, Position, Direction


@dataclass
class LeverageReport:
    gross_leverage: float
    net_leverage: float
    portfolio_volatility: float       # annualised
    target_volatility: float
    dynamic_leverage_cap: float       # Target Vol / Realised Vol
    hard_cap: float                   # regulatory / policy hard cap
    is_breached: bool                 # gross > dynamic cap
    excess_leverage: float            # how far over the cap
    recommended_deleveraging: float   # $ amount of exposure to cut
    per_position: list[dict] = field(default_factory=list)


def _estimate_correlation(p1: Position, p2: Position) -> float:
    """Correlation assumption based on sector and direction."""
    if p1.ticker == p2.ticker:
        return 1.0
    if p1.direction != p2.direction and p1.sector == p2.sector:
        return config.LONG_SHORT_HEDGE_CORR
    if p1.sector == p2.sector:
        return config.SAME_SECTOR_CORR
    return config.CROSS_SECTOR_CORR


def calculate_portfolio_volatility(portfolio: Portfolio) -> float:
    """Estimate annualised portfolio volatility via a correlation matrix.

    Sigma[i][j] = vol_i * vol_j * corr(i, j)
    Portfolio variance = w^T * Sigma * w   (w = signed weight vector)
    """
    positions = portfolio.positions
    n = len(positions)
    if n == 0 or portfolio.gross_exposure <= 0:
        return 0.0

    weights = [p.signed_market_value / portfolio.gross_exposure for p in positions]
    vols = [p.volatility for p in positions]

    variance = 0.0
    for i in range(n):
        for j in range(n):
            corr = _estimate_correlation(positions[i], positions[j])
            variance += weights[i] * weights[j] * vols[i] * vols[j] * corr

    return math.sqrt(abs(variance))


def monitor_leverage(portfolio: Portfolio) -> LeverageReport:
    """Run the full leverage check and return a report."""
    realised_vol = calculate_portfolio_volatility(portfolio)
    target_vol = portfolio.target_volatility

    dynamic_cap = target_vol / realised_vol if realised_vol > 0 else float("inf")
    hard_cap = config.MAX_GROSS_LEVERAGE

    effective_cap = min(dynamic_cap, hard_cap)
    is_breached = portfolio.gross_leverage > effective_cap
    excess = max(0.0, portfolio.gross_leverage - effective_cap)

    # How many dollars of exposure to cut to get back under the cap
    recommended_cut = excess * portfolio.nav if is_breached else 0.0

    per_position = [
        {
            "ticker": p.ticker,
            "sector": p.sector,
            "direction": p.direction.value,
            "market_value": round(p.market_value, 2),
            "volatility": p.volatility,
            "weight_pct": round(portfolio.get_position_weight(p) * 100, 2),
        }
        for p in portfolio.positions
    ]

    return LeverageReport(
        gross_leverage=round(portfolio.gross_leverage, 2),
        net_leverage=round(portfolio.net_leverage, 2),
        portfolio_volatility=round(realised_vol, 4),
        target_volatility=target_vol,
        dynamic_leverage_cap=round(dynamic_cap, 2),
        hard_cap=hard_cap,
        is_breached=is_breached,
        excess_leverage=round(excess, 2),
        recommended_deleveraging=round(recommended_cut, 2),
        per_position=per_position,
    )
