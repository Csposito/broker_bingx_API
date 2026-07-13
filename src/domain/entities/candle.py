"""Entidade de candle (OHLCV) para dados de mercado históricos/streaming."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from src.domain.enums import KlineInterval
from src.domain.value_objects.symbol import Symbol


@dataclass(frozen=True, slots=True)
class Candle:
    """Representa um candle OHLCV para um intervalo de tempo específico."""

    symbol: Symbol
    interval: KlineInterval
    open_time: datetime
    close_time: datetime
    open_price: Decimal
    high_price: Decimal
    low_price: Decimal
    close_price: Decimal
    volume: Decimal
    is_closed: bool = True
