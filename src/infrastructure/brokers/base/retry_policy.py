"""Política de retry assíncrona com backoff exponencial e jitter.

Baseada em `tenacity`, isolada em um único ponto para que todos os brokers
de infraestrutura compartilhem a mesma política de resiliência, evitando
duplicação de configuração de retry espalhada pelo código.
"""
from __future__ import annotations

from typing import Any

from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from src.domain.exceptions import BrokerConnectionError, BrokerTimeoutError


def default_retrying(max_attempts: int = 3) -> AsyncRetrying:
    """Cria um `AsyncRetrying` configurado para falhas transitórias de rede.

    Retenta apenas em erros de conexão/timeout — nunca em erros de negócio
    (ex.: `InvalidOrderError`, `InsufficientBalanceError`), pois retentar
    uma ordem inválida pode causar duplicidade de envio.
    """
    return AsyncRetrying(
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential_jitter(initial=0.5, max=8.0, jitter=0.5),
        retry=retry_if_exception_type((BrokerConnectionError, BrokerTimeoutError)),
        reraise=True,
    )


async def run_with_retry(func: Any, *, max_attempts: int = 3) -> Any:
    """Executa uma coroutine factory com retry automático em falhas transitórias."""
    async for attempt in default_retrying(max_attempts=max_attempts):
        with attempt:
            return await func()
