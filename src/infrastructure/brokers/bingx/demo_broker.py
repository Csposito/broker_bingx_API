"""Implementação concreta de `IBrokerAdapter` para a BingX Demo Trading
(VST — Virtual USDT). Único ponto do sistema que efetivamente conversa com
a infraestrutura da BingX; toda a camada de aplicação depende apenas da
abstração `IBrokerAdapter`.
"""
from __future__ import annotations

import logging
from datetime import datetime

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
from src.domain.enums import KlineInterval, OrderStatus, OrderType, PositionSide
from src.domain.exceptions import PositionNotFoundError
from src.domain.value_objects.symbol import Symbol
from src.infrastructure.brokers.bingx.config import BingXSettings
from src.infrastructure.brokers.bingx.endpoints import BingXEndpoint
from src.infrastructure.brokers.bingx.http_client import BingXHttpClient
from src.infrastructure.brokers.bingx.mapper import (
    to_balance,
    to_candle,
    to_order,
    to_position,
    to_ticker,
)

logger = logging.getLogger("infrastructure.brokers.bingx.demo_broker")


class BingXDemoBroker(IBrokerAdapter):
    """Broker Adapter para o ambiente BingX Perpetual Futures Demo (VST).

    Esta classe é intencionalmente "burra": não contém lógica de negócio
    (isso pertence ao Order Service / Risk Engine / Strategy Engine), apenas
    orquestra chamadas HTTP assinadas e mapeia respostas para entidades de
    domínio. Isso mantém alta coesão (SRP) e permite substituição por
    qualquer outro adapter (ex.: `MockBroker`) sem tocar a aplicação.
    """

    def __init__(self, settings: BingXSettings | None = None) -> None:
        self._settings = settings or BingXSettings()  # type: ignore[call-arg]
        self._http = BingXHttpClient(self._settings)

    # -- Ciclo de vida -----------------------------------------------------

    async def connect(self) -> None:
        await self._http.connect()
        logger.info("bingx_demo_broker_connected", extra={"base_url": self._settings.base_url})

    async def disconnect(self) -> None:
        await self._http.disconnect()
        logger.info("bingx_demo_broker_disconnected")

    # -- Conta ---------------------------------------------------------------

    async def get_balance(self) -> list[Balance]:
        body = await self._http.request("GET", BingXEndpoint.BALANCE.value)
        data = body.get("data", {})
        # A BingX pode retornar um único objeto de saldo (conta unificada
        # de futuros) ou uma lista por ativo, dependendo do endpoint/versão.
        raw_balances = data.get("balance", data) if isinstance(data, dict) else data
        entries = raw_balances if isinstance(raw_balances, list) else [raw_balances]
        return [to_balance(entry) for entry in entries if entry]

    # -- Posições --------------------------------------------------------------

    async def get_positions(self, symbol: Symbol | None = None) -> list[Position]:
        params = {"symbol": str(symbol)} if symbol else {}
        body = await self._http.request("GET", BingXEndpoint.POSITIONS.value, params)
        raw_positions = body.get("data", [])
        positions = [to_position(item) for item in raw_positions]
        return [p for p in positions if p.is_open]

    async def close_position(self, request: ClosePositionRequest) -> Position:
        positions = await self.get_positions(request.symbol)
        matching = next((p for p in positions if p.side == request.position_side), None)
        if matching is None:
            raise PositionNotFoundError(
                f"Nenhuma posição aberta para {request.symbol} / {request.position_side}."
            )

        close_side = "SELL" if matching.side == PositionSide.LONG else "BUY"
        quantity = request.quantity or abs(matching.quantity)

        order_params = {
            "symbol": str(request.symbol),
            "side": close_side,
            "positionSide": matching.side.value,
            "type": OrderType.MARKET.value,
            "quantity": str(quantity),
            "reduceOnly": "true",
        }
        await self._http.request("POST", BingXEndpoint.ORDER_CREATE.value, order_params)

        refreshed = await self.get_positions(request.symbol)
        closed_or_reduced = next((p for p in refreshed if p.side == request.position_side), None)
        if closed_or_reduced is not None:
            return closed_or_reduced

        # Posição totalmente encerrada: retorna snapshot zerado para o caller.
        return Position(
            symbol=request.symbol,
            side=matching.side,
            quantity=matching.quantity - matching.quantity,
            entry_price=matching.entry_price,
            mark_price=matching.mark_price,
            leverage=matching.leverage,
            margin_mode=matching.margin_mode,
            isolated_margin=matching.isolated_margin,
            unrealized_pnl=matching.unrealized_pnl - matching.unrealized_pnl,
            liquidation_price=None,
            opened_at=matching.opened_at,
            updated_at=matching.updated_at,
        )

    # -- Ordens ------------------------------------------------------------

    async def get_orders(
        self,
        symbol: Symbol | None = None,
        status: OrderStatus | None = None,
        limit: int = 100,
    ) -> list[Order]:
        params: dict[str, str | int] = {"limit": limit}
        if symbol:
            params["symbol"] = str(symbol)

        endpoint = (
            BingXEndpoint.OPEN_ORDERS.value
            if status in (OrderStatus.NEW, OrderStatus.PENDING, OrderStatus.PARTIALLY_FILLED)
            else BingXEndpoint.ALL_ORDERS.value
        )
        body = await self._http.request("GET", endpoint, params)
        raw_orders = body.get("data", {}).get("orders", body.get("data", []))
        orders = [to_order(item) for item in raw_orders]
        if status is not None:
            orders = [o for o in orders if o.status == status]
        return orders

    async def place_order(self, request: PlaceOrderRequest) -> Order:
        params: dict[str, str] = {
            "symbol": str(request.symbol),
            "side": request.side.value,
            "positionSide": request.position_side.value,
            "type": request.order_type.value,
            "quantity": str(request.quantity),
            "timeInForce": request.time_in_force.value,
            "reduceOnly": str(request.reduce_only).lower(),
        }
        if request.price is not None:
            params["price"] = str(request.price)
        if request.stop_price is not None:
            params["stopPrice"] = str(request.stop_price)
        if request.take_profit_price is not None:
            params["takeProfit"] = str(request.take_profit_price)
        if request.stop_loss_price is not None:
            params["stopLoss"] = str(request.stop_loss_price)
        if request.client_order_id:
            params["clientOrderID"] = request.client_order_id

        body = await self._http.request("POST", BingXEndpoint.ORDER_CREATE.value, params)
        raw_order = body.get("data", {}).get("order", body.get("data", {}))
        return to_order(raw_order)

    async def cancel_order(self, request: CancelOrderRequest) -> Order:
        params: dict[str, str] = {"symbol": str(request.symbol)}
        if request.order_id:
            params["orderId"] = request.order_id
        if request.client_order_id:
            params["clientOrderID"] = request.client_order_id

        body = await self._http.request("DELETE", BingXEndpoint.ORDER_CANCEL.value, params)
        raw_order = body.get("data", {}).get("order", body.get("data", {}))
        return to_order(raw_order)

    # -- Dados de mercado ----------------------------------------------------

    async def get_ticker(self, symbol: Symbol) -> Ticker:
        body = await self._http.request(
            "GET", BingXEndpoint.TICKER.value, {"symbol": str(symbol)}
        )
        raw = body.get("data", {})
        raw_ticker = raw[0] if isinstance(raw, list) else raw
        return to_ticker(raw_ticker)

    async def get_candles(
        self,
        symbol: Symbol,
        interval: KlineInterval,
        limit: int = 500,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> list[Candle]:
        params: dict[str, str | int] = {
            "symbol": str(symbol),
            "interval": interval.value,
            "limit": min(limit, 1000),
        }
        if start_time is not None:
            params["startTime"] = int(start_time.timestamp() * 1000)
        if end_time is not None:
            params["endTime"] = int(end_time.timestamp() * 1000)

        body = await self._http.request("GET", BingXEndpoint.KLINES.value, params)
        raw_candles = body.get("data", [])
        return [to_candle(item, symbol, interval) for item in raw_candles]
