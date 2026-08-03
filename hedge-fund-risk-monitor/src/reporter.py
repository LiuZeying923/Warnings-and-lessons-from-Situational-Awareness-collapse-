"""Formatted console output for risk reports."""

from __future__ import annotations

from src.portfolio import Portfolio
from src.risk_modules.leverage_monitor import LeverageReport
from src.risk_modules.concentration_risk import ConcentrationReport
from src.risk_modules.liquidity_stress import LiquidityReport
from src.risk_modules.death_spiral import DeathSpiralReport
from src.risk_modules.backtest_engine import BacktestResult


def _status_icon(breached: bool) -> str:
    return "[!] BREACH" if breached else "[OK]"


def print_portfolio_summary(portfolio: Portfolio) -> None:
    print(f"\n{'='*70}")
    print(f"  Portfolio: {portfolio.name}")
    print(f"{'='*70}")
    print(f"  NAV             : ${portfolio.nav:,.0f}")
    print(f"  Long Exposure   : ${portfolio.long_exposure:,.0f}")
    print(f"  Short Exposure  : ${portfolio.short_exposure:,.0f}")
    print(f"  Gross Exposure  : ${portfolio.gross_exposure:,.0f}")
    print(f"  Net Exposure    : ${portfolio.net_exposure:,.0f}")
    print(f"  Gross Leverage  : {portfolio.gross_leverage:.2f}x")
    print(f"  Net Leverage    : {portfolio.net_leverage:.2f}x")
    print(f"  # Positions     : {len(portfolio.positions)}")
    print(f"{'='*70}")


def print_leverage_report(r: LeverageReport) -> None:
    print(f"\n--- Module 1: Leverage Monitor {_status_icon(r.is_breached)} ---")
    print(f"  Gross Leverage          : {r.gross_leverage:.2f}x")
    print(f"  Net Leverage            : {r.net_leverage:.2f}x")
    print(f"  Portfolio Volatility    : {r.portfolio_volatility:.1%} (annualised)")
    print(f"  Target Volatility       : {r.target_volatility:.1%}")
    print(f"  Dynamic Leverage Cap    : {r.dynamic_leverage_cap:.2f}x  (Target Vol / Realised Vol)")
    print(f"  Hard Cap                : {r.hard_cap:.2f}x")
    if r.is_breached:
        print(f"  EXCESS LEVERAGE         : {r.excess_leverage:.2f}x over cap")
        print(f"  RECOMMENDED DELEVERAGING: ${r.recommended_deleveraging:,.0f}")
    print(f"\n  Per-position breakdown:")
    print(f"  {'Ticker':<12} {'Sector':<18} {'Dir':<6} {'Mkt Value':>14} {'Vol':>6} {'Weight':>8}")
    print(f"  {'-'*12} {'-'*18} {'-'*6} {'-'*14} {'-'*6} {'-'*8}")
    for p in r.per_position:
        print(f"  {p['ticker']:<12} {p['sector']:<18} {p['direction']:<6} "
              f"${p['market_value']:>12,.0f} {p['volatility']:>5.0%} {p['weight_pct']:>7.1f}%")


def print_concentration_report(r: ConcentrationReport) -> None:
    print(f"\n--- Module 2: Concentration Risk {_status_icon(r.is_breached)} ---")
    print(f"  HHI                    : {r.hhi:.4f}  (0=diversified, 1=single position)")
    print(f"  Effective Positions    : {r.effective_positions:.1f}")
    print(f"  Max Sector Risk        : {r.max_sector_risk_pct:.1f}% ({r.max_sector_name})")
    print(f"  Max Single Position    : {r.max_single_position_pct:.1f}% ({r.max_single_position_ticker})")
    if r.is_sector_breached:
        print(f"  [!] Sector concentration breach: {r.max_sector_name} exceeds 30% risk contribution")
    if r.is_position_breached:
        print(f"  [!] Single position breach: {r.max_single_position_ticker} exceeds 15% of gross")
    print(f"\n  Sector breakdown (by risk contribution):")
    print(f"  {'Sector':<18} {'Gross $':>14} {'Weight':>8} {'# Pos':>6} {'Risk %':>8}")
    print(f"  {'-'*18} {'-'*14} {'-'*8} {'-'*6} {'-'*8}")
    for b in r.sector_breakdowns:
        print(f"  {b.sector:<18} ${b.gross_exposure:>12,.0f} {b.weight_pct:>7.1f}% {b.num_positions:>6} {b.risk_contribution_pct:>7.1f}%")


def print_liquidity_report(r: LiquidityReport) -> None:
    print(f"\n--- Module 3: Liquidity Stress Test [{r.scenario.upper()}] {_status_icon(r.is_breached)} ---")
    print(f"  Participation Rate     : {r.participation_rate:.0%} of ADV")
    print(f"  Impact Coefficient     : {r.impact_coefficient:.2f}")
    print(f"  Total Liquidation Cost : ${r.total_liquidation_cost:,.0f}  ({r.cost_as_pct_of_nav:.2f}% of NAV)")
    print(f"  Max Liquidation Days   : {r.max_liquidation_days:.1f}  (worst: {r.worst_position})")
    if r.is_breached:
        print(f"  [!] LIQUIDITY BREACH: exceeds 5-day limit or 2% of NAV")
    print(f"\n  Per-position liquidation costs:")
    print(f"  {'Ticker':<12} {'Dir':<6} {'Mkt Value':>14} {'Liq Days':>10} {'Impact':>8} {'Cost':>14}")
    print(f"  {'-'*12} {'-'*6} {'-'*14} {'-'*10} {'-'*8} {'-'*14}")
    for p in r.per_position:
        print(f"  {p.ticker:<12} {p.direction:<6} ${p.market_value:>12,.0f} "
              f"{p.liquidation_days:>9.1f}d {p.price_impact_pct:>7.1f}% ${p.dollar_cost:>12,.0f}")


def print_death_spiral_report(r: DeathSpiralReport) -> None:
    level_icon = {"GREEN": "[OK]", "YELLOW": "[~]", "RED": "[!]"}.get(r.warning_level, "[?]")
    print(f"\n--- Module 4: Death Spiral Early Warning {level_icon} {r.warning_level} ---")
    m = r.margin_status
    print(f"  Pledged Collateral     : ${m.pledged_collateral:,.0f}")
    print(f"  Maintenance Margin Req : ${m.maintenance_margin_required:,.0f}")
    print(f"  Margin Ratio           : {m.current_margin_ratio:.4f}  (>1 = safe)")
    print(f"  Margin Buffer          : {m.buffer_pct:.1f}% above requirement")
    print(f"  Margin Call Imminent   : {'YES' if m.is_call_imminent else 'No'}")
    print(f"  Feedback Loop Score    : {r.feedback_loop_score:.2f}  (0=safe, 1=critical)")
    print(f"  Warning Level          : {r.warning_level}")
    print(f"\n  Per-position vulnerability (sorted by trigger drop):")
    print(f"  {'Ticker':<12} {'Dir':<6} {'Mkt Value':>14} {'Trigger Drop':>14} {'Short Int':>10}")
    print(f"  {'-'*12} {'-'*6} {'-'*14} {'-'*14} {'-'*10}")
    for p in r.per_position:
        print(f"  {p.ticker:<12} {p.direction:<6} ${p.market_value:>12,.0f} "
              f"{p.trigger_drop_pct:>12.1f}% {p.short_interest_pct:>9.1f}%")
    print(f"\n  Recommendations:")
    for rec in r.recommendations:
        print(f"    - {rec}")


def print_backtest_report(r: BacktestResult) -> None:
    print(f"\n--- Module 5: Backtest with Risk Constraints ---")
    s, b = r.strategy_metrics, r.benchmark_metrics
    print(f"  {'Metric':<25} {'Strategy':>15} {'Benchmark':>15}")
    print(f"  {'-'*25} {'-'*15} {'-'*15}")
    print(f"  {'Total Return':<25} {s.total_return:>14.1%} {b.total_return:>14.1%}")
    print(f"  {'Annual Return':<25} {s.annual_return:>14.1%} {b.annual_return:>14.1%}")
    print(f"  {'Annual Volatility':<25} {s.annual_volatility:>14.1%} {b.annual_volatility:>14.1%}")
    print(f"  {'Sharpe Ratio':<25} {s.sharpe_ratio:>15.2f} {b.sharpe_ratio:>15.2f}")
    print(f"  {'Max Drawdown':<25} {s.max_drawdown:>14.1%} {b.max_drawdown:>14.1%}")
    print(f"  {'# Trades':<25} {s.num_trades:>15} {'':>15}")
    print(f"  {'Slippage Cost':<25} {'$'+f'{s.total_slippage_cost:,.0f}':>15} {'':>15}")
    print(f"  {'Liquidity Cost':<25} {'$'+f'{s.total_liquidity_cost:,.0f}':>15} {'':>15}")
    print(f"\n  Outperforms benchmark : {'YES' if r.outperforms_benchmark else 'NO'}")
    if r.risk_breaches:
        print(f"  Risk-triggered actions ({len(r.risk_breaches)}):")
        for rb in r.risk_breaches:
            print(f"    Day {rb['day']:>4}: {rb['action']}")
    else:
        print(f"  Risk-triggered actions : None (no breaches during backtest)")
