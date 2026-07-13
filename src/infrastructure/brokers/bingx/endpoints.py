"""Catálogo centralizado de endpoints da BingX Swap (Perpetual Futures) API.

IMPORTANTE — leia antes de usar em produção:
O endpoint e o esquema de autenticação de `ORDER_CREATE` (POST
/openApi/swap/v2/trade/order) foram confirmados diretamente com o suporte
oficial da BingX para o domínio VST (ver referência no config.py). Os
demais paths abaixo seguem a convenção pública da BingX Swap V2 API, mas
como a BingX versiona e ajusta endpoints com alguma frequência, é
responsabilidade do time validar cada path contra a documentação oficial
atual (https://bingx-api.github.io/docs/) antes do primeiro deploy e
sempre que a BingX publicar um changelog de API.
"""
from __future__ import annotations

from enum import Enum


class BingXEndpoint(str, Enum):
    # Conta
    BALANCE = "/openApi/swap/v2/user/balance"

    # Posições
    POSITIONS = "/openApi/swap/v2/user/positions"

    # Ordens — path e semântica confirmados oficialmente para VST.
    ORDER_CREATE = "/openApi/swap/v2/trade/order"
    ORDER_CANCEL = "/openApi/swap/v2/trade/order"
    ORDER_QUERY = "/openApi/swap/v2/trade/order"
    OPEN_ORDERS = "/openApi/swap/v2/trade/openOrders"
    ALL_ORDERS = "/openApi/swap/v2/trade/allOrders"
    CLOSE_ALL_POSITIONS = "/openApi/swap/v2/trade/closeAllPositions"

    # Dados de mercado
    TICKER = "/openApi/swap/v2/quote/ticker"
    KLINES = "/openApi/swap/v3/quote/klines"
