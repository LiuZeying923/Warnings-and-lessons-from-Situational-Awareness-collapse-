"""Tests for the death spiral early warning module."""

import pytest
from src.portfolio import Portfolio, Position, Direction
from src.risk_modules.death_spiral import monitor_death_spiral


def _make_safe_portfolio(nav=1_000_000):
    """Low leverage, well-capitalised — should be GREEN."""
    return Portfolio(
        name="Safe",
        positions=[
            Position("A", "A", "Tech", Direction.LONG,
                     shares=2000, price=100, avg_daily_volume=5_000_000,
                     volatility=0.25),
            Position("B", "B", "Energy", Direction.LONG,
                     shares=2000, price=100, avg_daily_volume=5_000_000,
                     volatility=0.20),
        ],
        nav=nav,
        maintenance_margin_pct=0.25,
    )


def _make_dangerous_portfolio(nav=1_000_000):
    """High leverage, concentrated — should be YELLOW or RED."""
    return Portfolio(
        name="Dangerous",
        positions=[
            Position("X", "X", "Tech", Direction.LONG,
                     shares=50_000, price=100, avg_daily_volume=1_000_000,
                     volatility=0.70),
            Position("Y", "Y", "Tech", Direction.LONG,
                     shares=50_000, price=100, avg_daily_volume=1_000_000,
                     volatility=0.65),
        ],
        nav=nav,
        maintenance_margin_pct=0.25,
    )


def test_safe_portfolio_is_green():
    p = _make_safe_portfolio()
    report = monitor_death_spiral(p)
    assert report.warning_level == "GREEN"
    assert report.is_breached is False
    assert report.feedback_loop_score < 0.3


def test_dangerous_portfolio_yellow_or_red():
    p = _make_dangerous_portfolio()
    report = monitor_death_spiral(p)
    assert report.warning_level in ("YELLOW", "RED")


def test_margin_ratio_above_one_for_safe():
    p = _make_safe_portfolio()
    report = monitor_death_spiral(p)
    assert report.margin_status.current_margin_ratio > 1.0
    assert report.margin_status.is_call_imminent is False


def test_recommendations_present():
    p = _make_dangerous_portfolio()
    report = monitor_death_spiral(p)
    assert len(report.recommendations) > 0


def test_trigger_drops_calculated():
    p = _make_safe_portfolio()
    report = monitor_death_spiral(p)
    for pos_risk in report.per_position:
        assert pos_risk.trigger_drop_pct >= 0
