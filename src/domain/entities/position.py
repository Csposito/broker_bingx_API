"""Entidade Position: representa uma posição aberta em um símbolo."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from src.domain.enums import MarginMode, PositionSide
from src.domain.value_objects.money import Money
from src.domain.value_objects.symbol import Symbol


@dataclass(frozen=True, slots=True)
class Position:
    """Snapshot imutável de uma posição aberta (ou recém-fechada)."""

    symbol: Symbol
    side: PositionSide
    quantity: Decimal
    entry_price: Decimal
    mark_price: Decimal
    leverage: int
    margin_mode: MarginMode
    isolated_margin: Money
    unrealized_pnl: Money
    liquidation_price: Decimal | None
    opened_at: datetime
    updated_at: datetime
    raw_metadata: dict = field(default_factory=dict, compare=False, repr=False)

    @property
    def is_open(self) -> bool:
        return self.quantity != 0

    @property
    def notional_value(self) -> Decimal:
        return abs(self.quantity) * self.mark_price

    @property
    def roi_percent(self) -> Decimal:
        if self.isolated_margin.amount == 0:
            return Decimal("0")
        return (self.unrealized_pnl.amount / self.isolated_margin.amount) * Decimal("100")
