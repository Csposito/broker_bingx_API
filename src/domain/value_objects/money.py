"""Value Object monetário, imutável e seguro para operações financeiras."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


@dataclass(frozen=True, slots=True)
class Money:
    """Representa um valor monetário associado a uma moeda.

    Utiliza `Decimal` obrigatoriamente para evitar erros de ponto flutuante
    em cálculos financeiros (PnL, margem, saldo). Nunca deve ser instanciado
    a partir de `float` diretamente sem conversão explícita via `str`.
    """

    amount: Decimal
    currency: str = "VST"  # Virtual USDT (ambiente demo BingX)

    def __post_init__(self) -> None:
        try:
            normalized = self.amount if isinstance(self.amount, Decimal) else Decimal(str(self.amount))
        except InvalidOperation as exc:
            raise ValueError(f"Valor monetário inválido: {self.amount!r}") from exc
        object.__setattr__(self, "amount", normalized)
        object.__setattr__(self, "currency", self.currency.upper())

    def __add__(self, other: "Money") -> "Money":
        self._assert_same_currency(other)
        return Money(self.amount + other.amount, self.currency)

    def __sub__(self, other: "Money") -> "Money":
        self._assert_same_currency(other)
        return Money(self.amount - other.amount, self.currency)

    def __neg__(self) -> "Money":
        return Money(-self.amount, self.currency)

    def is_positive(self) -> bool:
        return self.amount > 0

    def is_negative(self) -> bool:
        return self.amount < 0

    def _assert_same_currency(self, other: "Money") -> None:
        if self.currency != other.currency:
            raise ValueError(
                f"Não é possível operar valores de moedas diferentes: "
                f"{self.currency} != {other.currency}"
            )

    def __str__(self) -> str:
        return f"{self.amount} {self.currency}"
