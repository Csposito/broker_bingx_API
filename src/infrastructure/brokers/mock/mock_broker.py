"""Implementação in-memory de `IBrokerAdapter` para testes unitários e
desenvolvimento local sem dependência de rede/BingX.

Simula saldo, posições e ordens de forma determinística e permite injeção
de cenários controlados (ex.: forçar rejeição de ordem, saldo insuficiente)
— essencial para testar Risk Engine e Strategy Engine isoladamente.
"""
from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal

from src.application.dto.order_requests import (
    CancelOrderRequest,
    ClosePositionRequest,
    PlaceOrderRequest,
)
from src.application.ports.broker_adapter import IBrokerAdapter
from src.domain.entities.balance import Balance
from src.domain.entities.candle import Candle
from src.domain.entities.order import Order
from src.domain.entities.position import Position
from src.domain.entities.ticker import Ticker
from src.domain.enums import (
    KlineInterval,
    MarginMode,
    OrderStatus,
    OrderType,
    PositionSide,
)
from src.domain.exceptions import (
    InsufficientBalanceError,
    OrderNotFoundError,
    PositionNotFoundError,
)
from src.domain.value_objects.money import Money
from src.domain.value_objects.symbol import Symbol


class MockBroker(IBrokerAdapter):
    """Broker simulado, 100% em memória, sem I/O externo.

    Uso típico em testes:
        broker = MockBroker(initial_balance=Decimal("100000"))
        broker.set_ticker_price(Symbol("BTC-USDT"), Decimal("65000"))
        async with broker:
            order = await broker.place_order(...)
    """

    def __init__(self, *, initial_balance: Decimal = Decimal("100000")) -> None:
        self._connected = False
        self._balance = Balance(
            asset="VST",
            total_equity=Money(initial_balance, "VST"),
            available_balance=Money(initial_balance, "VST"),
            used_margin=Money(Decimal("0"), "VST"),
            unrealized_pnl=Money(Decimal("0"), "VST"),
        )
        self._positions: dict[tuple[str, PositionSide], Position] = {}
        self._orders: dict[str, Order] = {}
        self._market_prices: dict[str, Decimal] = {}
        self._should_reject_next_order = False

    # -- Test helpers --------------------------------------------------------

    def set_ticker_price(self, symbol: Symbol, price: Decimal) -> None:
        self._market_prices[str(symbol)] = price

    def force_next_order_rejection(self) -> None:
        self._should_reject_next_order = True

    # -- Ciclo de vida -----------------------------------------------------

    async def connect(self) -> None:
        self._connected = True

    async def disconnect(self) -> None:
        self._connected = False

    # -- Conta ---------------------------------------------------------------

    async def get_balance(self) -> list[Balance]:
        return [self._balance]

    # -- Posições --------------------------------------------------------------

    async def get_positions(self, symbol: Symbol | None = None) -> list[Position]:
        positions = list(self._positions.values())
        if symbol:
            positions = [p for p in positions if p.symbol == symbol]
        return [p for p in positions if p.is_open]

    async def close_position(self, request: ClosePositionRequest) -> Position:
        key = (str(request.symbol), request.position_side)
        position = self._positions.get(key)
        if position is None or not position.is_open:
            raise PositionNotFoundError(
                f"Nenhuma posição aberta para {request.symbol} / {request.position_side}."
            )

        close_qty = request.quantity or abs(position.quantity)
        remaining_qty = abs(position.quantity) - close_qty
        realized_pnl = self._compute_pnl(position, close_qty)

        self._balance = replace(
            self._balance,
            available_balance=self._balance.available_balance + position.isolated_margin + realized_pnl,
            used_margin=self._balance.used_margin - position.isolated_margin,
            total_equity=self._balance.total_equity + realized_pnl,
        )

        if remaining_qty <= 0:
            del self._positions[key]
            closed = replace(position, quantity=Decimal("0"), unrealized_pnl=Money(Decimal("0"), "VST"))
            return closed

        updated = replace(position, quantity=remaining_qty, updated_at=datetime.now(timezone.utc))
        self._positions[key] = updated
        return updated

    # -- Ordens ------------------------------------------------------------

    async def get_orders(
        self,
        symbol: Symbol | None = None,
        status: OrderStatus | None = None,
        limit: int = 100,
    ) -> list[Order]:
        orders = list(self._orders.values())
        if symbol:
            orders = [o for o in orders if o.symbol == symbol]
        if status:
            orders = [o for o in orders if o.status == status]
        return orders[:limit]

    async def place_order(self, request: PlaceOrderRequest) -> Order:
        if self._should_reject_next_order:
            self._should_reject_next_order = False
            from src.domain.exceptions import InvalidOrderError

            raise InvalidOrderError("Ordem rejeitada (cenário de teste forçado).")

        fill_price = request.price or self._market_prices.get(str(request.symbol))
        if fill_price is None:
            fill_price = Decimal("0")

        notional = request.quantity * fill_price
        if notional > self._balance.available_balance.amount:
            raise InsufficientBalanceError(
                f"Saldo VST insuficiente: necessário {notional}, disponível "
                f"{self._balance.available_balance.amount}."
            )

        now = datetime.now(timezone.utc)
        order_id = str(uuid.uuid4())
        order = Order(
            order_id=order_id,
            client_order_id=request.client_order_id,
            symbol=request.symbol,
            side=request.side,
            position_side=request.position_side,
            order_type=request.order_type,
            status=OrderStatus.FILLED if request.order_type == OrderType.MARKET else OrderStatus.NEW,
            time_in_force=request.time_in_force,
            quantity=request.quantity,
            price=request.price,
            stop_price=request.stop_price,
            executed_quantity=request.quantity if request.order_type == OrderType.MARKET else Decimal("0"),
            average_fill_price=fill_price if request.order_type == OrderType.MARKET else None,
            reduce_only=request.reduce_only,
            created_at=now,
            updated_at=now,
        )
        self._orders[order_id] = order

        if order.status == OrderStatus.FILLED and not request.reduce_only:
            self._open_or_increase_position(request, fill_price, now)
            self._balance = replace(
                self._balance,
                available_balance=self._balance.available_balance - Money(notional, "VST"),
                used_margin=self._balance.used_margin + Money(notional, "VST"),
            )

        return order

    async def cancel_order(self, request: CancelOrderRequest) -> Order:
        order = self._orders.get(request.order_id or "")
        if order is None:
            raise OrderNotFoundError(f"Ordem {request.order_id} não encontrada.")
        if not order.is_open:
            raise OrderNotFoundError(f"Ordem {request.order_id} já não está aberta.")

        cancelled = replace(order, status=OrderStatus.CANCELED, updated_at=datetime.now(timezone.utc))
        self._orders[cancelled.order_id] = cancelled
        return cancelled

    # -- Dados de mercado ----------------------------------------------------

    async def get_ticker(self, symbol: Symbol) -> Ticker:
        price = self._market_prices.get(str(symbol), Decimal("0"))
        return Ticker(
            symbol=symbol,
            last_price=price,
            bid_price=price,
            ask_price=price,
            high_24h=price,
            low_24h=price,
            volume_24h=Decimal("0"),
            timestamp=datetime.now(timezone.utc),
        )

    async def get_candles(
        self,
        symbol: Symbol,
        interval: KlineInterval,
        limit: int = 500,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> list[Candle]:
        price = self._market_prices.get(str(symbol), Decimal("0"))
        now = datetime.now(timezone.utc)
        return [
            Candle(
                symbol=symbol,
                interval=interval,
                open_time=now,
                close_time=now,
                open_price=price,
                high_price=price,
                low_price=price,
                close_price=price,
                volume=Decimal("0"),
            )
            for _ in range(min(limit, 1))
        ]

    # -- Internals -----------------------------------------------------------

    def _open_or_increase_position(
        self, request: PlaceOrderRequest, fill_price: Decimal, now: datetime
    ) -> None:
        key = (str(request.symbol), request.position_side)
        existing = self._positions.get(key)
        margin = Money(request.quantity * fill_price, "VST")

        if existing is None:
            self._positions[key] = Position(
                symbol=request.symbol,
                side=request.position_side,
                quantity=request.quantity,
                entry_price=fill_price,
                mark_price=fill_price,
                leverage=1,
                margin_mode=MarginMode.ISOLATED,
                isolated_margin=margin,
                unrealized_pnl=Money(Decimal("0"), "VST"),
                liquidation_price=None,
                opened_at=now,
                updated_at=now,
            )
            return

        new_quantity = existing.quantity + request.quantity
        new_entry_price = (
            (existing.entry_price * existing.quantity) + (fill_price * request.quantity)
        ) / new_quantity
        self._positions[key] = replace(
            existing,
            quantity=new_quantity,
            entry_price=new_entry_price,
            isolated_margin=existing.isolated_margin + margin,
            updated_at=now,
        )

    def _compute_pnl(self, position: Position, close_qty: Decimal) -> Money:
        direction = Decimal("1") if position.side == PositionSide.LONG else Decimal("-1")
        price_diff = position.mark_price - position.entry_price
        pnl_amount = direction * price_diff * close_qty
        return Money(pnl_amount, "VST")
