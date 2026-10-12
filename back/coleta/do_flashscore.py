"""
O Flashscore como ultima fonte do placar: so para as ligas que ele cobre
(fontes.fonte_flashscore.RESERVA) e so para o jogo que a conferencia esperou
e nenhuma outra fonte (football-data.org, FotMob, planilha) deu. Ate
12/10/2026 ele so trazia estatisticas; o placar que ele da entra na
precedencia por ultimo (fontes/identidade_do_jogo.py).
"""

import logging
import time
from datetime import timedelta

from fontes import fonte_flashscore as flashscore
from fontes.identidade_do_jogo import FLASHSCORE, instante, observacao

log = logging.getLogger(__name__)

# Cada liga da temporada atual custa uma pagina e ate 19 pedidos de um
# segundo: poucas por execucao, as outras ficam para a proxima.
LIGAS_POR_EXECUCAO = 4
SEGUNDOS_ENTRE_EXECUCOES = 2 * 3600
# O jogo do Flashscore pode estar um dia fora do nosso (fuso).
FOLGA = timedelta(days=1)


def observacoes_de_reserva(pendentes, agora=None):
    """
    Os jogos do Flashscore que podem ser os das previsoes `pendentes` (dicts
    com league, date...), como observacoes para a identidade: quem casa o
    jogo com a previsao, por liga, dia e nome, e a casos/identidade.py.
    Sao poucas ligas por execucao, em rodizio (a cada 2 horas comeca numa
    diferente): a que o Flashscore nunca devolve nao toma o lugar das outras.
    Flashscore fora do ar: avisa e devolve o que ja leu.
    """
    por_temporada: dict = {}
    for p in pendentes:
        if p["league"] in flashscore.RESERVA:
            ano = flashscore.temporada_do_jogo(p["league"], instante(p["date"]))
            por_temporada.setdefault((p["league"], ano), []).append(instante(p["date"]))
    chaves = sorted(por_temporada, key=lambda k: (k[0], k[1] or 0))
    if chaves:
        quando = time.time() if agora is None else agora.timestamp()
        desvio = int(quando // SEGUNDOS_ENTRE_EXECUCOES) % len(chaves)
        chaves = chaves[desvio:] + chaves[:desvio]
    saida: list = []
    for liga, ano in chaves[:LIGAS_POR_EXECUCAO]:
        datas = por_temporada[(liga, ano)]
        try:
            jogos = flashscore.jogos_da_temporada(liga, ano)
        except flashscore.ErroDoFlashscore as erro:
            log.warning(f"  [AVISO] Flashscore fora desta vez: {erro}")
            break
        de, ate = min(datas) - FOLGA, max(datas) + FOLGA
        saida += [
            observacao(FLASHSCORE, j["id"], liga, j["casa"], j["fora"], j["inicio"],
                       tuple(j["gols"]))
            for j in jogos if de <= instante(j["inicio"]) <= ate
        ]
    return saida
