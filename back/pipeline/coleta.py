"""
A coleta: tres fontes, um formato so (o detalhe de cada uma fica em
coleta/): os jogos encerrados, os marcados e o que vem de fora (FotMob,
planilhas, Understat, selecoes).
"""

import logging
from datetime import datetime, timedelta

import banco
from coleta.do_fotmob import (
    coletar_calendarios,
    coletar_do_fotmob,
    coletar_selecoes_do_fotmob,
    escalar_arbitros_da_football_data,
    resumir_calendarios,
)
from coleta.principais import (
    coletar_da_api,
    coletar_das_planilhas_publicas,
    traduzir_times_da_champions,
)
from fontes import fonte_football_data_org as api
from nucleo import opcoes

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
    de antes)]. Desde 02/10/2026: o FotMob nao marca "adiado", so muda a
    data (Internacional de Bogota x Once Caldas, de 01 para 04/10), e os
    bilhetes de antes ficavam esperando um placar de outro dia.
    """
    guardadas = banco.datas_marcadas(opcoes.BANCO, [p["id"] for p in marcados])
    limite = timedelta(hours=HORAS_PARA_REMARCADO)
    return [(p, guardadas[p["id"]]) for p in marcados if p["id"] in guardadas
            and abs(_instante(p["utcDate"]) - _instante(guardadas[p["id"]])) >= limite]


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


def _calendarios_das_ligas_k(nomes_por_liga, marcados, resultados):
    """
    Ligas das planilhas cujo calendario vem do FotMob (K no arquivo): os
    marcados novos e o placar dos encerrados, enquanto a planilha nao o
    publica (os que `resultados` ja tem, da planilha, ficam de fora). Fora do
    ar, devolve vazio e o log diz.
    """
    try:
        novos, encerrados = coletar_calendarios(nomes_por_liga, marcados)
        resumir_calendarios(marcados + novos)
    except Exception as erro:
        log.info("")
        log.warning(f"  [AVISO] calendário pelo FotMob fora desta execução: {erro}")
        return [], []
    ja = {r["fixture_id"] for r in resultados}
    return novos, [e for e in encerrados if e["fixture_id"] not in ja]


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

    novos, resultados_so_para_conferir = _calendarios_das_ligas_k(
        nomes_por_liga, marcados, resultados)
    marcados += novos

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
    try:
        marcados_de_selecoes, resultados_de_selecoes = coletar_selecoes_do_fotmob()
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
