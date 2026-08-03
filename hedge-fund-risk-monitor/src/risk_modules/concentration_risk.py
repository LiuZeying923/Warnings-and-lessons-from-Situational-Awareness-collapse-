"""Module 2 — Concentration Risk Monitor.

Measures how concentrated the portfolio is using:

1. HHI (Herfindahl-Hirschman Index) — 0 = perfectly diversified, 1 = single
   position.  The effective number of positions is 1 / HHI.
2. Sector risk contribution — what fraction of total portfolio risk comes
   from each sector.  If a single sector (e.g. Semiconductors) contributes
   more than MAX_SECTOR_RISK_PCT, a breach is flagged.
3. Single-position cap — no position should exceed MAX_SINGLE_POSITION_PCT
   of gross exposure.

This directly addresses the failure of Situational Awareness, which
placed nearly all of its capital in AI-infrastructure stocks with no
sector diversification.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import config
from src.portfolio import Portfolio, Position, Direction


@dataclass
class SectorBreakdown:
    sector: str
    gross_exposure: float
    weight_pct: float
    num_positions: int
    risk_contribution_pct: float


@dataclass
class ConcentrationReport:
    hhi: float                         # 0..1
    effective_positions: float         # 1 / HHI
    sector_breakdowns: list[SectorBreakdown]
    max_sector_risk_pct: float
    max_sector_name: str
    max_single_position_pct: float
    max_single_position_ticker: str
    is_sector_breached: bool
    is_position_breached: bool
    is_breached: bool


def calculate_hhi(portfolio: Portfolio) -> float:
    """Herfindahl-Hirschman Index for position weights."""
    total = portfolio.gross_exposure
    if total <= 0:
        return 0.0
    return sum((p.market_value / total) ** 2 for p in portfolio.positions)


def _sector_volatility(positions: list[Position]) -> float:
    """Weighted-average volatility for a sector's positions."""
    total_mv = sum(p.market_value for p in positions)
    if total_mv <= 0:
        return 0.0
    return sum(p.volatility * p.market_value for p in positions) / total_mv


def monitor_concentration(portfolio: Portfolio) -> ConcentrationReport:
    """Run the full concentration check and return a report."""
    hhi = calculate_hhi(portfolio)
    effective_n = 1.0 / hhi if hhi > 0 else float("inf")

    # --- Sector analysis ---
    sectors = portfolio.get_positions_by_sector()
    total_risk_weighted = 0.0
    sector_risk: dict[str, float] = {}

    for sector_name, sector_positions in sectors.items():
        sector_mv = sum(p.market_value for p in sector_positions)
        sector_vol = _sector_volatility(sector_positions)
        # Risk contribution proxy: weight × volatility
        risk_contrib = sector_mv * sector_vol
        sector_risk[sector_name] = risk_contrib
        total_risk_weighted += risk_contrib

    breakdowns: list[SectorBreakdown] = []
    max_sector_pct = 0.0
    max_sector_name = ""

    for sector_name, sector_positions in sectors.items():
        sector_mv = sum(p.market_value for p in sector_positions)
        weight_pct = sector_mv / portfolio.gross_exposure * 100 if portfolio.gross_exposure > 0 else 0.0
        risk_pct = sector_risk[sector_name] / total_risk_weighted * 100 if total_risk_weighted > 0 else 0.0

        if risk_pct > max_sector_pct:
            max_sector_pct = risk_pct
            max_sector_name = sector_name

        breakdowns.append(SectorBreakdown(
            sector=sector_name,
            gross_exposure=round(sector_mv, 2),
            weight_pct=round(weight_pct, 2),
            num_positions=len(sector_positions),
            risk_contribution_pct=round(risk_pct, 2),
        ))

    # Sort by risk contribution descending
    breakdowns.sort(key=lambda b: b.risk_contribution_pct, reverse=True)

    # --- Single-position analysis ---
    max_single_pct = 0.0
    max_single_ticker = ""
    for p in portfolio.positions:
        pct = portfolio.get_position_weight(p) * 100
        if pct > max_single_pct:
            max_single_pct = pct
            max_single_ticker = p.ticker

    is_sector_breached = max_sector_pct / 100 > config.MAX_SECTOR_RISK_PCT
    is_position_breached = max_single_pct / 100 > config.MAX_SINGLE_POSITION_PCT

    return ConcentrationReport(
        hhi=round(hhi, 4),
        effective_positions=round(effective_n, 2),
        sector_breakdowns=breakdowns,
        max_sector_risk_pct=round(max_sector_pct, 2),
        max_sector_name=max_sector_name,
        max_single_position_pct=round(max_single_pct, 2),
        max_single_position_ticker=max_single_ticker,
        is_sector_breached=is_sector_breached,
        is_position_breached=is_position_breached,
        is_breached=is_sector_breached or is_position_breached,
    )
