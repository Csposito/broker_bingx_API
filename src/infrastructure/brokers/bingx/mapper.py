"""Tradução entre o dialeto JSON da BingX Swap V2 API e as entidades de
domínio. Isolar este mapeamento em um único módulo (Anti-Corruption Layer)
garante que uma mudança de contrato da BingX nunca vaze para o domínio.

ATENÇÃO: os nomes de campos abaixo seguem as convenções mais comuns da
documentação pública da BingX Swap V2 (ex.: `positionAmt`, `avgPrice`,
`unrealizedProfit`). Como a superfície completa da API não foi validada
contra uma chamada real neste ambiente, valide estes nomes de campo contra
uma resposta real da sua conta VST antes de operar em produção — ajustar
aqui é a ÚNICA mudança necessária caso algum nome divirja.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from src.domain.entities.balance import Balance
from src.domain.entities.candle import Candle
from src.domain.entities.order import Order
from src.domain.entities.position import Position
from src.domain.entities.ticker import Ticker
from src.domain.enums import (
    KlineInterval,
    MarginMode,
    OrderSide,
    OrderStatus,
    OrderType,
    PositionSide,
    TimeInForce,
)
from src.domain.value_objects.money import Money
from src.domain.value_objects.symbol import Symbol
from src.infrastructure.brokers.bingx.exceptions import BingXResponseParsingError


def _decimal(value: Any, *, default: str = "0") -> Decimal:
    if value is None:
        return Decimal(default)
    return Decimal(str(value))


def _ms_to_datetime(value: Any) -> datetime:
    return datetime.fromtimestamp(int(value) / 1000, tz=timezone.utc)


def to_balance(raw: dict[str, Any]) -> Balance:
    try:
        currency = raw.get("asset", "VST")
        return Balance(
            asset=currency,
            total_equity=Money(_decimal(raw.get("equity")), currency),
            available_balance=Money(_decimal(raw.get("availableMargin")), currency),
            used_margin=Money(_decimal(raw.get("usedMargin")), currency),
            unrealized_pnl=Money(_decimal(raw.get("unrealizedProfit")), currency),
        )
    except (KeyError, TypeError) as exc:
        raise BingXResponseParsingError(f"Falha ao mapear balance: {raw!r}") from exc


def to_position(raw: dict[str, Any]) -> Position:
    try:
        currency = "VST"
        return Position(
            symbol=Symbol(raw["symbol"]),
            side=PositionSide(raw.get("positionSide", "BOTH")),
            quantity=_decimal(raw.get("positionAmt")),
            entry_price=_decimal(raw.get("avgPrice")),
            mark_price=_decimal(raw.get("markPrice")),
            leverage=int(raw.get("leverage", 1)),
            margin_mode=MarginMode(raw.get("marginType", "ISOLATED").upper()),
            isolated_margin=Money(_decimal(raw.get("isolatedMargin")), currency),
            unrealized_pnl=Money(_decimal(raw.get("unrealizedProfit")), currency),
            liquidation_price=(
                _decimal(raw["liquidationPrice"]) if raw.get("liquidationPrice") else None
            ),
            opened_at=_ms_to_datetime(raw.get("updateTime", 0)),
            updated_at=_ms_to_datetime(raw.get("updateTime", 0)),
            raw_metadata=raw,
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise BingXResponseParsingError(f"Falha ao mapear position: {raw!r}") from exc


def to_order(raw: dict[str, Any]) -> Order:
    try:
        return Order(
            order_id=str(raw["orderId"]),
            client_order_id=raw.get("clientOrderId") or None,
            symbol=Symbol(raw["symbol"]),
            side=OrderSide(raw["side"]),
            position_side=PositionSide(raw.get("positionSide", "BOTH")),
            order_type=OrderType(raw["type"]),
            status=OrderStatus(raw.get("status", "NEW")),
            time_in_force=TimeInForce(raw.get("timeInForce", "GTC")),
            quantity=_decimal(raw.get("origQty")),
            price=_decimal(raw["price"]) if raw.get("price") not in (None, "0") else None,
            stop_price=_decimal(raw["stopPrice"]) if raw.get("stopPrice") not in (None, "0") else None,
            executed_quantity=_decimal(raw.get("executedQty")),
            average_fill_price=(
                _decimal(raw["avgPrice"]) if raw.get("avgPrice") not in (None, "0") else None
            ),
            reduce_only=bool(raw.get("reduceOnly", False)),
            created_at=_ms_to_datetime(raw.get("time", 0)),
            updated_at=_ms_to_datetime(raw.get("updateTime", raw.get("time", 0))),
            raw_metadata=raw,
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise BingXResponseParsingError(f"Falha ao mapear order: {raw!r}") from exc


def to_ticker(raw: dict[str, Any]) -> Ticker:
    try:
        return Ticker(
            symbol=Symbol(raw["symbol"]),
            last_price=_decimal(raw.get("lastPrice")),
            bid_price=_decimal(raw.get("bidPrice")),
            ask_price=_decimal(raw.get("askPrice")),
            high_24h=_decimal(raw.get("highPrice")),
            low_24h=_decimal(raw.get("lowPrice")),
            volume_24h=_decimal(raw.get("volume")),
            timestamp=_ms_to_datetime(raw.get("time", 0)) if raw.get("time") else datetime.now(timezone.utc),
        )
    except (KeyError, TypeError) as exc:
        raise BingXResponseParsingError(f"Falha ao mapear ticker: {raw!r}") from exc


def to_candle(raw: list[Any] | dict[str, Any], symbol: Symbol, interval: KlineInterval) -> Candle:
    """Mapeia um candle. Aceita tanto formato array (`[open_time, open, high,
    low, close, volume, close_time]`) quanto objeto — a BingX pode retornar
    qualquer um dos dois formatos dependendo da versão do endpoint.
    """
    try:
        if isinstance(raw, dict):
            open_time = int(raw["time"])
            return Candle(
                symbol=symbol,
                interval=interval,
                open_time=_ms_to_datetime(open_time),
                close_time=_ms_to_datetime(raw.get("closeTime", open_time)),
                open_price=_decimal(raw.get("open")),
                high_price=_decimal(raw.get("high")),
                low_price=_decimal(raw.get("low")),
                close_price=_decimal(raw.get("close")),
                volume=_decimal(raw.get("volume")),
            )
        open_time, open_p, high_p, low_p, close_p, volume, *rest = raw
        close_time = rest[0] if rest else open_time
        return Candle(
            symbol=symbol,
            interval=interval,
            open_time=_ms_to_datetime(open_time),
            close_time=_ms_to_datetime(close_time),
            open_price=_decimal(open_p),
            high_price=_decimal(high_p),
            low_price=_decimal(low_p),
            close_price=_decimal(close_p),
            volume=_decimal(volume),
        )
    except (KeyError, TypeError, IndexError, ValueError) as exc:
        raise BingXResponseParsingError(f"Falha ao mapear candle: {raw!r}") from exc
