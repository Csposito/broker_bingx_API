"""DTOs de entrada da camada de aplicação para operações de ordens.

Estes objetos desacoplam os casos de uso (Order Service, Strategy Engine)
do contrato específico de cada corretora. Um `PlaceOrderRequest` é
traduzido, dentro de cada Broker Adapter, para o payload nativo daquela
corretora (ver `infrastructure/brokers/bingx/mapper.py`).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from src.domain.enums import OrderSide, OrderType, PositionSide, TimeInForce
from src.domain.value_objects.symbol import Symbol


@dataclass(frozen=True, slots=True)
class PlaceOrderRequest:
    """Requisição para abertura de uma nova ordem."""

    symbol: Symbol
    side: OrderSide
    position_side: PositionSide
    order_type: OrderType
    quantity: Decimal
    price: Decimal | None = None
    stop_price: Decimal | None = None
    take_profit_price: Decimal | None = None
    stop_loss_price: Decimal | None = None
    time_in_force: TimeInForce = TimeInForce.GTC
    reduce_only: bool = False
    client_order_id: str | None = None

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise ValueError("A quantidade da ordem deve ser positiva.")
        if self.order_type == OrderType.LIMIT and self.price is None:
            raise ValueError("Ordens LIMIT exigem um preço.")
        if self.order_type in {OrderType.STOP, OrderType.STOP_MARKET} and self.stop_price is None:
            raise ValueError("Ordens STOP exigem um stop_price.")


@dataclass(frozen=True, slots=True)
class CancelOrderRequest:
    """Requisição para cancelamento de uma ordem existente."""

    symbol: Symbol
    order_id: str | None = None
    client_order_id: str | None = None

    def __post_init__(self) -> None:
        if not self.order_id and not self.client_order_id:
            raise ValueError("É necessário informar order_id ou client_order_id.")


@dataclass(frozen=True, slots=True)
class ClosePositionRequest:
    """Requisição para encerramento (total ou parcial) de uma posição."""

    symbol: Symbol
    position_side: PositionSide
    quantity: Decimal | None = None  # None => fecha a posição inteira

    def __post_init__(self) -> None:
        if self.quantity is not None and self.quantity <= 0:
            raise ValueError("A quantidade a fechar deve ser positiva.")
