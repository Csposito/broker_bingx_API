"""Entidade Order: representa uma ordem no seu estado atual na corretora."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from src.domain.enums import OrderSide, OrderStatus, OrderType, PositionSide, TimeInForce
from src.domain.value_objects.symbol import Symbol


@dataclass(frozen=True, slots=True)
class Order:
    """Snapshot imutável de uma ordem retornada pela corretora.

    Instâncias são sempre reconstruídas a partir da resposta da corretora
    (via mapper de infraestrutura); o domínio nunca muta uma `Order`
    existente — nova consulta gera nova instância (estilo Event Sourcing
    simplificado, facilita auditoria e replays no Backtesting Engine).
    """

    order_id: str
    client_order_id: str | None
    symbol: Symbol
    side: OrderSide
    position_side: PositionSide
    order_type: OrderType
    status: OrderStatus
    time_in_force: TimeInForce
    quantity: Decimal
    price: Decimal | None
    stop_price: Decimal | None
    executed_quantity: Decimal
    average_fill_price: Decimal | None
    reduce_only: bool
    created_at: datetime
    updated_at: datetime
    raw_metadata: dict = field(default_factory=dict, compare=False, repr=False)

    @property
    def is_open(self) -> bool:
        return self.status in {OrderStatus.NEW, OrderStatus.PENDING, OrderStatus.PARTIALLY_FILLED}

    @property
    def is_filled(self) -> bool:
        return self.status == OrderStatus.FILLED

    @property
    def fill_ratio(self) -> Decimal:
        if self.quantity == 0:
            return Decimal("0")
        return self.executed_quantity / self.quantity
