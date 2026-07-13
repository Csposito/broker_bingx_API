"""Entidade de cotação instantânea (ticker) de um símbolo."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from src.domain.value_objects.symbol import Symbol


@dataclass(frozen=True, slots=True)
class Ticker:
    """Representa o estado de preço mais recente de um símbolo."""

    symbol: Symbol
    last_price: Decimal
    bid_price: Decimal
    ask_price: Decimal
    high_24h: Decimal
    low_24h: Decimal
    volume_24h: Decimal
    timestamp: datetime

    @property
    def spread(self) -> Decimal:
        return self.ask_price - self.bid_price
