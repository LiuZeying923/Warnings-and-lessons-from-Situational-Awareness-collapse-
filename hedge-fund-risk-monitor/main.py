#!/usr/bin/env python3
"""CLI entry point for the Hedge Fund Extreme Risk Early Warning System.

Usage:
    python main.py                    # Run all 5 modules on the sample portfolio
    python main.py --module leverage   # Run a single module
    python main.py --module all --backtest  # Include backtest
"""

from __future__ import annotations

import argparse
import sys

from src.data_loader import build_situational_awareness_portfolio, generate_price_history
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
from src.risk_modules.liquidity_stress import stress_test_liquidity, run_all_scenarios
from src.risk_modules.death_spiral import monitor_death_spiral
from src.risk_modules.backtest_engine import run_backtest

MODULES = ["leverage", "concentration", "liquidity", "death_spiral", "backtest", "all"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Hedge Fund Extreme Risk Early Warning System"
    )
    parser.add_argument(
        "--module", "-m",
        choices=MODULES,
        default="all",
        help="Which module to run (default: all)",
    )
    parser.add_argument(
        "--nav",
        type=float,
        default=1_000_000_000.0,
        help="Portfolio NAV in dollars (default: 1B)",
    )
    parser.add_argument(
        "--backtest-days",
        type=int,
        default=252,
        help="Number of days for backtest (default: 252)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    portfolio = build_situational_awareness_portfolio(nav=args.nav)

    print_portfolio_summary(portfolio)

    module = args.module

    if module in ("leverage", "all"):
        report = monitor_leverage(portfolio)
        print_leverage_report(report)

    if module in ("concentration", "all"):
        report = monitor_concentration(portfolio)
        print_concentration_report(report)

    if module in ("liquidity", "all"):
        for report in run_all_scenarios(portfolio):
            print_liquidity_report(report)

    if module in ("death_spiral", "all"):
        report = monitor_death_spiral(portfolio)
        print_death_spiral_report(report)

    if module in ("backtest", "all"):
        price_data = generate_price_history(portfolio.positions, days=args.backtest_days)
        result = run_backtest(portfolio, price_data)
        print_backtest_report(result)

    print(f"\n{'='*70}")
    print("  Analysis complete.")
    print(f"{'='*70}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
