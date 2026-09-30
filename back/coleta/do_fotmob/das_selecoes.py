"""
As selecoes: os jogos pelo FotMob e os gols esperados pelo Elo (as de
clube nao servem: selecao joga pouco e contra adversarios de outro nivel).
"""

import logging

from coleta.do_fotmob.ligas import anotar_antes_do_jogo
from coleta.principais import linha_de_resultado
from fontes import fonte_eloratings as eloratings
from fontes import fonte_football_data_org as api
from fontes import fonte_fotmob as fotmob
from modelo import selecoes
from nucleo import opcoes

log = logging.getLogger(__name__)


def _onde_vai_ser(partidas, dias=3, teto=60):
    """
    O pais do estadio dos jogos de selecao dos proximos dias, pela pagina
    de cada um no FotMob: e o que diz se o jogo e em campo neutro (Mexico x
    Colombia em Baltimore). Vem junto o arbitro, os desfalques e a
    escalacao (anotar_antes_do_jogo). Uma requisicao por jogo, so nos
    proximos `dias`.
    """
    consultados = 0
    for partida in partidas:
        if consultados >= teto or not api.esta_dentro_da_janela(partida, dias):
            continue
        try:
            anotar_antes_do_jogo(partida, partida["id"] - fotmob.BASE_ID)
        except fotmob.ErroDoFotmob:
            return
        consultados += 1


def coletar_selecoes_do_fotmob():
    """
    Os jogos de selecao das competicoes com S em config/ligas_fotmob.txt: os
    marcados (para prever) e os encerrados da temporada (so para conferir).

    Nao viram tabela de time: a forca de uma selecao vem do Elo
    (modelo.selecoes), nao de gols contra adversarios de confederacoes que
    quase nunca se cruzam.
    """
    marcados: list = []
    encerrados: list = []
    competicoes = fotmob.ler_competicoes_de_selecoes()
    if not competicoes:
        return marcados, encerrados
    log.info("")
    log.info("Jogos de seleção (FotMob; gols esperados pelo Elo)")
    for liga, nome in competicoes:
        try:
            dados = fotmob.temporada(liga)
        except fotmob.ErroDoFotmob as erro:
            log.warning(f"  [AVISO] {nome}: {erro}")
            continue
        todas = fotmob.partidas(dados, fotmob.codigo(liga, de_selecoes=True), nome)
        a_jogar = [
            p for p in todas
            if p["status"] == "TIMED"
            and api.esta_dentro_da_janela(p, opcoes.DIAS_A_FRENTE)
        ]
        _onde_vai_ser(a_jogar)
        marcados.extend(a_jogar)
        # Cancelados e adiados vao junto: pipeline/coleta.py separa para o banco.
        marcados.extend(p for p in todas if api.fora_de_jogo_recente(p))
        encerrados.extend(
            linha_de_resultado(p, nome, "", opcoes.TEMPORADA_ATUAL)
            for p in todas if p["status"] == "FINISHED"
        )
        log.info(f"  {nome}: {len(a_jogar)} jogos marcados")
    return marcados, encerrados


def gols_esperados_das_selecoes(marcados):
    """
    Os gols esperados dos jogos de selecao marcados, pelo Elo. Vazio se nao
    houver jogo de selecao, ou se o eloratings estiver fora do ar - ai esses
    jogos so ficam de fora do painel desta vez.
    """
    # Os das competicoes com S no FotMob, e Copa e Eurocopa da
    # football-data.org: selecao e selecao, venha de onde vier.
    jogos = [
        p for p in marcados
        if (p.get("competition") or {}).get("code", "").startswith("FMS")
        or (p.get("competition") or {}).get("code")
        in selecoes.TORNEIOS_EM_CAMPO_NEUTRO
    ]
    if not jogos:
        return {}
    try:
        historico = eloratings.resultados(desde=2010)
        elo = eloratings.elo_atual()
        nomes = eloratings.nomes_das_selecoes()
    except eloratings.ErroDoEloratings as erro:
        log.warning(f"  [AVISO] sem Elo das seleções desta vez: {erro}")
        return {}
    modelo = selecoes.ModeloDeSelecoes()
    if not modelo.ajustar(historico):
        # Em voz alta: calado, os jogos de selecao somem do painel sem que
        # ninguem saiba por que (aconteceu na primeira execucao no GitHub).
        log.warning(
            f"  [AVISO] modelo das seleções não ajustou: {len(historico)} jogos "
            f"no histórico do eloratings, {len(elo)} no ranking, "
            f"{len(nomes)} nomes"
        )
        return {}
    amistosos = {fotmob.codigo(fotmob.AMISTOSOS_DE_SELECOES, de_selecoes=True)}
    saida = selecoes.gols_esperados_dos_jogos(
        jogos, modelo, elo, selecoes.codigos_por_nome(nomes, elo), amistosos
    )
    if len(saida) < len(jogos):
        log.warning(
            f"  [AVISO] Elo em {len(saida)} de {len(jogos)} jogos de seleção "
            f"(os outros: nome sem par no eloratings)"
        )
    return saida
