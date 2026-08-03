"""Module 4 — Death Spiral Early Warning.

Monitors the self-reinforcing feedback loop that destroyed Situational
Awareness:

    Price drop → margin call → forced selling → further price drop
                → more margin calls → ...

Key metrics tracked:
  1. Margin ratio      — pledged collateral / maintenance margin required.
                         When this approaches 1.0, a margin call is imminent.
  2. Trigger drops     — how much each position must fall before a margin
                         call is triggered.
  3. Feedback score    — a composite 0..1 score indicating how vulnerable
                         the portfolio is to a death spiral.
  4. Short interest    — average short interest across positions (high
                         short interest = more squeeze risk on shorts).

Warning levels:
  GREEN  — feedback score < 0.3, healthy margin buffer
  YELLOW — feedback score 0.3–0.6, margin buffer thinning
  RED    — feedback score > 0.6, margin call imminent
"""

from __future__ import annotations

from dataclasses import dataclass, field

import config
from src.portfolio import Portfolio, Position, Direction


@dataclass
class MarginStatus:
    pledged_collateral: float       # total long market value pledged
    maintenance_margin_required: float
    current_margin_ratio: float     # pledged / required  (>1 = safe)
    buffer_pct: float               # how much cushion above requirement
    is_call_imminent: bool          # ratio < 1.1


@dataclass
class PositionRisk:
    ticker: str
    direction: str
    market_value: float
    volatility: float
    trigger_drop_pct: float         # price drop that triggers margin call
    short_interest_pct: float       # synthetic short interest estimate


@dataclass
class DeathSpiralReport:
    margin_status: MarginStatus
    per_position: list[PositionRisk]
    feedback_loop_score: float      # 0..1
    warning_level: str              # GREEN / YELLOW / RED
    is_breached: bool
    recommendations: list[str] = field(default_factory=list)


def _estimate_short_interest(position: Position) -> float:
    """Rough short-interest proxy: higher for volatile small-caps."""
    base = 0.03
    vol_adjustment = max(0, (position.volatility - 0.3) * 0.15)
    size_adjustment = 0.0
    if position.avg_daily_volume > 0:
        size_ratio = position.effective_shares / position.avg_daily_volume
        if size_ratio > 0.05:
            size_adjustment = 0.02
    return min(0.25, base + vol_adjustment + size_adjustment)


def monitor_death_spiral(portfolio: Portfolio) -> DeathSpiralReport:
    """Run the death-spiral early warning check."""
    maint_pct = portfolio.maintenance_margin_pct

    # --- Margin status ---
    # Pledged collateral = long exposure (shorts provide cash, not collateral,
    # but require margin too; we simplify by using gross exposure as the base)
    pledged = portfolio.long_exposure
    required = portfolio.gross_exposure * maint_pct
    ratio = pledged / required if required > 0 else float("inf")
    buffer = (ratio - 1.0) * 100  # percentage above requirement
    call_imminent = ratio < 1.1

    margin_status = MarginStatus(
        pledged_collateral=round(pledged, 2),
        maintenance_margin_required=round(required, 2),
        current_margin_ratio=round(ratio, 4),
        buffer_pct=round(buffer, 2),
        is_call_imminent=call_imminent,
    )

    # --- Per-position trigger drops ---
    # How much can each long position fall before the portfolio's margin
    # ratio hits 1.0?
    # Simplified: trigger_drop = buffer% / (position's share of total pledged)
    per_pos: list[PositionRisk] = []
    for p in portfolio.positions:
        if p.direction == Direction.LONG and pledged > 0:
            share_of_pledged = p.market_value / pledged
            trigger_drop = buffer / 100 / share_of_pledged if share_of_pledged > 0 else 0.0
        else:
            trigger_drop = 0.0

        si = _estimate_short_interest(p)
        per_pos.append(PositionRisk(
            ticker=p.ticker,
            direction=p.direction.value,
            market_value=round(p.market_value, 2),
            volatility=p.volatility,
            trigger_drop_pct=round(max(0, trigger_drop) * 100, 2),
            short_interest_pct=round(si * 100, 2),
        ))

    # Sort by trigger drop ascending (most vulnerable first)
    per_pos.sort(key=lambda x: x.trigger_drop_pct)

    # --- Feedback loop score (0..1) ---
    # Factors:
    #   1. Margin buffer tightness (lower buffer = higher score)
    #   2. Gross leverage (higher = more vulnerable)
    #   3. Concentration (higher HHI = more vulnerable)
    #   4. Average short interest (higher = more squeeze risk)
    margin_score = max(0, 1 - ratio / 2) if ratio < 2 else 0
    leverage_score = min(1, portfolio.gross_leverage / config.MAX_GROSS_LEVERAGE)
    avg_si = sum(p.short_interest_pct for p in per_pos) / len(per_pos) if per_pos else 0
    si_score = min(1, avg_si / 20)  # 20% SI = max score

    feedback_score = (
        0.40 * margin_score
        + 0.30 * leverage_score
        + 0.15 * si_score
        + 0.15 * margin_score * leverage_score  # interaction term
    )
    feedback_score = min(1.0, feedback_score)

    # --- Warning level ---
    if feedback_score < 0.3:
        level = "GREEN"
    elif feedback_score < 0.6:
        level = "YELLOW"
    else:
        level = "RED"

    is_breached = level == "RED" or call_imminent

    # --- Recommendations ---
    recs: list[str] = []
    if call_imminent:
        recs.append("URGENT: Margin call imminent. Deleverage immediately to restore buffer.")
    if portfolio.gross_leverage > 3:
        recs.append(f"Reduce gross leverage from {portfolio.gross_leverage:.1f}x to under 2x.")
    if ratio < 1.5:
        recs.append("Post additional collateral or cut positions to raise margin ratio above 1.5.")
    if avg_si > config.SHORT_INTEREST_WARNING * 100:
        recs.append(f"High average short interest ({avg_si:.1f}%). Monitor for short squeeze risk.")
    if not recs:
        recs.append("No immediate action required. Continue monitoring.")

    return DeathSpiralReport(
        margin_status=margin_status,
        per_position=per_pos,
        feedback_loop_score=round(feedback_score, 4),
        warning_level=level,
        is_breached=is_breached,
        recommendations=recs,
    )
