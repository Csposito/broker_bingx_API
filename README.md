# Broker Adapter — Plataforma de Trading Demo BingX (VST)

Módulo de abstração de corretoras, seguindo Clean Architecture + DDD. É a
base sobre a qual Order Service, Position Service, Account Service, Risk
Engine e Strategy Engine serão construídos nas próximas etapas.

## Instalação

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env  # preencha BINGX_API_KEY / BINGX_API_SECRET (conta demo)
```

## Rodar os testes

```bash
pytest -v --cov=src --cov-report=term-missing
```

> Os testes rodam 100% offline: `MockBroker` não faz I/O, e `BingXDemoBroker`
> é testado com `respx` interceptando `httpx` — nenhuma chamada real é feita.

## Estrutura

```
src/
├── domain/
│   ├── enums.py                # OrderSide, OrderType, OrderStatus, etc.
│   ├── exceptions.py           # Hierarquia BrokerError (agnóstica de corretora)
│   ├── value_objects/          # Money, Symbol (imutáveis, autovalidados)
│   └── entities/                # Balance, Order, Position, Ticker, Candle
├── application/
│   ├── dto/order_requests.py    # PlaceOrderRequest, CancelOrderRequest, ClosePositionRequest
│   └── ports/broker_adapter.py  # IBrokerAdapter (a interface central)
├── infrastructure/
│   └── brokers/
│       ├── base/                 # CircuitBreaker e retry_policy reutilizáveis
│       ├── bingx/                # BingXDemoBroker + config + http_client + mapper
│       └── mock/                 # MockBroker (testes / dev local)
tests/
├── conftest.py
└── unit/brokers/
    ├── test_mock_broker.py
    └── test_bingx_demo_broker.py
```

## Por que esta arquitetura

**`IBrokerAdapter` como Port.** Nenhuma camada de aplicação (futura) importa
`httpx`, `BingXSettings` ou qualquer detalhe de infraestrutura. Isso é
Inversão de Dependência (o "D" do SOLID) aplicada: o domínio define o
contrato, a infraestrutura o implementa. Trocar `BingXDemoBroker` por
`PaperTradingBroker` no futuro é uma mudança de *composição* (injeção de
dependência no container/factory), não de código de negócio.

**Anti-Corruption Layer (`mapper.py`).** A BingX pode mudar nomes de campo,
formatos de data ou estrutura de envelope a qualquer momento. Isolar essa
tradução em um único módulo significa que uma mudança de contrato da
corretora nunca vaza para entidades de domínio, casos de uso ou testes que
dependem delas.

**Resiliência em camadas.** `CircuitBreaker` protege o sistema de falhas em
cascata quando a BingX está instável; `retry_policy` reexecuta apenas
falhas transitórias de rede (nunca erros de negócio, para não duplicar
ordens). Ambos são genéricos (`infrastructure/brokers/base/`) e reutilizáveis
por qualquer outro adapter de I/O que a plataforma vier a ter (ex.: outro
provedor de dados de mercado).

**Segurança por padrão.** `BingXSettings` recusa inicializar se
`demo_mode != true` ou se `base_url` não apontar para o domínio VST — uma
salvaguarda de *arquitetura*, não apenas de configuração, para impedir que
esta plataforma opere acidentalmente contra fundos reais.

## ⚠️ Nota importante sobre os endpoints BingX

O endpoint e esquema de assinatura de criação de ordem
(`POST /openApi/swap/v2/trade/order`, domínio `open-api-vst.bingx.com`,
HMAC-SHA256 sobre query string ordenada, header `X-BX-APIKEY`) foram
confirmados com o suporte oficial da BingX. Os demais paths em
`endpoints.py` (`balance`, `positions`, `openOrders`, `ticker`, `klines`)
seguem a convenção pública da BingX Swap V2/V3 API, mas **não foram
validados contra uma chamada real** neste ambiente de desenvolvimento (sem
acesso à internet). Antes de operar com sua conta demo:

1. Valide cada path em `endpoints.py` contra https://bingx-api.github.io/docs/
2. Valide os nomes de campo em `mapper.py` contra uma resposta JSON real
3. Rode os testes de integração (a criar na próxima etapa) contra a conta
   demo real antes de conectar ao Strategy Engine

## Melhorias futuras

- WebSocket market data stream (`MarketDataService`) reaproveitando `IBrokerAdapter`
  como fonte de fallback via REST.
- Cache Redis para `get_ticker`/`get_candles` com TTL curto, reduzindo rate-limit hits.
- Testes de integração reais contra `open-api-vst.bingx.com` (marcados `@pytest.mark.integration`,
  fora do pipeline padrão de CI, executados sob demanda).
- Idempotency key determinística (`client_order_id` hash da estratégia+timestamp)
  para tornar `place_order` seguro sob retry.
- Structured logging com `correlation_id` propagado via `contextvars` em todas
  as chamadas HTTP (integração com OpenTelemetry na próxima fase).
- `PaperTradingBroker`: reaproveita `MockBroker` como base, mas persiste
  estado em PostgreSQL/Redis em vez de memória, para simulação de longo prazo.
