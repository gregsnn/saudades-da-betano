"""
Dos jogos para os times: uma linha por time por competicao, com os jogos
antigos valendo menos, e o aviso de quem ficou de fora por falta de historico.
"""

import logging

import pandas as pd

from coleta.do_fotmob import (
    xg_do_fotmob,
)
from fontes import fonte_understat
from modelo import (
    tabela_de_times,
)
from nucleo import opcoes

log = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Dos jogos para os times
# --------------------------------------------------------------------------


def _peso_por_idade(idade_em_dias):
    """Decaimento exponencial: um ano atras vale metade de hoje."""
    return 0.5 ** (max(idade_em_dias, 0) / opcoes.MEIA_VIDA_EM_DIAS)


def montar_os_times(jogos_por_time, resultados):
    """
    A tabela de times, com o xG ja misturado onde ha.

    Devolve tambem o quadro de jogos e as partidas da Understat ja buscadas
    - `prever_os_jogos` repassa as partidas para `ajustes_de_estilo` (deep
    completions), que senao buscaria e casaria nome de novo por conta
    propria, com a mesma fonte e o mesmo resultado.
    """
    quadro = pd.DataFrame(jogos_por_time)
    quadro["date"] = pd.to_datetime(quadro["date"], utc=True, format="mixed")

    idade = (
        pd.Timestamp.now(tz="UTC") - quadro["date"]
    ).dt.total_seconds() / 86400
    quadro["w"] = 0.5 ** (
        idade.clip(lower=0) / opcoes.MEIA_VIDA_EM_DIAS
    )

    for resultado in resultados:
        dias = (
            pd.Timestamp.now(tz="UTC") - pd.Timestamp(resultado["date"])
        ).total_seconds() / 86400
        resultado["weight"] = _peso_por_idade(dias)

    # O xG entra antes da tabela: e ele que alimenta a forca de cada time nas
    # seis ligas cobertas. Fonte fora do ar nao pode derrubar o resto - sem
    # xG o modelo volta a ser o de gols, que e o que sempre foi.
    try:
        partidas_da_understat = fonte_understat.carregar()
    except Exception as erro:
        log.info("")
        log.warning(f"  (sem xG nem ajuste de profundidade desta vez: {erro})")
        partidas_da_understat = []

    # O xG do FotMob nas ligas que o Understat nao cobre (Brasileirao A e B,
    # Argentino, Colombiano, Eredivisie, Portugal, Championship, Belgica):
    # mesma mistura, mesmo peso - medido em ferramentas/backtest_xg_fotmob.py.
    try:
        partidas_do_fotmob = xg_do_fotmob(resultados)
    except Exception as erro:
        log.info("")
        log.warning(f"  (sem o xG do FotMob desta vez: {erro})")
        partidas_do_fotmob = []

    try:
        quadro, com_xg = tabela_de_times.misturar_xg_nos_jogos(
            quadro, list(partidas_da_understat) + partidas_do_fotmob
        )
        if com_xg:
            log.info("")
            log.info(f"  xG em {com_xg} de {len(quadro)} partidas coletadas")
    except Exception as erro:
        log.info("")
        log.warning(f"  (sem xG desta vez: {erro})")
        quadro["gf_modelo"] = quadro["gf"].astype(float)
        quadro["ga_modelo"] = quadro["ga"].astype(float)

    todos = tabela_de_times.montar(quadro)
    times = todos[todos["games"] >= opcoes.JOGOS_MINIMOS].copy()
    _avisar_sobre_times_de_fora(todos, times)

    if times.empty:
        raise SystemExit(
            f"Nenhum time atingiu {opcoes.JOGOS_MINIMOS} jogos. Reduza "
            "MIN_GAMES no .env ou espere a temporada avançar."
        )

    times = tabela_de_times.acrescentar_forcas(times, quadro)
    times = tabela_de_times.acrescentar_notas(times)
    return times, quadro, partidas_da_understat


def _avisar_sobre_times_de_fora(todos, mantidos):
    """
    Sem este aviso, uma liga inteira some do painel em silencio.

    Acontece no comeco da temporada, quando ninguem jogou o bastante ainda -
    e a pessoa procura um bug que nao existe.
    """
    de_fora = todos[todos["games"] < opcoes.JOGOS_MINIMOS]
    if de_fora.empty:
        return

    log.info("")
    for liga, subconjunto in de_fora.groupby("league"):
        restaram = (
            int((mantidos["league"] == liga).sum())
            if not mantidos.empty else 0
        )
        destino = (
            "liga inteira fora do relatório" if restaram == 0
            else f"{restaram} times mantidos"
        )
        log.warning(
            f"  [AVISO] {liga}: {len(subconjunto)} times com menos de "
            f"{opcoes.JOGOS_MINIMOS} jogos - {destino}"
        )
    log.info(
        f"  Para incluir esses times, reduza MIN_GAMES "
        f"(hoje {opcoes.JOGOS_MINIMOS}) no arquivo .env."
    )
