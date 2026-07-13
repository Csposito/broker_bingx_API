"""Value Object para o par de negociação (par de futuros perpétuos)."""
from __future__ import annotations

import re
from dataclasses import dataclass

_SYMBOL_PATTERN = re.compile(r"^[A-Z0-9]+-[A-Z0-9]+$")


@dataclass(frozen=True, slots=True)
class Symbol:
    """Representa um símbolo negociável, ex.: `BTC-USDT`.

    Normaliza para caixa alta e valida o formato `BASE-QUOTE` utilizado
    pela BingX Perpetual Futures API (v2/v3). Manter esta validação no
    domínio evita que símbolos malformados cheguem à infraestrutura.
    """

    value: str

    def __post_init__(self) -> None:
        normalized = self.value.upper().strip()
        if not _SYMBOL_PATTERN.match(normalized):
            raise ValueError(
                f"Formato de símbolo inválido: {self.value!r}. Esperado 'BASE-QUOTE', ex.: 'BTC-USDT'."
            )
        object.__setattr__(self, "value", normalized)

    @property
    def base_asset(self) -> str:
        return self.value.split("-")[0]

    @property
    def quote_asset(self) -> str:
        return self.value.split("-")[1]

    def __str__(self) -> str:
        return self.value
