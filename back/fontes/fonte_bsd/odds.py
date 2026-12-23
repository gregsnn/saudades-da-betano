"""
A media das odds das casas (o "consensus" da BSD, que a chave gratis da). Uma
lista so para todos os jogos, pelo que mudou nas ultimas horas: uns dez
pedidos por execucao, e nao um por jogo.
"""

import logging
from collections import defaultdict
from datetime import UTC, datetime, timedelta

from fontes.fonte_bsd import rede

log = logging.getLogger(__name__)

# A BSD rele o jogo distante a cada 4 horas e grava o fechamento no apito.
# Com 30 horas, uma noite de PC desligado nao perde o fechamento de ninguem.
HORAS_PARA_TRAS = 30

# (mercado, resultado) na BSD -> o nosso nome.
PRECOS = {
    ("1x2", "HOME"): "casa",
    ("1x2", "DRAW"): "empate",
    ("1x2", "AWAY"): "fora",
    ("over_under_25", "over"): "mais_2_5",
    ("over_under_25", "under"): "menos_2_5",
    ("over_under_15", "over"): "mais_1_5",
    ("over_under_15", "under"): "menos_1_5",
    ("over_under_35", "over"): "mais_3_5",
    ("over_under_35", "under"): "menos_3_5",
}
# So servem para comparar com o preco: a falha neles nao derruba a previsao.
OPCIONAIS = ("over_under_15", "over_under_35")
MOMENTOS = {"atual": "decimal_odds", "abertura": "opening_decimal_odds",
            "fechamento": "closing_decimal_odds"}


def _juntar(linhas):
    """
    {id do jogo na BSD: {casas, atual, abertura, fechamento}}. A BSD reparte as
    casas do mesmo jogo em ate quatro "consensus", cada um com a media de um
    grupo: o preco e a media deles pelo tamanho do grupo, e `casas`, quantas
    dao o vencedor. Ate 23/12/2026 valia so o ultimo grupo da lista, e jogo com
    dezenas de casas passava por ter uma ou duas.
    """
    grupos: dict = defaultdict(list)
    for linha in linhas:
        preco = PRECOS.get((linha.get("market"), linha.get("outcome")))
        if preco and linha.get("event_id"):
            grupos[int(linha["event_id"]), preco].append(linha)
    jogos: dict = {}
    for (evento, preco), do_preco in grupos.items():
        jogo = jogos.setdefault(evento, {
            "casas": None, **{momento: {} for momento in MOMENTOS}})
        for momento, campo in MOMENTOS.items():
            com_preco = [(float(g[campo]), g.get("bookmaker_count") or 1)
                         for g in do_preco if g.get(campo)]
            if com_preco:
                jogo[momento][preco] = (sum(odd * n for odd, n in com_preco)
                                        / sum(n for _, n in com_preco))
        if preco in ("casa", "empate", "fora"):
            quantas = sum(g.get("bookmaker_count") or 0 for g in do_preco)
            jogo["casas"] = (quantas if jogo["casas"] is None
                             else min(jogo["casas"], quantas))
    return jogos


def medias_das_casas(horas=HORAS_PARA_TRAS):
    """As medias que a BSD releu nas ultimas `horas`, por id do jogo la."""
    desde = (datetime.now(UTC) - timedelta(hours=horas)).strftime("%Y-%m-%dT%H:%M:%SZ")
    linhas: list = []
    for mercado in dict.fromkeys(m for m, _ in PRECOS):
        try:
            linhas += rede.buscar_tudo("/odds/", {
                "market": mercado, "bookmaker_slug": "consensus",
                "updated_after": desde})
        except rede.ErroDaBsd as erro:
            if mercado not in OPCIONAIS:
                raise
            log.warning(f"  [AVISO] BSD sem as odds de {mercado}: {erro}")
    return _juntar(linhas)
