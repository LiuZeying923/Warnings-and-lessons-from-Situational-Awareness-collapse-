#!/usr/bin/env python3
"""End-to-end demo: analysing the Situational Awareness fund blow-up.

This script recreates the reported portfolio of Leopold Aschenbrenner's
Situational Awareness fund and runs every risk module to show which
warnings would have fired *before* the collapse.

Run:
    python examples/situational_awareness_analysis.py
"""

from __future__ import annotations

import sys
import os

# Allow running from the examples/ directory
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.data_loader import (
    build_situational_awareness_portfolio,
    generate_price_history,
    generate_stress_scenario,
)
from src.portfolio import Portfolio
from src.reporter import (
    print_portfolio_summary,
    print_leverage_report,
    print_concentration_report,
    print_liquidity_report,
    print_death_spiral_report,
    print_backtest_report,
)
from src.risk_modules.leverage_monitor import monitor_leverage
from src.risk_modules.concentration_risk import monitor_concentration
from src.risk_modules.liquidity_stress import run_all_scenarios
from src.risk_modules.death_spiral import monitor_death_spiral
from src.risk_modules.backtest_engine import run_backtest


def main() -> int:
    print("=" * 70)
    print("  SITUATIONAL AWARENESS — EXTREME RISK ANALYSIS")
    print("  Reconstructing the portfolio that blew up in July 2026")
    print("=" * 70)

    portfolio = build_situational_awareness_portfolio(nav=1_000_000_000.0)
    print_portfolio_summary(portfolio)

    # ---- Module 1: Leverage ----
    lev = monitor_leverage(portfolio)
    print_leverage_report(lev)

    # ---- Module 2: Concentration ----
    conc = monitor_concentration(portfolio)
    print_concentration_report(conc)

    # ---- Module 3: Liquidity (all 3 scenarios) ----
    for liq in run_all_scenarios(portfolio):
        print_liquidity_report(liq)

    # ---- Module 4: Death Spiral ----
    ds = monitor_death_spiral(portfolio)
    print_death_spiral_report(ds)

    # ---- Module 5: Backtest under normal and stressed conditions ----
    print("\n" + "=" * 70)
    print("  BACKTEST: Normal market conditions (252 days)")
    print("=" * 70)
    price_data = generate_price_history(portfolio.positions, days=252, drift=0.05)
    bt_normal = run_backtest(portfolio, price_data, strategy_name="LS AI Infra (Normal)")
    print_backtest_report(bt_normal)

    print("\n" + "=" * 70)
    print("  BACKTEST: Stress scenario (AI crash + short squeeze)")
    print("=" * 70)
    stressed_prices = generate_stress_scenario(price_data, portfolio.positions)
    bt_stress = run_backtest(
        portfolio, stressed_prices,
        strategy_name="LS AI Infra (Stress)",
    )
    print_backtest_report(bt_stress)

    # ---- Summary ----
    print("\n" + "=" * 70)
    print("  RISK SUMMARY")
    print("=" * 70)
    print(f"  Leverage breach     : {'YES' if lev.is_breached else 'No'}")
    print(f"  Concentration breach: {'YES' if conc.is_breached else 'No'}")
    print(f"  Liquidity breach    : {'YES' if any(r.is_breached for r in run_all_scenarios(portfolio)) else 'No'}")
    print(f"  Death spiral level  : {ds.warning_level}")
    print(f"  Backtest (stress)   : {'SURVIVED' if bt_stress.strategy_metrics.max_drawdown > -0.50 else 'BLOWN UP'}")
    print(f"    Max drawdown      : {bt_stress.strategy_metrics.max_drawdown:.1%}")
    print()
    print("  KEY TAKEAWAY:")
    print("  This portfolio would have triggered MULTIPLE risk warnings")
    print("  before the actual blow-up. A systematic risk monitor would")
    print("  have flagged leverage, concentration, and liquidity issues")
    print("  well in advance of the July 2026 collapse.")
    print("=" * 70 + "\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
