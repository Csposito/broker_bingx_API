"""Cliente HTTP de baixo nível para a API BingX, com assinatura, timeout,
retry e circuit breaker embutidos. É a única classe da camada de
infraestrutura que efetivamente fala HTTP com a BingX.

Responsabilidade única (SRP): traduzir uma chamada
(method, path, params) -> dict JSON já validado quanto ao envelope de
erro `{code, msg, data}`, sem qualquer conhecimento de entidades de
domínio (isso é responsabilidade do `mapper.py`).
"""
from __future__ import annotations

import logging
from typing import Any, Mapping

import httpx

from src.domain.exceptions import (
    BrokerAuthenticationError,
    BrokerConnectionError,
    BrokerRateLimitExceededError,
    BrokerTimeoutError,
)
from src.infrastructure.brokers.base.circuit_breaker import CircuitBreaker
from src.infrastructure.brokers.base.retry_policy import run_with_retry
from src.infrastructure.brokers.bingx.config import BingXSettings
from src.infrastructure.brokers.bingx.exceptions import raise_for_bingx_error
from src.infrastructure.brokers.bingx.signing import sign_request

logger = logging.getLogger("infrastructure.brokers.bingx.http_client")


class BingXHttpClient:
    """Encapsula um `httpx.AsyncClient` configurado para a BingX VST API."""

    def __init__(self, settings: BingXSettings) -> None:
        self._settings = settings
        self._client: httpx.AsyncClient | None = None
        self._circuit_breaker = CircuitBreaker(
            name="bingx-demo",
            failure_threshold=settings.circuit_breaker_failure_threshold,
            recovery_timeout_seconds=settings.circuit_breaker_recovery_seconds,
        )

    async def connect(self) -> None:
        if self._client is not None:
            return
        self._client = httpx.AsyncClient(
            base_url=self._settings.base_url,
            timeout=self._settings.timeout_seconds,
            headers={"X-BX-APIKEY": self._settings.api_key.get_secret_value()},
        )

    async def disconnect(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    @property
    def is_connected(self) -> bool:
        return self._client is not None

    async def request(
        self,
        method: str,
        path: str,
        params: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Executa uma requisição assinada, protegida por retry + circuit breaker."""
        if self._client is None:
            raise BrokerConnectionError(
                "BingXHttpClient não conectado. Chame connect() (ou use 'async with')."
            )

        signed_query, timestamp_ms = sign_request(
            params or {}, api_secret=self._settings.api_secret.get_secret_value()
        )

        async def _do_request() -> dict[str, Any]:
            return await self._execute(method, path, signed_query, timestamp_ms)

        return await self._circuit_breaker.call(
            lambda: run_with_retry(_do_request, max_attempts=self._settings.max_retries)
        )

    async def _execute(
        self, method: str, path: str, signed_query: str, timestamp_ms: int
    ) -> dict[str, Any]:
        assert self._client is not None
        url = f"{path}?{signed_query}"

        try:
            response = await self._client.request(method, url)
        except httpx.TimeoutException as exc:
            raise BrokerTimeoutError(f"Timeout ao chamar BingX {method} {path}") from exc
        except httpx.TransportError as exc:
            raise BrokerConnectionError(f"Falha de conexão com BingX {method} {path}") from exc

        if response.status_code == 401:
            raise BrokerAuthenticationError("Credenciais BingX inválidas ou expiradas.")
        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After")
            raise BrokerRateLimitExceededError(
                "Rate limit da BingX excedido.",
            )

        response.raise_for_status()
        body: dict[str, Any] = response.json()

        code = int(body.get("code", 0))
        raise_for_bingx_error(code, str(body.get("msg", "")))

        logger.debug(
            "bingx_request_completed",
            extra={"method": method, "path": path, "timestamp_ms": timestamp_ms},
        )
        return body
