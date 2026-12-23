"""
A temporada de uma liga: as partidas, do disco quando ainda valem (a
encerrada para sempre; a atual por algumas horas), da rede senao.

O que se guarda e um resumo:

    {"temporada": "2026", "temporadas": ["2026", "2025", ...], "jogos": [...]}

com os jogos como a BSD manda, so com os campos que o projeto usa.
"""

import json
import logging
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fontes.fonte_bsd import rede
from nucleo import opcoes

log = logging.getLogger(__name__)

# O que o projeto usa de cada jogo da lista: o resto (historico do confronto,
# perfil dos tecnicos, clima, videos) e mais de 90% de cada resposta.
CAMPOS_DO_JOGO = (
    "id", "league_id", "home_team_id", "home_team", "away_team_id", "away_team",
    "referee_id", "event_date", "status", "period", "current_minute",
    "round_number", "round_name", "stage", "stage_name",
    "home_score", "away_score", "home_score_ht", "away_score_ht",
)

# A lista de temporadas de uma liga muda uma vez por ano.
VALIDADE_DAS_TEMPORADAS = timedelta(hours=24)

# A temporada atual guardada vale no maximo isto, mesmo sem jogo: pega
# jogo remarcado e fase nova de copa.
REVALIDAR_A_TEMPORADA_ATUAL = timedelta(hours=24)

# Os status de jogo que nao muda mais (jogos._STATUS diz o que cada um e).
JA_ACABOU = frozenset({"finished", "canceled", "cancelled", "postponed"})

# Jogo que devia ter acabado ha este tempo e segue "por jogar" numa copia
# antiga: nao e um proximo jogo, e so falta de noticia.
SEM_NOTICIA = timedelta(hours=3)

# Dentro de uma execucao, a temporada de uma liga e pedida por mais de um
# lugar (coleta, escudos, ligacao de jogos, reserva). Uma vez basta - mas o
# servidor fica dias ligado, e por isso a memoria tambem vence.
VALIDADE_NA_MEMORIA = 3600  # segundos
_na_memoria: dict = {}

# As ligas que esta execucao serviu de uma copia antiga.
copias_antigas: list = []


def enxugar(jogo):
    return {campo: jogo.get(campo) for campo in CAMPOS_DO_JOGO}


def _inicio(jogo):
    return datetime.fromisoformat(str(jogo["event_date"]).replace("Z", "+00:00"))


def temporada_atual_ainda_vale(dados, guardada_em, agora):
    """
    A copia da temporada atual serve, sem pedir de novo? Serve se tem menos
    de 24 horas e nenhum jogo dela comecou (ou deveria ter comecado) desde
    entao. E a mesma regra da football-data.org (fonte_football_data_org):
    poupa a maioria das ligas em cada execucao.
    """
    if agora - guardada_em > REVALIDAR_A_TEMPORADA_ATUAL:
        return False
    return all(
        jogo["status"] in JA_ACABOU or not jogo.get("event_date")
        # O jogo que a BSD deixou sem resultado ha dias nao segura a copia.
        or not guardada_em - SEM_NOTICIA < _inicio(jogo) <= agora
        for jogo in dados["jogos"])


def _pasta():
    return Path(opcoes.CACHE_DA_BSD)


def _ler(arquivo):
    try:
        return json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _gravar(arquivo, dados):
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")


def _guardado_em(arquivo):
    return datetime.fromtimestamp(arquivo.stat().st_mtime, UTC)


def _temporadas_da_liga(liga):
    """
    [[ano, ids]] das temporadas com jogo, da mais nova para a mais velha: a
    Argentina de 2025 sao duas na BSD (Apertura e Clausura), uma so aqui. A
    BSD marca como atual a do ano que vem antes de ela ter tabela (o
    Brasileirao 2027, em 23/12/2026): a atual aqui e a mais nova que tem jogo.
    """
    arquivo = _pasta() / f"temporadas_{int(liga)}.json"
    guardadas = _ler(arquivo)
    if guardadas and datetime.now(UTC) - _guardado_em(arquivo) < (
            VALIDADE_DAS_TEMPORADAS):
        return guardadas
    try:
        brutas = rede.buscar(f"/leagues/{int(liga)}/seasons/").get("seasons") or []
    except rede.ErroDaBsd:
        if guardadas:
            return guardadas
        raise
    com_jogo: dict = {}
    for t in brutas:
        if t.get("year") and any(f.get("matches") for f in t.get("stages") or []):
            com_jogo.setdefault(str(t["year"]), []).append(t["id"])
    temporadas = sorted(([ano, ids] for ano, ids in com_jogo.items()), reverse=True)
    if not temporadas:
        raise rede.ErroDaBsd(f"BSD sem temporada com jogos na liga {liga}")
    _gravar(arquivo, temporadas)
    return temporadas


def _copia_antiga(liga, arquivo):
    """A ultima copia boa da temporada, com qualquer idade, ou None."""
    dados = _ler(arquivo)
    if dados is None:
        return None
    limite = datetime.now(UTC) - SEM_NOTICIA
    copias_antigas.append(liga)
    return {**dados, "jogos": [
        j for j in dados["jogos"]
        if j["status"] in JA_ACABOU or not j.get("event_date") or _inicio(j) > limite]}


def _do_disco(arquivo, encerrada):
    """A temporada guardada, se ainda vale: a encerrada, sempre."""
    dados = _ler(arquivo)
    if dados is not None and (encerrada or temporada_atual_ainda_vale(
            dados, _guardado_em(arquivo), datetime.now(UTC))):
        return dados
    return None


def temporada(liga, qual=None, encerrada=False):
    """
    Uma temporada da liga (a atual, se `qual`, o ano dela, for None). As
    encerradas ficam em cache para sempre; a atual e reaproveitada enquanto
    nenhum jogo dela pode ter mudado (temporada_atual_ainda_vale), e dentro
    de uma execucao e lida uma vez so.
    """
    lida_em, dados = _na_memoria.get((liga, qual), (None, None))
    if lida_em is not None and time.monotonic() - lida_em < VALIDADE_NA_MEMORIA:
        return dados
    arquivo = _pasta() / f"{int(liga)}_{'atual' if qual is None else qual}.json"
    dados = _do_disco(arquivo, encerrada)
    if dados is None:
        try:
            todas = _temporadas_da_liga(liga)
            ano, ids = next(
                (t for t in todas if qual is None or t[0] == str(qual)), (None, []))
            if not ids:
                raise rede.ErroDaBsd(f"BSD sem a temporada {qual} da liga {liga}")
            jogos = [j for id_ in ids for j in rede.buscar_tudo(
                "/events/", {"league_id": int(liga), "season_id": id_})]
        except rede.ErroDaBsd as erro:
            dados = _copia_antiga(liga, arquivo)
            if dados is None:
                raise
            log.warning(f"  [AVISO] BSD, liga {liga}: usando a ultima copia ({erro})")
        else:
            dados = {"temporada": ano, "temporadas": [t[0] for t in todas],
                     "jogos": [enxugar(j) for j in jogos]}
            _gravar(arquivo, dados)
    _na_memoria[(liga, qual)] = (time.monotonic(), dados)
    return dados


def temporadas_disponiveis(dados):
    """Os anos das temporadas da liga, a partir da que esta em `dados`."""
    return dados["temporadas"]
