"""Mapeamento de códigos de erro da BingX para a hierarquia de domínio."""
from __future__ import annotations

from src.domain.exceptions import (
    BrokerAuthenticationError,
    BrokerError,
    BrokerRateLimitExceededError,
    InsufficientBalanceError,
    InvalidOrderError,
    OrderNotFoundError,
    PositionNotFoundError,
    UnexpectedBrokerResponseError,
)

# Códigos observados na API pública da BingX (sujeitos a mudança — validar
# contra a documentação oficial). Mantidos centralizados para facilitar
# atualização sem tocar na lógica do broker.
_AUTH_ERROR_CODES = {100001, 100413, 100419}
_RATE_LIMIT_CODES = {100410, 109400}
_INSUFFICIENT_BALANCE_CODES = {80001, 80012}
_ORDER_NOT_FOUND_CODES = {80016, 100404}
_INVALID_ORDER_CODES = {80014, 80017}


def raise_for_bingx_error(code: int, message: str) -> None:
    """Traduz um código de erro de negócio da BingX em uma exceção de domínio.

    Deve ser chamado sempre que `response["code"] != 0` no envelope padrão
    da API BingX (`{"code": ..., "msg": ..., "data": ...}`).
    """
    if code == 0:
        return

    error_message = f"BingX error {code}: {message}"

    if code in _AUTH_ERROR_CODES:
        raise BrokerAuthenticationError(error_message)
    if code in _RATE_LIMIT_CODES:
        raise BrokerRateLimitExceededError(error_message)
    if code in _INSUFFICIENT_BALANCE_CODES:
        raise InsufficientBalanceError(error_message)
    if code in _ORDER_NOT_FOUND_CODES:
        raise OrderNotFoundError(error_message)
    if code in _INVALID_ORDER_CODES:
        raise InvalidOrderError(error_message)

    raise BrokerError(error_message)


class BingXResponseParsingError(UnexpectedBrokerResponseError):
    """A resposta JSON da BingX não seguiu o contrato esperado pelo mapper."""
