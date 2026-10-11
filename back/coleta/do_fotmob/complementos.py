"""
O que o FotMob completa nos dados das outras fontes: os escudos e o xG.
"""

import logging
from datetime import date, datetime

from fontes import fonte_fotmob as fotmob
from fontes import pares_fotmob

log = logging.getLogger(__name__)


def completar_escudos(previsoes):
    """
    O escudo de quem ainda nao tem: os times das divisoes das planilhas (que
    nao trazem escudo nenhum) e qualquer outro que tenha vindo sem. Sai do
    FotMob, pelo par de cada time (fontes.pares_fotmob) - uma requisicao por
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
        log.info(f"  escudos completados pelo FotMob: {completados}")


def _escudos_da_liga(previsoes, liga, sem_escudo):
    """Completa os escudos de uma liga; devolve quantos (0 se o FotMob falhou)."""
    id_da_liga = pares_fotmob.LIGAS.get(liga)
    if not id_da_liga:
        return 0
    try:
        pares, _ = pares_fotmob.casar_times(
            sem_escudo, pares_fotmob.times_da_liga(id_da_liga)
        )
    except fotmob.ErroDoFotmob as erro:
        log.warning(f"  [AVISO] escudos de {liga} fora desta vez: {erro}")
        return 0
    completados = 0
    for p in previsoes:
        if p["league"] != liga:
            continue
        for lado in ("home", "away"):
            par = pares.get(p[lado])
            if par and not p.get(f"{lado}_crest"):
                p[f"{lado}_crest"] = fotmob.escudo(par[1])
                completados += 1
    return completados


# Ligas em que o xG do FotMob entra na forca do time (tabela_de_times.
# misturar_xg_nos_jogos), com o mesmo peso do Understat. Medido em
# ferramentas/backtest_xg_fotmob.py (26/09/2026): 5.887 jogos destas oito
# ligas, +0,63% de log loss [IC 95% +0,45%, +0,81%], nas duas metades do
# periodo e em sete das oito ligas. As ligas do Understat (Premier, La Liga,
# Serie A, Bundesliga, Ligue 1) seguem com o xG de la, ja medido.
LIGAS_COM_XG_DO_FOTMOB = frozenset({
    "Campeonato Brasileiro Série A", "Brasileirão Série B",
    "Campeonato Argentino", "Campeonato Colombiano",
    "Eredivisie", "Primeira Liga", "Championship", "Campeonato Belga",
})


def xg_do_fotmob(resultados, buscar_ate=40, dias_recentes=30):
    """
    O xG de cada jogo encerrado das LIGAS_COM_XG_DO_FOTMOB, no formato das
    partidas do Understat - e o que misturar_xg_nos_jogos consome. Os nomes
    ja sao os nossos (os de `resultados`), entao o casamento e direto.

    Separado de linhas_de_mercado_do_fotmob de proposito: aquela alimenta
    cartoes e escanteios, que nas ligas europeias ja vem das planilhas -
    passar estas ligas por la contaria esses jogos duas vezes.

    O historico vem do cache (baixar_detalhes_fotmob --xg); jogo recente sem
    detalhe e buscado aqui, ate `buscar_ate` por execucao.
    """
    das_ligas = [r for r in resultados if r["league"] in LIGAS_COM_XG_DO_FOTMOB]
    id_la = {}
    for liga in {r["league"] for r in das_ligas if r["fixture_id"] < fotmob.BASE_ID}:
        try:
            id_la.update(pares_fotmob.ids_dos_jogos(
                [r for r in das_ligas if r["league"] == liga], liga
            ))
        except fotmob.ErroDoFotmob as erro:
            log.warning(f"  [AVISO] sem par no FotMob para o xG de {liga}: {erro}")

    partidas, buscados = [], 0
    for r in das_ligas:
        if r["fixture_id"] >= fotmob.BASE_ID:
            id_fotmob = r["fixture_id"] - fotmob.BASE_ID
        elif r["fixture_id"] in id_la:
            id_fotmob = id_la[r["fixture_id"]]
        else:
            continue
        quando = datetime.fromisoformat(str(r["date"]).replace("Z", "+00:00")).date()
        resumo = fotmob.detalhes_em_cache(id_fotmob)
        recente = (date.today() - quando).days <= dias_recentes
        # Resumo de antes do xG entrar nele (sem a chave "xg"): jogo recente
        # e buscado de novo; historico fica para o baixar_detalhes_fotmob.
        if (resumo is None or "xg" not in resumo) and recente and buscados < buscar_ate:
            try:
                resumo = fotmob.detalhes(id_fotmob, refazer=resumo is not None)
                buscados += 1
            except fotmob.ErroDoFotmob as erro:
                log.warning(f"  [AVISO] detalhes do FotMob fora desta vez: {erro}")
                buscar_ate = 0
        xg = (resumo or {}).get("xg")
        if xg:
            partidas.append({
                "liga": r["league"], "data": quando, "casa": r["home"],
                "fora": r["away"], "xg_casa": xg[0], "xg_fora": xg[1],
            })
    return partidas
