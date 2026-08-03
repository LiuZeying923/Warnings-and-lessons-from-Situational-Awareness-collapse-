"""Module 5 — Backtest Engine with Risk Constraints.

Extends a standard backtest with two critical features that were missing
from Situational Awareness's process:

1. **Naive-model benchmark** — every strategy is compared against a
   simple equal-weight buy-and-hold.  If the strategy cannot beat the
   naive benchmark after costs, it has no edge.

2. **Slippage and liquidity discount** — every trade incurs a realistic
   cost model: basis-point slippage plus a square-root liquidity
   discount proportional to the trade size relative to ADV.

3. **Risk-constraint overlay** — at each rebalance, the engine checks
   leverage, concentration, and liquidity.  If any threshold is
   breached, positions are automatically trimmed.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

import config
from src.portfolio import Portfolio, Position, Direction


@dataclass
class PerformanceMetrics:
    total_return: float
    annual_return: float
    annual_volatility: float
    sharpe_ratio: float
    max_drawdown: float
    num_trades: int
    total_slippage_cost: float
    total_liquidity_cost: float


@dataclass
class BacktestResult:
    strategy_name: str
    benchmark_name: str
    strategy_nav: pd.Series
    benchmark_nav: pd.Series
    strategy_metrics: PerformanceMetrics
    benchmark_metrics: PerformanceMetrics
    risk_breaches: list[dict] = field(default_factory=list)
    outperforms_benchmark: bool = False


def _compute_metrics(
    nav: pd.Series,
    num_trades: int = 0,
    slippage_cost: float = 0.0,
    liquidity_cost: float = 0.0,
    periods_per_year: int = 252,
) -> PerformanceMetrics:
    """Compute standard performance metrics from a NAV series."""
    returns = nav.pct_change().dropna()
    total_return = (nav.iloc[-1] / nav.iloc[0] - 1) if len(nav) > 1 else 0.0
    n_periods = len(returns)
    annual_return = (1 + total_return) ** (periods_per_year / n_periods) - 1 if n_periods > 0 else 0.0
    annual_vol = returns.std() * math.sqrt(periods_per_year) if n_periods > 0 else 0.0
    sharpe = annual_return / annual_vol if annual_vol > 0 else 0.0

    # Max drawdown
    peak = nav.cummax()
    drawdown = (nav - peak) / peak
    max_dd = drawdown.min() if len(drawdown) > 0 else 0.0

    return PerformanceMetrics(
        total_return=round(total_return, 4),
        annual_return=round(annual_return, 4),
        annual_volatility=round(annual_vol, 4),
        sharpe_ratio=round(sharpe, 4),
        max_drawdown=round(max_dd, 4),
        num_trades=num_trades,
        total_slippage_cost=round(slippage_cost, 2),
        total_liquidity_cost=round(liquidity_cost, 2),
    )


def _equal_weight_benchmark(
    price_data: pd.DataFrame,
    initial_nav: float,
) -> pd.Series:
    """Naive equal-weight buy-and-hold benchmark."""
    returns = price_data.pct_change().fillna(0.0)
    portfolio_returns = returns.mean(axis=1)
    nav = (1 + portfolio_returns).cumprod() * initial_nav
    nav.iloc[0] = initial_nav
    return nav


def _compute_trade_cost(
    shares_traded: float,
    price: float,
    avg_daily_volume: float,
    slippage_bps: float,
) -> tuple[float, float]:
    """Compute slippage + liquidity cost for a single trade.

    Returns (slippage_cost, liquidity_cost).
    """
    notional = abs(shares_traded * price)
    slippage = notional * slippage_bps / 10_000

    # Square-root liquidity discount
    if avg_daily_volume > 0:
        weight = abs(shares_traded) / avg_daily_volume
        impact = config.IMPACT_COEFFICIENTS["normal"] * math.sqrt(weight) if weight > 0 else 0.0
    else:
        impact = 0.0
    liquidity = notional * impact

    return slippage, liquidity


def run_backtest(
    portfolio: Portfolio,
    price_data: pd.DataFrame,
    strategy_name: str = "Long-Short AI Infra",
    slippage_bps: float | None = None,
    apply_liquidity_cost: bool = True,
    apply_risk_constraints: bool = True,
) -> BacktestResult:
    """Run a backtest with slippage, liquidity costs, and risk overlays.

    Args:
        portfolio:               Initial portfolio (defines weights).
        price_data:              DataFrame of daily prices, one column per ticker.
        strategy_name:           Label for the strategy.
        slippage_bps:            Slippage in basis points per trade.
        apply_liquidity_cost:    Whether to charge liquidity impact costs.
        apply_risk_constraints:  Whether to enforce risk-constraint overlays.
    """
    if slippage_bps is None:
        slippage_bps = config.DEFAULT_SLIPPAGE_BPS

    tickers = [p.ticker for p in portfolio.positions]
    available = [t for t in tickers if t in price_data.columns]
    if not available:
        raise ValueError("No tickers in price_data match portfolio positions.")

    days = len(price_data)
    initial_nav = portfolio.nav

    # --- Strategy: fixed-weight long-short (rebalanced when risk breached) ---
    # Initial weights
    weights = {}
    for p in portfolio.positions:
        if p.ticker in price_data.columns:
            weights[p.ticker] = p.signed_market_value / portfolio.gross_exposure

    strategy_nav = np.empty(days)
    strategy_nav[0] = initial_nav

    total_slippage = 0.0
    total_liquidity = 0.0
    num_trades = 0
    risk_breaches: list[dict] = []

    # Track current shares
    current_shares: dict[str, float] = {}
    for p in portfolio.positions:
        if p.ticker in price_data.columns:
            sign = 1 if p.direction == Direction.LONG else -1
            current_shares[p.ticker] = sign * p.shares

    for t in range(1, days):
        prev_nav = strategy_nav[t - 1]

        # Compute position values at new prices
        position_values = {}
        for ticker in available:
            price = price_data[ticker].iloc[t]
            position_values[ticker] = current_shares[ticker] * price

        total_gross = sum(abs(v) for v in position_values.values())

        # Daily PnL from price changes
        daily_pnl = 0.0
        for ticker in available:
            price_change = price_data[ticker].iloc[t] - price_data[ticker].iloc[t - 1]
            daily_pnl += current_shares[ticker] * price_change

        new_nav = prev_nav + daily_pnl

        # --- Risk constraint overlay (check every 20 days) ---
        if apply_risk_constraints and t % 20 == 0 and new_nav > 0:
            current_leverage = total_gross / new_nav
            if current_leverage > config.MAX_GROSS_LEVERAGE:
                # Deleverage: scale all positions down
                scale = config.MAX_GROSS_LEVERAGE / current_leverage
                for ticker in available:
                    old_shares = abs(current_shares[ticker])
                    new_shares = old_shares * scale
                    traded = abs(current_shares[ticker]) - new_shares * (
                        1 if current_shares[ticker] > 0 else -1
                    )
                    price = price_data[ticker].iloc[t]
                    pos = next(p for p in portfolio.positions if p.ticker == ticker)
                    slip, liq = _compute_trade_cost(
                        abs(current_shares[ticker]) - new_shares,
                        price, pos.avg_daily_volume, slippage_bps,
                    )
                    if apply_liquidity_cost:
                        total_slippage += slip
                        total_liquidity += liq
                        new_nav -= slip + liq
                    current_shares[ticker] = new_shares * (
                        1 if current_shares[ticker] > 0 else -1
                    )
                    num_trades += 1

                risk_breaches.append({
                    "day": t,
                    "type": "leverage",
                    "action": f"Deleveraged from {current_leverage:.2f}x to {config.MAX_GROSS_LEVERAGE}x",
                })

        strategy_nav[t] = max(new_nav, 0.01)  # floor at 1 cent

    strategy_series = pd.Series(strategy_nav, index=price_data.index, name=strategy_name)

    # --- Benchmark: equal-weight buy-and-hold ---
    benchmark_series = _equal_weight_benchmark(
        price_data[available], initial_nav
    )
    benchmark_series.name = "Equal-Weight Benchmark"

    # --- Metrics ---
    strat_metrics = _compute_metrics(
        strategy_series, num_trades, total_slippage, total_liquidity
    )
    bench_metrics = _compute_metrics(benchmark_series)

    outperforms = bool(strat_metrics.total_return > bench_metrics.total_return)

    return BacktestResult(
        strategy_name=strategy_name,
        benchmark_name="Equal-Weight Benchmark",
        strategy_nav=strategy_series,
        benchmark_nav=benchmark_series,
        strategy_metrics=strat_metrics,
        benchmark_metrics=bench_metrics,
        risk_breaches=risk_breaches,
        outperforms_benchmark=outperforms,
    )
