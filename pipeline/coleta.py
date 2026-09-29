"""
A coleta: tres fontes, um formato so (o detalhe de cada uma fica em
coleta/): os jogos encerrados, os marcados e o que vem de fora (FotMob,
planilhas, Understat, selecoes).
"""

import logging

from coleta.do_fotmob import (
    coletar_do_fotmob,
    coletar_selecoes_do_fotmob,
    escalar_arbitros_da_football_data,
)
from coleta.principais import (
    coletar_da_api,
    coletar_das_planilhas_publicas,
    traduzir_times_da_champions,
)

log = logging.getLogger(__name__)

# Sem isto o console do Windows (cp1252) imprime "S?rie" e pode quebrar.


# --------------------------------------------------------------------------
# Coleta: tres fontes, um formato so (o detalhe de cada uma fica em coleta/)
# --------------------------------------------------------------------------


def coletar_tudo():
    """As tres fontes juntas, prontas para virar tabela."""
    jogos, resultados, marcados = coletar_da_api()

    try:
        outros_jogos, outros_resultados, outros_marcados = (
            coletar_das_planilhas_publicas()
        )
        jogos += outros_jogos
        resultados += outros_resultados
        marcados += outros_marcados
    except Exception as erro:
        log.info("")
        log.warning(f"  [AVISO] divisões da segunda fonte fora desta execução: {erro}")

    # Os nomes de cada liga ate aqui: e para eles que os times das copas do
    # FotMob sao traduzidos.
    nomes_por_liga: dict = {}
    for linha in jogos:
        nomes_por_liga.setdefault(linha["league"], set()).add(linha["team"])
    try:
        outros_jogos, outros_resultados, outros_marcados = coletar_do_fotmob(
            nomes_por_liga
        )
        jogos += outros_jogos
        resultados += outros_resultados
        marcados += outros_marcados
    except Exception as erro:
        log.info("")
        log.warning(f"  [AVISO] ligas do FotMob fora desta execução: {erro}")

    # Depois do FotMob: quem ja tem liga de la (com o nome continental) fica
    # de fora, e sobra so quem joga liga das planilhas.
    try:
        traduzidos = traduzir_times_da_champions(jogos, resultados, marcados)
        if traduzidos:
            log.info("")
            log.info("Times da Champions com o nome da liga deles (planilhas):")
            for de, para in sorted(traduzidos.items()):
                log.info(f"  {de} -> {para}")
    except Exception as erro:
        log.warning(f"  [AVISO] nomes da Champions sem tradução desta vez: {erro}")

    try:
        escalar_arbitros_da_football_data(marcados)
    except Exception as erro:
        log.warning(f"  [AVISO] árbitros da football-data.org fora desta vez: {erro}")

    # Selecoes: marcados entram na previsao; encerrados, so na conferencia -
    # fora das medias de liga, que calibram os clubes.
    resultados_de_selecoes = []
    try:
        marcados_de_selecoes, resultados_de_selecoes = coletar_selecoes_do_fotmob()
        marcados += marcados_de_selecoes
    except Exception as erro:
        log.info("")
        log.warning(f"  [AVISO] jogos de seleção fora desta execução: {erro}")

    if not jogos:
        raise SystemExit(
            "Nenhum dado coletado. Verifique os códigos das competições e a "
            "temporada em config/ligas_football_data.txt."
        )
    return jogos, resultados, marcados, resultados_de_selecoes
