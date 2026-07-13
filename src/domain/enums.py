"""Enumerações de domínio compartilhadas por todo o sistema de trading.

Estes enums representam conceitos estáveis do domínio de trading de
derivativos (perpetual futures) e são agnósticos de corretora. Cada
Broker Adapter é responsável por mapear estes valores para o dialeto
específico da corretora (ver `infrastructure/brokers/*/mapper.py`).
"""
from __future__ import annotations

from enum import Enum


class OrderSide(str, Enum):
    """Lado da ordem."""

    BUY = "BUY"
    SELL = "SELL"


class PositionSide(str, Enum):
    """Lado da posição (modo hedge de futuros perpétuos)."""

    LONG = "LONG"
    SHORT = "SHORT"
    BOTH = "BOTH"  # modo one-way (net position)


class OrderType(str, Enum):
    """Tipo de execução da ordem."""

    MARKET = "MARKET"
    LIMIT = "LIMIT"
    STOP = "STOP"
    STOP_MARKET = "STOP_MARKET"
    TAKE_PROFIT = "TAKE_PROFIT"
    TAKE_PROFIT_MARKET = "TAKE_PROFIT_MARKET"
    TRAILING_STOP_MARKET = "TRAILING_STOP_MARKET"


class OrderStatus(str, Enum):
    """Estado do ciclo de vida da ordem."""

    NEW = "NEW"
    PENDING = "PENDING"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELED = "CANCELED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


class TimeInForce(str, Enum):
    """Política de validade temporal da ordem."""

    GTC = "GTC"  # Good Till Cancel
    IOC = "IOC"  # Immediate Or Cancel
    FOK = "FOK"  # Fill Or Kill
    POST_ONLY = "POST_ONLY"


class MarginMode(str, Enum):
    """Modo de margem do símbolo."""

    ISOLATED = "ISOLATED"
    CROSSED = "CROSSED"


class KlineInterval(str, Enum):
    """Intervalo de candles suportado."""

    M1 = "1m"
    M5 = "5m"
    M15 = "15m"
    M30 = "30m"
    H1 = "1h"
    H4 = "4h"
    D1 = "1d"
    W1 = "1w"
