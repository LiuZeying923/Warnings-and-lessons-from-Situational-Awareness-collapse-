"""Tests for the concentration risk module."""

import pytest
from src.portfolio import Portfolio, Position, Direction
from src.risk_modules.concentration_risk import (
    monitor_concentration,
    calculate_hhi,
)


def _make_diversified_portfolio():
    """10 positions across 5 sectors, equal weight, similar volatility."""
    sectors = ["Tech", "Energy", "Health", "Finance", "Consumer"]
    positions = []
    for i, sector in enumerate(sectors):
        for j in range(2):  # 2 positions per sector
            ticker = chr(65 + i * 2 + j)  # A, B, C, ...
            positions.append(
                Position(ticker, ticker, sector, Direction.LONG,
                         shares=100, price=100, avg_daily_volume=1e6, volatility=0.25)
            )
    return Portfolio(
        name="Diversified",
        positions=positions,
        nav=100_000,
    )


def _make_concentrated_portfolio():
    """1 position dominates 90% of gross exposure."""
    return Portfolio(
        name="Concentrated",
        positions=[
            Position("BIG", "Big", "Tech", Direction.LONG, 9000, 100, 1e6, 0.50),
            Position("S1", "Small1", "Tech", Direction.LONG, 100, 100, 1e6, 0.30),
            Position("S2", "Small2", "Energy", Direction.LONG, 100, 100, 1e6, 0.25),
        ],
        nav=100_000,
    )


def test_hhi_zero_for_empty_portfolio():
    p = Portfolio(name="Empty", positions=[], nav=1_000)
    assert calculate_hhi(p) == 0.0


def test_hhi_higher_for_concentrated_portfolio():
    div = _make_diversified_portfolio()
    conc = _make_concentrated_portfolio()
    assert calculate_hhi(conc) > calculate_hhi(div)


def test_effective_positions_reasonable_for_diversified():
    p = _make_diversified_portfolio()
    report = monitor_concentration(p)
    assert report.effective_positions > 7  # should be close to 10


def test_concentrated_portfolio_flags_sector_breach():
    p = _make_concentrated_portfolio()
    report = monitor_concentration(p)
    assert report.is_sector_breached is True


def test_concentrated_portfolio_flags_position_breach():
    p = _make_concentrated_portfolio()
    report = monitor_concentration(p)
    assert report.is_position_breached is True
    assert report.max_single_position_ticker == "BIG"


def test_diversified_portfolio_no_breach():
    p = _make_diversified_portfolio()
    report = monitor_concentration(p)
    assert report.is_breached is False
