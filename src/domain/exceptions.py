"""Hierarquia de exceções de domínio para o subsistema de corretoras.

Toda implementação de `IBrokerAdapter` DEVE traduzir erros específicos da
corretora (códigos HTTP, códigos de erro proprietários, timeouts) para esta
hierarquia. Isso garante que as camadas de aplicação (Risk Engine, Strategy
Engine, Order Service) nunca dependam de detalhes de infraestrutura,
respeitando a Regra de Dependência da Clean Architecture.
"""
from __future__ import annotations


class BrokerError(Exception):
    """Exceção base para qualquer falha originada em um Broker Adapter."""

    def __init__(self, message: str, *, cause: Exception | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.cause = cause


class BrokerConnectionError(BrokerError):
    """Falha ao estabelecer ou manter conexão com a corretora (rede, DNS, TLS)."""


class BrokerAuthenticationError(BrokerError):
    """Credenciais inválidas, assinatura incorreta ou permissões insuficientes."""


class BrokerTimeoutError(BrokerError):
    """A corretora não respondeu dentro do tempo limite configurado."""


class BrokerRateLimitExceededError(BrokerError):
    """O limite de requisições da corretora foi excedido (HTTP 429 ou equivalente)."""

    def __init__(self, message: str, *, retry_after_seconds: float | None = None) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class InvalidOrderError(BrokerError):
    """A ordem enviada é inválida segundo as regras da corretora (símbolo, lote, preço)."""


class InsufficientBalanceError(BrokerError):
    """Saldo (VST) insuficiente para abrir/manter a posição solicitada."""


class OrderNotFoundError(BrokerError):
    """A ordem referenciada não existe ou já foi processada/expirada."""


class PositionNotFoundError(BrokerError):
    """A posição referenciada não existe para o símbolo/lado informado."""


class BrokerCircuitOpenError(BrokerError):
    """O circuit breaker está aberto: chamadas estão sendo bloqueadas preventivamente."""


class UnexpectedBrokerResponseError(BrokerError):
    """A resposta da corretora não pôde ser interpretada (contrato inesperado)."""
