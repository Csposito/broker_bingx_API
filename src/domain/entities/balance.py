"""Entidade de saldo de conta (ambiente demo VST)."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from src.domain.value_objects.money import Money


@dataclass(frozen=True, slots=True)
class Balance:
    """Snapshot do saldo de uma conta de futuros na corretora.

    Todos os valores são expressos em VST (Virtual USDT) quando a
    implementação for `BingXDemoBroker`, garantindo que nenhum valor
    financeiro real jamais transite pelo sistema.
    """

    asset: str
    total_equity: Money
    available_balance: Money
    used_margin: Money
    unrealized_pnl: Money

    @property
    def margin_ratio(self) -> Decimal:
        """Percentual de margem utilizada em relação ao equity total."""
        if self.total_equity.amount == 0:
            return Decimal("0")
        return (self.used_margin.amount / self.total_equity.amount) * Decimal("100")
