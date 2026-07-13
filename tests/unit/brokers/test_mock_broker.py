"""Testes unitários do MockBroker — também validam o contrato de
`IBrokerAdapter` de forma independente de rede, servindo como
especificação executável para qualquer nova implementação de broker.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from src.application.dto.order_requests import (
    CancelOrderRequest,
    ClosePositionRequest,
    PlaceOrderRequest,
)
from src.domain.enums import OrderSide, OrderStatus, OrderType, PositionSide
from src.domain.exceptions import (
    InsufficientBalanceError,
    InvalidOrderError,
    OrderNotFoundError,
    PositionNotFoundError,
)
from src.domain.value_objects.symbol import Symbol
from src.infrastructure.brokers.mock.mock_broker import MockBroker

pytestmark = pytest.mark.asyncio


class TestMockBrokerBalance:
    async def test_initial_balance_matches_configured_amount(self, mock_broker: MockBroker) -> None:
        balances = await mock_broker.get_balance()
        assert len(balances) == 1
        assert balances[0].available_balance.amount == Decimal("100000")
        assert balances[0].available_balance.currency == "VST"


class TestMockBrokerPlaceOrder:
    async def test_market_order_fills_immediately(
        self, mock_broker: MockBroker, btc_usdt: Symbol
    ) -> None:
        request = PlaceOrderRequest(
            symbol=btc_usdt,
            side=OrderSide.BUY,
            position_side=PositionSide.LONG,
            order_type=OrderType.MARKET,
            quantity=Decimal("0.1"),
        )

        order = await mock_broker.place_order(request)

        assert order.status == OrderStatus.FILLED
        assert order.executed_quantity == Decimal("0.1")
        assert order.average_fill_price == Decimal("65000")

    async def test_market_order_opens_position(
        self, mock_broker: MockBroker, btc_usdt: Symbol
    ) -> None:
        request = PlaceOrderRequest(
            symbol=btc_usdt,
            side=OrderSide.BUY,
            position_side=PositionSide.LONG,
            order_type=OrderType.MARKET,
            quantity=Decimal("0.1"),
        )
        await mock_broker.place_order(request)

        positions = await mock_broker.get_positions(btc_usdt)

        assert len(positions) == 1
        assert positions[0].quantity == Decimal("0.1")
        assert positions[0].entry_price == Decimal("65000")

    async def test_order_rejected_when_balance_is_insufficient(
        self, mock_broker: MockBroker, btc_usdt: Symbol
    ) -> None:
        request = PlaceOrderRequest(
            symbol=btc_usdt,
            side=OrderSide.BUY,
            position_side=PositionSide.LONG,
            order_type=OrderType.MARKET,
            quantity=Decimal("1000"),  # notional >> saldo disponível
        )

        with pytest.raises(InsufficientBalanceError):
            await mock_broker.place_order(request)

    async def test_forced_rejection_scenario_raises_invalid_order(
        self, mock_broker: MockBroker, btc_usdt: Symbol
    ) -> None:
        mock_broker.force_next_order_rejection()
        request = PlaceOrderRequest(
            symbol=btc_usdt,
            side=OrderSide.BUY,
            position_side=PositionSide.LONG,
            order_type=OrderType.MARKET,
            quantity=Decimal("0.1"),
        )

        with pytest.raises(InvalidOrderError):
            await mock_broker.place_order(request)

    async def test_limit_order_stays_open_until_filled(
        self, mock_broker: MockBroker, btc_usdt: Symbol
    ) -> None:
        request = PlaceOrderRequest(
            symbol=btc_usdt,
            side=OrderSide.BUY,
            position_side=PositionSide.LONG,
            order_type=OrderType.LIMIT,
            quantity=Decimal("0.1"),
            price=Decimal("60000"),
        )

        order = await mock_broker.place_order(request)

        assert order.status == OrderStatus.NEW
        assert order.is_open is True


class TestMockBrokerCancelOrder:
    async def test_cancel_open_order_updates_status(
        self, mock_broker: MockBroker, btc_usdt: Symbol
    ) -> None:
        placed = await mock_broker.place_order(
            PlaceOrderRequest(
                symbol=btc_usdt,
                side=OrderSide.BUY,
                position_side=PositionSide.LONG,
                order_type=OrderType.LIMIT,
                quantity=Decimal("0.1"),
                price=Decimal("60000"),
            )
        )

        cancelled = await mock_broker.cancel_order(
            CancelOrderRequest(symbol=btc_usdt, order_id=placed.order_id)
        )

        assert cancelled.status == OrderStatus.CANCELED

    async def test_cancel_unknown_order_raises_not_found(
        self, mock_broker: MockBroker, btc_usdt: Symbol
    ) -> None:
        with pytest.raises(OrderNotFoundError):
            await mock_broker.cancel_order(
                CancelOrderRequest(symbol=btc_usdt, order_id="does-not-exist")
            )


class TestMockBrokerClosePosition:
    async def test_close_position_fully_removes_it(
        self, mock_broker: MockBroker, btc_usdt: Symbol
    ) -> None:
        await mock_broker.place_order(
            PlaceOrderRequest(
                symbol=btc_usdt,
                side=OrderSide.BUY,
                position_side=PositionSide.LONG,
                order_type=OrderType.MARKET,
                quantity=Decimal("0.1"),
            )
        )

        closed = await mock_broker.close_position(
            ClosePositionRequest(symbol=btc_usdt, position_side=PositionSide.LONG)
        )

        assert closed.quantity == Decimal("0")
        remaining = await mock_broker.get_positions(btc_usdt)
        assert remaining == []

    async def test_close_position_without_open_position_raises(
        self, mock_broker: MockBroker, btc_usdt: Symbol
    ) -> None:
        with pytest.raises(PositionNotFoundError):
            await mock_broker.close_position(
                ClosePositionRequest(symbol=btc_usdt, position_side=PositionSide.LONG)
            )


class TestMockBrokerMarketData:
    async def test_get_ticker_reflects_configured_price(
        self, mock_broker: MockBroker, btc_usdt: Symbol
    ) -> None:
        ticker = await mock_broker.get_ticker(btc_usdt)
        assert ticker.last_price == Decimal("65000")
