"""Module 3 — Liquidity Stress Test.

Simulates forced liquidation under three market-depth scenarios:
  - normal:  10% participation rate, low impact
  - stressed: 5% participation rate, moderate impact
  - crisis:   2% participation rate, severe impact

For each position we estimate:
  1. Liquidation days  = effective_shares / (ADV × participation_rate)
  2. Price impact (%)  = impact_coeff × sqrt(weight_in_ADV)
  3. Dollar cost       = market_value × price_impact

The crisis scenario mirrors what happened to Situational Awareness:
the fund was forced to sell its entire public book at a >10% discount
because the market could not absorb the positions at prevailing prices.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import config
from src.portfolio import Portfolio, Position, Direction


@dataclass
class PositionLiquidation:
    ticker: str
    direction: str
    market_value: float
    effective_shares: float
    adv: float
    liquidation_days: float
    price_impact_pct: float
    dollar_cost: float


@dataclass
class LiquidityReport:
    scenario: str
    participation_rate: float
    impact_coefficient: float
    total_liquidation_cost: float
    cost_as_pct_of_nav: float
    max_liquidation_days: float
    worst_position: str
    per_position: list[PositionLiquidation] = field(default_factory=list)
    is_breached: bool = False


def stress_test_liquidity(
    portfolio: Portfolio,
    scenario: str = "stressed",
) -> LiquidityReport:
    """Run a liquidation stress test for the given scenario.

    Args:
        portfolio: The portfolio to test.
        scenario:  One of "normal", "stressed", "crisis".
    """
    if scenario not in config.PARTICIPATION_RATES:
        raise ValueError(
            f"Unknown scenario '{scenario}'. "
            f"Choose from {list(config.PARTICIPATION_RATES)}."
        )

    participation = config.PARTICIPATION_RATES[scenario]
    impact_coeff = config.IMPACT_COEFFICIENTS[scenario]

    per_pos: list[PositionLiquidation] = []
    total_cost = 0.0
    max_days = 0.0
    worst_ticker = ""

    for p in portfolio.positions:
        shares = p.effective_shares
        daily_capacity = p.avg_daily_volume * participation
        liq_days = shares / daily_capacity if daily_capacity > 0 else float("inf")

        # Square-root market impact model
        weight_in_adv = p.weight_in_adv
        impact_pct = impact_coeff * math.sqrt(weight_in_adv) if weight_in_adv > 0 else 0.0
        dollar_cost = p.market_value * impact_pct

        per_pos.append(PositionLiquidation(
            ticker=p.ticker,
            direction=p.direction.value,
            market_value=round(p.market_value, 2),
            effective_shares=round(shares, 0),
            adv=p.avg_daily_volume,
            liquidation_days=round(liq_days, 2),
            price_impact_pct=round(impact_pct * 100, 2),
            dollar_cost=round(dollar_cost, 2),
        ))

        total_cost += dollar_cost
        if liq_days > max_days:
            max_days = liq_days
            worst_ticker = p.ticker

    cost_pct = total_cost / portfolio.nav * 100 if portfolio.nav > 0 else float("inf")

    # Sort by dollar cost descending
    per_pos.sort(key=lambda x: x.dollar_cost, reverse=True)

    is_breached = (
        max_days > config.MAX_LIQUIDATION_DAYS
        or cost_pct / 100 > config.MAX_LIQUIDITY_COST_PCT
    )

    return LiquidityReport(
        scenario=scenario,
        participation_rate=participation,
        impact_coefficient=impact_coeff,
        total_liquidation_cost=round(total_cost, 2),
        cost_as_pct_of_nav=round(cost_pct, 2),
        max_liquidation_days=round(max_days, 2),
        worst_position=worst_ticker,
        per_position=per_pos,
        is_breached=is_breached,
    )


def run_all_scenarios(portfolio: Portfolio) -> list[LiquidityReport]:
    """Run all three stress scenarios and return the reports."""
    return [stress_test_liquidity(portfolio, s) for s in ("normal", "stressed", "crisis")]
