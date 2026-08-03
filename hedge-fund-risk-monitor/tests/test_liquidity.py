"""Tests for the liquidity stress test module."""

import pytest
from src.portfolio import Portfolio, Position, Direction
from src.risk_modules.liquidity_stress import (
    stress_test_liquidity,
    run_all_scenarios,
)


def _make_liquid_portfolio(nav=1_000_000):
    """Positions that are small relative to ADV — easy to liquidate."""
    return Portfolio(
        name="Liquid",
        positions=[
            Position("LIQ1", "Liquid1", "Tech", Direction.LONG,
                     shares=1000, price=100, avg_daily_volume=10_000_000,
                     volatility=0.30),
            Position("LIQ2", "Liquid2", "Tech", Direction.LONG,
                     shares=2000, price=50, avg_daily_volume=5_000_000,
                     volatility=0.35),
        ],
        nav=nav,
    )


def _make_illiquid_portfolio(nav=1_000_000):
    """Position that is huge relative to ADV — hard to liquidate."""
    return Portfolio(
        name="Illiquid",
        positions=[
            Position("ILLIQ", "Illiquid", "Tech", Direction.LONG,
                     shares=5_000_000, price=100, avg_daily_volume=500_000,
                     volatility=0.60),
        ],
        nav=nav,
    )


def test_invalid_scenario_raises():
    p = _make_liquid_portfolio()
    with pytest.raises(ValueError, match="Unknown scenario"):
        stress_test_liquidity(p, scenario="nonexistent")


def test_crisis_more_severe_than_normal():
    p = _make_illiquid_portfolio()
    normal = stress_test_liquidity(p, "normal")
    crisis = stress_test_liquidity(p, "crisis")
    assert crisis.total_liquidation_cost > normal.total_liquidation_cost
    assert crisis.max_liquidation_days > normal.max_liquidation_days


def test_liquid_portfolio_no_breach_in_normal():
    p = _make_liquid_portfolio()
    report = stress_test_liquidity(p, "normal")
    assert report.is_breached is False


def test_illiquid_portfolio_breaches_in_crisis():
    p = _make_illiquid_portfolio()
    report = stress_test_liquidity(p, "crisis")
    assert report.is_breached is True


def test_run_all_scenarios_returns_three():
    p = _make_liquid_portfolio()
    reports = run_all_scenarios(p)
    assert len(reports) == 3
    scenarios = {r.scenario for r in reports}
    assert scenarios == {"normal", "stressed", "crisis"}
