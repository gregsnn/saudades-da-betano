"""
O que a BSD completa nos dados das outras fontes: os escudos e o xG.
"""

import logging
from datetime import date, datetime, timedelta

from coleta.da_bsd.historico import COTA_GUARDADA
from fontes import fonte_bsd as bsd
from fontes import pares_bsd
from nucleo import opcoes

log = logging.getLogger(__name__)


def completar_escudos(previsoes):
    """
    O escudo de quem ainda nao tem: os times das divisoes das planilhas (que
    nao trazem escudo nenhum) e qualquer outro que tenha vindo sem. Sai do
    BSD, pelo par de cada time (fontes.pares_bsd) - uma requisicao por
    liga por semana, e so das ligas com escudo faltando.
    """
    faltando: dict = {}
    for p in previsoes:
        for lado in ("home", "away"):
            if not p.get(f"{lado}_crest"):
                faltando.setdefault(p["league"], set()).add(p[lado])
    completados = sum(
        _escudos_da_liga(previsoes, liga, sem_escudo)
        for liga, sem_escudo in faltando.items()
    )
    if completados:
        log.info(f"  escudos completados pela BSD: {completados}")


def _escudos_da_liga(previsoes, liga, sem_escudo):
    """Completa os escudos de uma liga; devolve quantos (0 se a BSD falhou)."""
    id_da_liga = pares_bsd.LIGAS.get(liga)
    if not id_da_liga:
        return 0
    try:
        pares, _ = pares_bsd.casar_times(
            sem_escudo, pares_bsd.times_da_liga(id_da_liga)
        )
    except bsd.ErroDaBsd as erro:
        log.warning(f"  [AVISO] escudos de {liga} fora desta vez: {erro}")
        return 0
    completados = 0
    for p in previsoes:
        if p["league"] != liga:
            continue
        for lado in ("home", "away"):
            par = pares.get(p[lado])
            if par and not p.get(f"{lado}_crest"):
                p[f"{lado}_crest"] = bsd.escudo(par[1])
                completados += 1
    return completados


# Ligas em que o xG da BSD entra na forca do time (tabela_de_times.
# misturar_xg_nos_jogos), com o mesmo peso do Understat. Medido em
# ferramentas/backtest_xg_bsd.py (26/09/2026, com o xG do FotMob): 5.887
# jogos destas oito ligas, +0,63% de log loss [IC 95% +0,45%, +0,81%],
# nas duas metades do periodo e em sete das oito ligas. As ligas do Understat
# (Premier, La Liga, Serie A, Bundesliga, Ligue 1) seguem com o xG de la, ja medido.
LIGAS_COM_XG_DA_BSD = frozenset({
    "Campeonato Brasileiro Série A", "Brasileirão Série B",
    "Campeonato Argentino", "Campeonato Colombiano",
    "Eredivisie", "Primeira Liga", "Championship", "Campeonato Belga",
})


# Jogos antigos sem xG completados por execucao, um pedido cada, enquanto a
# cota do dia deixar (historico.COTA_GUARDADA).
XG_ANTIGO_POR_EXECUCAO = 150


def _pela_vez(jogo):
    """A ordem da fila: do mais novo para o mais velho."""
    return str(jogo["date"])


def xg_da_bsd(resultados, buscar_ate=40, dias_recentes=30,
              historico_ate=XG_ANTIGO_POR_EXECUCAO):
    """
    O xG de cada jogo encerrado das LIGAS_COM_XG_DA_BSD, no formato das
    partidas do Understat - e o que misturar_xg_nos_jogos consome. Os nomes
    ja sao os nossos (os de `resultados`), entao o casamento e direto.

    Separado de linhas_de_mercado_da_bsd de proposito: aquela alimenta
    cartoes e escanteios, que nas ligas europeias ja vem das planilhas -
    passar estas ligas por la contaria esses jogos duas vezes.

    O jogo recente sem detalhe e buscado, ate `buscar_ate` por execucao; os
    antigos, aos poucos, ate `historico_ate` (ou de uma vez, com
    ferramentas/baixar_detalhes_bsd.py).
    """
    das_ligas = [r for r in resultados if r["league"] in LIGAS_COM_XG_DA_BSD]
    id_la = {}
    for liga in {r["league"] for r in das_ligas if r["fixture_id"] < bsd.BASE_ID}:
        try:
            id_la.update(pares_bsd.ids_dos_jogos(
                [r for r in das_ligas if r["league"] == liga], liga
            ))
        except bsd.ErroDaBsd as erro:
            log.warning(f"  [AVISO] sem par na BSD para o xG de {liga}: {erro}")

    partidas, cabem = [], {True: buscar_ate, False: historico_ate}
    for r in sorted(das_ligas, key=_pela_vez, reverse=True):
        if r["fixture_id"] >= bsd.BASE_ID:
            id_bsd = r["fixture_id"] - bsd.BASE_ID
        elif r["fixture_id"] in id_la:
            id_bsd = id_la[r["fixture_id"]]
        else:
            continue
        quando = datetime.fromisoformat(str(r["date"]).replace("Z", "+00:00")).date()
        resumo = bsd.detalhes_em_cache(id_bsd)
        recente = (date.today() - quando).days <= dias_recentes
        if resumo is None and cabem[recente] > 0 and (
                recente or bsd.cabem(COTA_GUARDADA)):
            try:
                resumo = bsd.numeros(id_bsd, date.today() - quando <= timedelta(
                    days=opcoes.DIAS_PARA_NOVA_TENTATIVA))
                cabem[recente] -= 1
            except bsd.ErroDaBsd as erro:
                log.warning(f"  [AVISO] detalhes da BSD fora desta vez: {erro}")
                cabem = {True: 0, False: 0}
        xg = (resumo or {}).get("xg")
        if xg:
            partidas.append({
                "liga": r["league"], "data": quando, "casa": r["home"],
                "fora": r["away"], "xg_casa": xg[0], "xg_fora": xg[1],
            })
    return partidas
