"""Tests for the backtest engine module."""

import numpy as np
import pandas as pd
import pytest
from src.portfolio import Portfolio, Position, Direction
from src.risk_modules.backtest_engine import run_backtest, _compute_metrics, _equal_weight_benchmark


def _make_simple_portfolio(nav=1_000_000):
    return Portfolio(
        name="Test",
        positions=[
            Position("A", "A", "Tech", Direction.LONG,
                     shares=5000, price=100, avg_daily_volume=1_000_000, volatility=0.30),
            Position("B", "B", "Tech", Direction.LONG,
                     shares=5000, price=100, avg_daily_volume=1_000_000, volatility=0.30),
        ],
        nav=nav,
    )


def _make_price_data(tickers, days=60, seed=42):
    rng = np.random.default_rng(seed)
    data = {}
    for t in tickers:
        returns = rng.standard_normal(days) * 0.01 + 0.0002
        prices = 100 * np.exp(np.cumsum(returns))
        data[t] = prices
    return pd.DataFrame(data, index=range(days))


def test_backtest_returns_result():
    p = _make_simple_portfolio()
    prices = _make_price_data(["A", "B"])
    result = run_backtest(p, prices)
    assert result is not None
    assert len(result.strategy_nav) == 60
    assert len(result.benchmark_nav) == 60


def test_strategy_nav_starts_at_initial():
    p = _make_simple_portfolio()
    prices = _make_price_data(["A", "B"])
    result = run_backtest(p, prices)
    assert abs(result.strategy_nav.iloc[0] - p.nav) < 1.0


def test_benchmark_nav_starts_at_initial():
    p = _make_simple_portfolio()
    prices = _make_price_data(["A", "B"])
    result = run_backtest(p, prices)
    assert abs(result.benchmark_nav.iloc[0] - p.nav) < 1.0


def test_metrics_computed():
    p = _make_simple_portfolio()
    prices = _make_price_data(["A", "B"])
    result = run_backtest(p, prices)
    assert result.strategy_metrics.total_return is not None
    assert result.strategy_metrics.sharpe_ratio is not None
    assert result.strategy_metrics.max_drawdown <= 0  # drawdown is non-positive


def test_outperforms_flag_set():
    p = _make_simple_portfolio()
    prices = _make_price_data(["A", "B"])
    result = run_backtest(p, prices)
    assert isinstance(result.outperforms_benchmark, bool)


def test_risk_constraints_trigger_on_high_leverage():
    """With 5x leverage, risk overlay should trigger deleveraging."""
    p = Portfolio(
        name="HighLev",
        positions=[
            Position("A", "A", "Tech", Direction.LONG,
                     shares=25000, price=100, avg_daily_volume=1_000_000, volatility=0.50),
        ],
        nav=500_000,
    )
    prices = _make_price_data(["A"], days=100)
    result = run_backtest(p, prices, apply_risk_constraints=True)
    assert len(result.risk_breaches) > 0


def test_empty_price_data_raises():
    p = _make_simple_portfolio()
    prices = pd.DataFrame()
    with pytest.raises(ValueError, match="No tickers"):
        run_backtest(p, prices)
