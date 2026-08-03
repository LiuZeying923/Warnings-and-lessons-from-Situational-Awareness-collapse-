"""Core data models: Position and Portfolio."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Direction(str, Enum):
    LONG = "long"
    SHORT = "short"


@dataclass(frozen=True)
class Position:
    """A single position in the portfolio.

    Attributes:
        ticker:           Stock ticker symbol (e.g. "AMD").
        name:             Human-readable company name.
        sector:           Sector classification (e.g. "Semiconductors").
        direction:        "long" or "short".
        shares:           Number of shares (always positive).
        price:            Current market price per share.
        avg_daily_volume: Average daily trading volume in shares.
        volatility:       Annualised return volatility (0.45 = 45%).
        beta:             Beta to the market index (default 1.0).
        is_derivative:    Whether this is a derivative position.
        delta:            Delta for derivatives (1.0 for cash equities).
        notional:         Notional value for derivatives (0 for cash equities).
    """

    ticker: str
    name: str
    sector: str
    direction: Direction
    shares: float
    price: float
    avg_daily_volume: float
    volatility: float
    beta: float = 1.0
    is_derivative: bool = False
    delta: float = 1.0
    notional: float = 0.0

    @property
    def market_value(self) -> float:
        """Absolute market value of the position."""
        if self.is_derivative:
            return abs(self.notional * self.delta)
        return abs(self.shares * self.price)

    @property
    def signed_market_value(self) -> float:
        """Signed market value (negative for shorts)."""
        sign = 1 if self.direction == Direction.LONG else -1
        return sign * self.market_value

    @property
    def effective_shares(self) -> float:
        """Share-equivalent exposure (accounts for derivative delta)."""
        if self.is_derivative:
            return abs(self.notional * self.delta / self.price) if self.price > 0 else 0.0
        return abs(self.shares)

    @property
    def weight_in_adv(self) -> float:
        """Position size as a fraction of average daily volume."""
        if self.avg_daily_volume <= 0:
            return float("inf")
        return self.effective_shares / self.avg_daily_volume


@dataclass
class Portfolio:
    """A portfolio of positions with associated risk parameters.

    Attributes:
        name:                   Portfolio / fund name.
        positions:              List of Position objects.
        nav:                    Net asset value (equity capital).
        cash:                   Cash held outside of positions.
        target_volatility:      Target annualised portfolio volatility.
        maintenance_margin_pct: Maintenance margin requirement fraction.
    """

    name: str
    positions: list[Position]
    nav: float
    cash: float = 0.0
    target_volatility: float = 0.15
    maintenance_margin_pct: float = 0.25

    # ------------------------------------------------------------------ #
    #  Exposure aggregates
    # ------------------------------------------------------------------ #
    @property
    def long_exposure(self) -> float:
        return sum(p.market_value for p in self.positions if p.direction == Direction.LONG)

    @property
    def short_exposure(self) -> float:
        return sum(p.market_value for p in self.positions if p.direction == Direction.SHORT)

    @property
    def gross_exposure(self) -> float:
        return self.long_exposure + self.short_exposure

    @property
    def net_exposure(self) -> float:
        return self.long_exposure - self.short_exposure

    @property
    def gross_leverage(self) -> float:
        return self.gross_exposure / self.nav if self.nav > 0 else float("inf")

    @property
    def net_leverage(self) -> float:
        return self.net_exposure / self.nav if self.nav > 0 else float("inf")

    # ------------------------------------------------------------------ #
    #  Helpers
    # ------------------------------------------------------------------ #
    def get_positions_by_sector(self) -> dict[str, list[Position]]:
        """Group positions by sector."""
        sectors: dict[str, list[Position]] = {}
        for p in self.positions:
            sectors.setdefault(p.sector, []).append(p)
        return sectors

    def get_position_weight(self, position: Position) -> float:
        """Weight of a single position in gross exposure."""
        if self.gross_exposure <= 0:
            return 0.0
        return position.market_value / self.gross_exposure
