"""Testes unitários do BingXDemoBroker.

Nenhuma chamada de rede real é feita: todas as respostas HTTP são
interceptadas com `respx`. O objetivo destes testes é validar:
  1. A construção correta da assinatura HMAC e dos parâmetros da requisição.
  2. O mapeamento correto de respostas JSON para entidades de domínio.
  3. A tradução correta de erros de negócio da BingX para exceções de domínio.
"""
from __future__ import annotations

from decimal import Decimal

import pytest
import respx
from httpx import Response

from src.application.dto.order_requests import PlaceOrderRequest
from src.domain.enums import OrderSide, OrderType, PositionSide
from src.domain.exceptions import InsufficientBalanceError
from src.domain.value_objects.symbol import Symbol
from src.infrastructure.brokers.bingx.config import BingXSettings
from src.infrastructure.brokers.bingx.demo_broker import BingXDemoBroker

pytestmark = pytest.mark.asyncio

BASE_URL = "https://open-api-vst.bingx.com"


@pytest.fixture
def bingx_settings() -> BingXSettings:
    return BingXSettings(
        api_key="test-key",
        api_secret="test-secret",
        base_url=BASE_URL,
        demo_mode=True,
        max_retries=1,
    )


@pytest.fixture
async def bingx_broker(bingx_settings: BingXSettings) -> BingXDemoBroker:
    broker = BingXDemoBroker(bingx_settings)
    async with broker:
        yield broker


class TestBingXDemoBrokerBalance:
    @respx.mock(base_url=BASE_URL)
    async def test_get_balance_maps_response_to_domain_entity(
        self, respx_mock: respx.MockRouter, bingx_broker: BingXDemoBroker
    ) -> None:
        respx_mock.get(path__regex=r"/openApi/swap/v2/user/balance.*").mock(
            return_value=Response(
                200,
                json={
                    "code": 0,
                    "msg": "",
                    "data": {
                        "balance": {
                            "asset": "VST",
                            "equity": "100000",
                            "availableMargin": "95000",
                            "usedMargin": "5000",
                            "unrealizedProfit": "120.50",
                        }
                    },
                },
            )
        )

        balances = await bingx_broker.get_balance()

        assert len(balances) == 1
        assert balances[0].available_balance.amount == Decimal("95000")
        assert balances[0].unrealized_pnl.amount == Decimal("120.50")

    @respx.mock(base_url=BASE_URL)
    async def test_get_balance_raises_domain_error_on_business_error_code(
        self, respx_mock: respx.MockRouter, bingx_broker: BingXDemoBroker
    ) -> None:
        respx_mock.get(path__regex=r"/openApi/swap/v2/user/balance.*").mock(
            return_value=Response(200, json={"code": 80001, "msg": "insufficient balance", "data": {}})
        )

        with pytest.raises(InsufficientBalanceError):
            await bingx_broker.get_balance()


class TestBingXDemoBrokerPlaceOrder:
    @respx.mock(base_url=BASE_URL)
    async def test_place_order_sends_signed_request_and_maps_response(
        self, respx_mock: respx.MockRouter, bingx_broker: BingXDemoBroker
    ) -> None:
        route = respx_mock.post(path__regex=r"/openApi/swap/v2/trade/order.*").mock(
            return_value=Response(
                200,
                json={
                    "code": 0,
                    "msg": "",
                    "data": {
                        "order": {
                            "orderId": "123456789",
                            "clientOrderId": "my-order-1",
                            "symbol": "BTC-USDT",
                            "side": "BUY",
                            "positionSide": "LONG",
                            "type": "MARKET",
                            "status": "FILLED",
                            "timeInForce": "GTC",
                            "origQty": "0.1",
                            "price": "0",
                            "stopPrice": "0",
                            "executedQty": "0.1",
                            "avgPrice": "65000",
                            "reduceOnly": False,
                            "time": 1700000000000,
                            "updateTime": 1700000000000,
                        }
                    },
                },
            )
        )

        request = PlaceOrderRequest(
            symbol=Symbol("BTC-USDT"),
            side=OrderSide.BUY,
            position_side=PositionSide.LONG,
            order_type=OrderType.MARKET,
            quantity=Decimal("0.1"),
        )

        order = await bingx_broker.place_order(request)

        assert route.called
        sent_request = route.calls.last.request
        assert "signature=" in str(sent_request.url)
        assert "timestamp=" in str(sent_request.url)
        assert sent_request.headers["X-BX-APIKEY"] == "test-key"

        assert order.order_id == "123456789"
        assert order.average_fill_price == Decimal("65000")
        assert order.is_filled is True
