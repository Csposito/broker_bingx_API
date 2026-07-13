"""Circuit Breaker genérico e assíncrono para chamadas de infraestrutura.

Implementa a máquina de estados clássica (CLOSED -> OPEN -> HALF_OPEN)
para proteger o sistema contra falhas em cascata quando a corretora está
instável ou indisponível. Reutilizável por qualquer adapter de I/O
(corretoras, provedores de dados de mercado, etc.).
"""
from __future__ import annotations

import asyncio
import time
from enum import Enum
from typing import Awaitable, Callable, TypeVar

from src.domain.exceptions import BrokerCircuitOpenError

T = TypeVar("T")


class CircuitState(str, Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreaker:
    """Circuit breaker thread-safe (async-safe) baseado em contagem de falhas.

    Parâmetros:
        failure_threshold: número de falhas consecutivas para abrir o circuito.
        recovery_timeout_seconds: tempo em OPEN antes de tentar HALF_OPEN.
        half_open_max_calls: chamadas de teste permitidas em HALF_OPEN.
    """

    def __init__(
        self,
        *,
        failure_threshold: int = 5,
        recovery_timeout_seconds: float = 30.0,
        half_open_max_calls: int = 1,
        name: str = "default",
    ) -> None:
        self._failure_threshold = failure_threshold
        self._recovery_timeout_seconds = recovery_timeout_seconds
        self._half_open_max_calls = half_open_max_calls
        self._name = name

        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._opened_at: float | None = None
        self._half_open_calls_in_flight = 0
        self._lock = asyncio.Lock()

    @property
    def state(self) -> CircuitState:
        return self._state

    async def call(self, func: Callable[[], Awaitable[T]]) -> T:
        """Executa `func` protegido pelo circuit breaker."""
        await self._before_call()
        try:
            result = await func()
        except Exception:
            await self._on_failure()
            raise
        else:
            await self._on_success()
            return result

    async def _before_call(self) -> None:
        async with self._lock:
            if self._state == CircuitState.OPEN:
                assert self._opened_at is not None
                elapsed = time.monotonic() - self._opened_at
                if elapsed < self._recovery_timeout_seconds:
                    raise BrokerCircuitOpenError(
                        f"Circuit breaker '{self._name}' está OPEN. "
                        f"Nova tentativa em {self._recovery_timeout_seconds - elapsed:.1f}s."
                    )
                self._state = CircuitState.HALF_OPEN
                self._half_open_calls_in_flight = 0

            if self._state == CircuitState.HALF_OPEN:
                if self._half_open_calls_in_flight >= self._half_open_max_calls:
                    raise BrokerCircuitOpenError(
                        f"Circuit breaker '{self._name}' está HALF_OPEN e testando recuperação."
                    )
                self._half_open_calls_in_flight += 1

    async def _on_success(self) -> None:
        async with self._lock:
            self._failure_count = 0
            self._state = CircuitState.CLOSED
            self._opened_at = None
            self._half_open_calls_in_flight = 0

    async def _on_failure(self) -> None:
        async with self._lock:
            self._failure_count += 1
            if self._state == CircuitState.HALF_OPEN:
                self._trip()
            elif self._failure_count >= self._failure_threshold:
                self._trip()

    def _trip(self) -> None:
        self._state = CircuitState.OPEN
        self._opened_at = time.monotonic()
        self._half_open_calls_in_flight = 0
