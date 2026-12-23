"""
A coleta: tres fontes, um formato so (o detalhe de cada uma fica em
coleta/): os jogos encerrados, os marcados e o que vem de fora (BSD,
planilhas, Understat, selecoes).
"""

import logging
from datetime import datetime, timedelta

import banco
from coleta.da_bsd import (
    coletar_calendarios,
    coletar_da_bsd,
    coletar_selecoes_da_bsd,
    escalar_arbitros_da_football_data,
)
from coleta.principais import (
    coletar_da_api,
    coletar_das_planilhas_publicas,
    traduzir_times_da_champions,
)
from fontes import fonte_football_data_org as api
from nucleo import opcoes
from nucleo.foco import em_foco

log = logging.getLogger(__name__)

# Sem isto o console do Windows (cp1252) imprime "S?rie" e pode quebrar.


# --------------------------------------------------------------------------
# Coleta: tres fontes, um formato so (o detalhe de cada uma fica em coleta/)
# --------------------------------------------------------------------------


# Jogo ainda sem placar cuja data mudou ao menos isto: remarcado, que conta
# como adiado. Menos que isso e troca de horario no mesmo dia (TV), e o
# bilhete vale como nas casas.
HORAS_PARA_REMARCADO = 12


def _instante(texto):
    return datetime.fromisoformat(str(texto).replace("Z", "+00:00"))


def _remarcados(marcados):
    """
    Os marcados com a data mudada desde a ultima execucao: [(partida, data
    de antes)]. Desde 02/10/2026: o FotMob nao marcava "adiado", so mudava a
    data (Internacional de Bogota x Once Caldas, de 01 para 04/10), e os
    bilhetes de antes ficavam esperando um placar de outro dia.
    """
    guardadas = banco.datas_marcadas(opcoes.BANCO, [p["id"] for p in marcados])
    limite = timedelta(hours=HORAS_PARA_REMARCADO)
    return [(p, guardadas[p["id"]]) for p in marcados if p["id"] in guardadas
            and abs(_instante(p["utcDate"]) - _instante(guardadas[p["id"]])) >= limite]


def so_do_foco(marcados):
    """
    As ligas de apoio param aqui: ja deram a forca dos times. O adiado ou
    cancelado passa: pode haver bilhete aberto nele.
    """
    return [p for p in marcados if em_foco(p["competition"]["name"])
            or p.get("status") in api.FORA_DE_JOGO]


def separar_fora_de_jogo(marcados):
    """
    Os marcados sem os cancelados, adiados e suspensos, que vao para o banco
    (banco.guardar_fora_de_jogo): la eles anulam as selecoes dos bilhetes
    montados antes, e saem da conta de "jogo sem placar". O remarcado vai
    para o banco como adiado (com a data de antes), e fica nos marcados: ele
    ainda vai ser jogado, e o bilhete montado para a data nova vale.
    """
    remarcados = _remarcados(
        [p for p in marcados if p.get("status") not in api.FORA_DE_JOGO])
    if remarcados and banco.guardar_fora_de_jogo(opcoes.BANCO, [
            (p["id"], "POSTPONED", str(antes)) for p, antes in remarcados],
            remarcados=True):
        log.info("")
        log.info(f"Jogos remarcados: {len(remarcados)}")
        for p, antes in remarcados:
            log.info(f"  {p['homeTeam']['name']} x {p['awayTeam']['name']} "
                     f"({str(antes)[:16]} -> {str(p['utcDate'])[:16]})")
    fora = [p for p in marcados if p.get("status") in api.FORA_DE_JOGO]
    if fora:
        novos = banco.guardar_fora_de_jogo(opcoes.BANCO, [
            (p["id"], p["status"], str(p["utcDate"])) for p in fora])
        if novos:
            log.info("")
            log.info(f"Jogos cancelados, adiados ou suspensos: {novos} novos")
            for p in fora[:novos]:
                log.info(f"  {p['homeTeam']['name']} x {p['awayTeam']['name']} "
                         f"({p['status']}, {str(p['utcDate'])[:16]})")
    return [p for p in marcados if p.get("status") not in api.FORA_DE_JOGO]


def _calendarios_da_bsd(nomes_por_liga, marcados):
    """
    (marcados, encerrados so para conferir), com o calendario da BSD nas ligas
    das planilhas (K em config/ligas_bsd.txt). Liga que a BSD deu nao fica
    tambem com os marcados da planilha: seria o mesmo jogo duas vezes.
    """
    try:
        da_bsd, encerrados, lidas = coletar_calendarios(nomes_por_liga)
    except Exception as erro:
        log.warning(f"  [AVISO] calendário da BSD fora desta execução: {erro}")
        return marcados, []
    return [p for p in marcados if p["competition"]["name"] not in lidas
            ] + da_bsd, encerrados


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
    # BSD sao traduzidos.
    nomes_por_liga: dict = {}
    for linha in jogos:
        nomes_por_liga.setdefault(linha["league"], set()).add(linha["team"])
    try:
        outros_jogos, outros_resultados, outros_marcados = coletar_da_bsd(
            nomes_por_liga
        )
        jogos += outros_jogos
        resultados += outros_resultados
        marcados += outros_marcados
    except Exception as erro:
        log.info("")
        log.warning(f"  [AVISO] ligas da BSD fora desta execução: {erro}")

    marcados, resultados_so_para_conferir = _calendarios_da_bsd(
        nomes_por_liga, marcados)

    # Depois da BSD: quem ja tem liga de la (com o nome continental) fica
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

    marcados = so_do_foco(marcados)

    try:
        escalar_arbitros_da_football_data(marcados)
    except Exception as erro:
        log.warning(f"  [AVISO] escalações da football-data.org fora desta vez: {erro}")

    # Selecoes: marcados entram na previsao; encerrados, so na conferencia -
    # fora das medias de liga, que calibram os clubes.
    try:
        marcados_de_selecoes, resultados_de_selecoes = coletar_selecoes_da_bsd()
        resultados_so_para_conferir += resultados_de_selecoes
        marcados += marcados_de_selecoes
    except Exception as erro:
        log.info("")
        log.warning(f"  [AVISO] jogos de seleção fora desta execução: {erro}")

    marcados = separar_fora_de_jogo(marcados)

    if not jogos:
        raise SystemExit(
            "Nenhum dado coletado. Verifique os códigos das competições e a "
            "temporada em config/ligas_football_data.txt."
        )
    return jogos, resultados, marcados, resultados_so_para_conferir
