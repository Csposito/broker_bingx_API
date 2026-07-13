"""Configuração do BingXDemoBroker via variáveis de ambiente (12-factor).

Segurança por padrão: credenciais nunca são hardcoded, `api_secret` é
tratado como `SecretStr` (nunca aparece em logs/repr), e o flag
`demo_mode` é validado para IMPEDIR a inicialização do broker fora do
ambiente de demonstração (VST). Isto é uma salvaguarda de arquitetura,
não apenas de configuração: este projeto opera exclusivamente em VST.
"""
from __future__ import annotations

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class BingXSettings(BaseSettings):
    """Configurações de conexão com a API da BingX (ambiente Demo Trading/VST).

    Variáveis de ambiente esperadas (prefixo `BINGX_`):
        BINGX_API_KEY
        BINGX_API_SECRET
        BINGX_BASE_URL           (default: domínio oficial de VST)
        BINGX_RECV_WINDOW
        BINGX_TIMEOUT_SECONDS
        BINGX_MAX_RETRIES
        BINGX_DEMO_MODE          (DEVE permanecer true; validado abaixo)
    """

    model_config = SettingsConfigDict(env_prefix="BINGX_", env_file=".env", extra="ignore")

    api_key: SecretStr
    api_secret: SecretStr

    # Domínio oficial confirmado pelo suporte da BingX para VST (Demo Trading
    # de Perpetual Futures). Os PATHS dos endpoints seguem o mesmo contrato
    # da API de produção (swap v2); apenas o host muda.
    # Fonte: https://github.com/BingX-API/BingX-swap-api-doc/issues/26
    base_url: str = "https://open-api-vst.bingx.com"

    recv_window_ms: int = 5000
    timeout_seconds: float = 10.0
    max_retries: int = 3
    circuit_breaker_failure_threshold: int = 5
    circuit_breaker_recovery_seconds: float = 30.0

    demo_mode: bool = Field(default=True)

    @field_validator("demo_mode")
    @classmethod
    def _enforce_demo_only(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError(
                "Este broker está travado para operar exclusivamente em ambiente "
                "Demo/VST. Defina BINGX_DEMO_MODE=true. Trading com fundos reais "
                "não é suportado por esta plataforma."
            )
        return value

    @field_validator("base_url")
    @classmethod
    def _enforce_vst_domain(cls, value: str) -> str:
        if "vst" not in value.lower():
            raise ValueError(
                f"base_url '{value}' não parece ser o domínio de VST (open-api-vst.bingx.com). "
                "Esta é uma salvaguarda intencional para evitar apontar acidentalmente "
                "para o ambiente de produção da BingX."
            )
        return value.rstrip("/")
