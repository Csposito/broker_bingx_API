"""Fixtures compartilhadas entre os testes do módulo Broker Adapter."""
from __future__ import annotations

from decimal import Decimal

import pytest

from src.domain.value_objects.symbol import Symbol
from src.infrastructure.brokers.mock.mock_broker import MockBroker


@pytest.fixture
def btc_usdt() -> Symbol:
    return Symbol("BTC-USDT")


@pytest.fixture
async def mock_broker(btc_usdt: Symbol) -> MockBroker:
    broker = MockBroker(initial_balance=Decimal("100000"))
    broker.set_ticker_price(btc_usdt, Decimal("65000"))
    async with broker:
        yield broker
