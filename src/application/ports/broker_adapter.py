"""Porta (Port) de saída: contrato que toda corretora deve implementar.

`IBrokerAdapter` é o coração da Inversão de Dependência do módulo de
integração com corretoras. A camada de aplicação (Order Service, Position
Service, Account Service, Strategy Engine, Risk Engine) depende SOMENTE
desta abstração — nunca de `BingXDemoBroker`, `MockBroker` ou de qualquer
SDK/HTTP client concreto.

Padrões de projeto aplicados:
- **Strategy Pattern**: cada implementação concreta é uma estratégia de
  execução intercambiável em tempo de execução (composição via DI).
- **Adapter Pattern**: cada implementação adapta o contrato heterogêneo de
  uma corretora externa para este contrato homogêneo de domínio.
- **Async Context Manager**: garante ciclo de vida determinístico de
  conexões (ex.: sessões HTTP, WebSockets) via `async with`.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Self

from src.application.dto.order_requests import (
    CancelOrderRequest,
    ClosePositionRequest,
    PlaceOrderRequest,
)
from src.domain.entities.balance import Balance
from src.domain.entities.candle import Candle
from src.domain.entities.order import Order
from src.domain.entities.position import Position
from src.domain.entities.ticker import Ticker
from src.domain.enums import KlineInterval, OrderStatus
from src.domain.value_objects.symbol import Symbol


class IBrokerAdapter(ABC):
    """Contrato único para qualquer integração de corretora (real ou simulada).

    Toda implementação DEVE:
    1. Nunca vazar exceções nativas de bibliotecas HTTP/SDK — sempre
       traduzir para a hierarquia em `src.domain.exceptions`.
    2. Ser inteiramente assíncrona (`async def` em todos os métodos de I/O).
    3. Ser segura para uso concorrente após `connect()`.
    4. Aplicar timeout, retry e circuit breaker internamente (ou via
       decorators/composição), nunca deixando uma chamada travar
       indefinidamente o Strategy Engine.
    """

    # -- Ciclo de vida -----------------------------------------------------

    @abstractmethod
    async def connect(self) -> None:
        """Inicializa recursos de conexão (sessão HTTP, autenticação, etc.)."""
        raise NotImplementedError

    @abstractmethod
    async def disconnect(self) -> None:
        """Libera recursos de conexão de forma segura (idempotente)."""
        raise NotImplementedError

    async def __aenter__(self) -> Self:
        await self.connect()
        return self

    async def __aexit__(self, *_exc_info: object) -> None:
        await self.disconnect()

    # -- Conta / Saldo -------------------------------------------------------

    @abstractmethod
    async def get_balance(self) -> list[Balance]:
        """Retorna o(s) saldo(s) da conta de futuros (VST em ambiente demo)."""
        raise NotImplementedError

    # -- Posições ------------------------------------------------------------

    @abstractmethod
    async def get_positions(self, symbol: Symbol | None = None) -> list[Position]:
        """Retorna posições abertas, opcionalmente filtradas por símbolo."""
        raise NotImplementedError

    @abstractmethod
    async def close_position(self, request: ClosePositionRequest) -> Position:
        """Encerra total ou parcialmente uma posição aberta."""
        raise NotImplementedError

    # -- Ordens ----------------------------------------------------------------

    @abstractmethod
    async def get_orders(
        self,
        symbol: Symbol | None = None,
        status: OrderStatus | None = None,
        limit: int = 100,
    ) -> list[Order]:
        """Retorna ordens, opcionalmente filtradas por símbolo e status."""
        raise NotImplementedError

    @abstractmethod
    async def place_order(self, request: PlaceOrderRequest) -> Order:
        """Envia uma nova ordem à corretora."""
        raise NotImplementedError

    @abstractmethod
    async def cancel_order(self, request: CancelOrderRequest) -> Order:
        """Cancela uma ordem existente (deve ser idempotente)."""
        raise NotImplementedError

    # -- Dados de mercado --------------------------------------------------

    @abstractmethod
    async def get_ticker(self, symbol: Symbol) -> Ticker:
        """Retorna a cotação instantânea (last/bid/ask) de um símbolo."""
        raise NotImplementedError

    @abstractmethod
    async def get_candles(
        self,
        symbol: Symbol,
        interval: KlineInterval,
        limit: int = 500,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> list[Candle]:
        """Retorna candles históricos (OHLCV) para um símbolo/intervalo."""
        raise NotImplementedError
