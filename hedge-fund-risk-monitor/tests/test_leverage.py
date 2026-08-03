"""Tests for the leverage monitor module."""

import pytest
from src.portfolio import Portfolio, Position, Direction
from src.risk_modules.leverage_monitor import (
    monitor_leverage,
    calculate_portfolio_volatility,
)


def _make_portfolio(nav=1_000_000, leverage=2.0, vol=0.30):
    """Helper: create a simple 2-position portfolio at a given leverage."""
    target_gross = nav * leverage
    half = target_gross / 2
    return Portfolio(
        name="Test",
        positions=[
            Position("AAA", "Stock A", "Tech", Direction.LONG,
                     shares=half / 100, price=100, avg_daily_volume=1_000_000,
                     volatility=vol, beta=1.2),
            Position("BBB", "Stock B", "Tech", Direction.LONG,
                     shares=half / 100, price=100, avg_daily_volume=1_000_000,
                     volatility=vol, beta=1.0),
        ],
        nav=nav,
    )


def test_gross_leverage_calculated_correctly():
    p = _make_portfolio(nav=1_000_000, leverage=3.0)
    assert abs(p.gross_leverage - 3.0) < 0.01


def test_dynamic_cap_decreases_with_higher_vol():
    low_vol = _make_portfolio(vol=0.10)
    high_vol = _make_portfolio(vol=0.50)
    cap_low = monitor_leverage(low_vol).dynamic_leverage_cap
    cap_high = monitor_leverage(high_vol).dynamic_leverage_cap
    assert cap_low > cap_high


def test_breach_flagged_when_leverage_exceeds_cap():
    # 5x leverage with 40% vol → cap will be ~0.375x, clearly breached
    p = _make_portfolio(nav=1_000_000, leverage=5.0, vol=0.40)
    report = monitor_leverage(p)
    assert report.is_breached is True
    assert report.excess_leverage > 0


def test_no_breach_when_leverage_within_cap():
    # 0.5x leverage with 10% vol → cap will be 1.5x, not breached
    p = _make_portfolio(nav=1_000_000, leverage=0.5, vol=0.10)
    report = monitor_leverage(p)
    assert report.is_breached is False


def test_portfolio_volatility_positive():
    p = _make_portfolio()
    vol = calculate_portfolio_volatility(p)
    assert vol > 0
