"""Assinatura HMAC-SHA256 das requisições, conforme o esquema de autenticação
da BingX (confirmado com o suporte oficial — ver `config.py`).

Esquema:
    1. Os parâmetros da requisição são ordenados alfabeticamente pela chave.
    2. São concatenados no formato `chave=valor&chave=valor...`.
    3. É acrescentado `timestamp=<epoch_ms>`.
    4. A string resultante é assinada com HMAC-SHA256 usando o API Secret.
    5. A assinatura hexadecimal é anexada como `&signature=<hex>`.
    6. O API Key é enviado no header `X-BX-APIKEY` (nunca na query string).
"""
from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any, Mapping


def build_query_string(params: Mapping[str, Any]) -> str:
    """Constrói a query string ordenada alfabeticamente, no formato BingX."""
    filtered = {k: v for k, v in params.items() if v is not None}
    sorted_items = sorted(filtered.items(), key=lambda item: item[0])
    return "&".join(f"{key}={value}" for key, value in sorted_items)


def sign_request(params: Mapping[str, Any], *, api_secret: str) -> tuple[str, int]:
    """Assina os parâmetros de uma requisição e retorna (query_assinada, timestamp).

    Retorna a query string completa (já incluindo `timestamp` e `signature`)
    pronta para ser anexada à URL, além do timestamp usado (útil para logs
    de auditoria/correlação).
    """
    timestamp_ms = int(time.time() * 1000)
    payload = dict(params)
    payload["timestamp"] = timestamp_ms

    query_to_sign = build_query_string(payload)
    signature = hmac.new(
        api_secret.encode("utf-8"),
        query_to_sign.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).hexdigest()

    signed_query = f"{query_to_sign}&signature={signature}"
    return signed_query, timestamp_ms
