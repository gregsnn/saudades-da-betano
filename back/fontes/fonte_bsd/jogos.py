"""
Cada partida no formato da football-data.org (o que o resto do projeto
le), os jogos de um dia e os que estao rolando agora.
"""

import logging
import re
from datetime import UTC, datetime, timedelta

from fontes.contratos import Partida, validos
from fontes.fonte_bsd import nomes, rede
from fontes.fonte_bsd.ids import codigo, escudo, id_do_projeto

log = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Traducao para o formato da football-data.org
# --------------------------------------------------------------------------

# Os status da football-data.org. "unresolved" e o jogo que a BSD deixou sem
# resultado: nao e proximo nem encerrado, e fica de fora. Status que nao esta
# aqui e jogo rolando se o nome diz isso (_ROLANDO); senao, fica de fora com
# aviso, para nao ficar "ao vivo" para sempre.
_STATUS = {
    "notstarted": "TIMED",
    "finished": "FINISHED",
    "awarded": "FINISHED",
    "postponed": "POSTPONED",
    "canceled": "CANCELLED",
    "cancelled": "CANCELLED",
    "suspended": "SUSPENDED",
    "abandoned": "SUSPENDED",
    "interrupted": "SUSPENDED",
    "unresolved": None,
}
_ROLANDO = re.compile(r"progress|live|half|extra|overtime|penalt|^(et|\dt)",
                      re.IGNORECASE)
_INTERVALO = re.compile(r"half_?time|\bht\b", re.IGNORECASE)

# O fim do tempo normal de cada periodo: a BSD conta os acrescimos corridos
# (48 no primeiro tempo e 45+3).
_FIM_DO_PERIODO = {"1T": 45, "1st_half": 45, "2T": 90, "2nd_half": 90}

# A fase que so diz "temporada regular" nao e fase: a rodada ja diz tudo.
_SEM_FASE = frozenset({"", "regular-season"})


def _instante(texto):
    """'2026-12-20T20:30:00+00:00' -> o formato das outras fontes."""
    quando = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    return quando.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _status(bruta):
    status = bruta.get("status") or ""
    if status in _STATUS:
        return _STATUS[status]
    if _INTERVALO.search(status) or _INTERVALO.search(bruta.get("period") or ""):
        return "PAUSED"
    if _ROLANDO.search(status):
        return "IN_PLAY"
    log.warning(f"  [AVISO] status que a BSD nao usava: {status!r}, jogo "
                f"{bruta.get('id')} fora desta vez")
    return None


def _minuto(bruta):
    """(minuto, acrescimo) do relogio ao vivo, ou (None, None)."""
    minuto = bruta.get("current_minute")
    if minuto is None:
        return None, None
    fim = _FIM_DO_PERIODO.get(bruta.get("period") or "")
    if fim and minuto > fim:
        return fim, minuto - fim
    return minuto, None


def fase_e_rodada(bruta):
    """
    (fase, numero da rodada) de um jogo. No mata-mata o numero da BSD e um
    codigo dela (27 nas quartas, 636 no playoff), e quem diz a fase e o nome.
    """
    if bruta.get("round_name"):
        return bruta["round_name"], None
    fase = bruta.get("stage") or ""
    return (None if fase in _SEM_FASE else bruta.get("stage_name") or fase,
            bruta.get("round_number"))


def _time(bruta, lado):
    id_, nome = bruta.get(f"{lado}_team_id"), bruta[f"{lado}_team"]
    return {"id": id_do_projeto(id_ or 0), "name": nome, "shortName": nome,
            "crest": escudo(id_) if id_ else ""}


def como_partida(bruta, codigo, nome):
    """Uma partida da BSD no formato da football-data.org, ou None."""
    status = _status(bruta)
    if not status or not bruta.get("event_date") or not (
            bruta.get("home_team") and bruta.get("away_team")):
        return None
    if status == "FINISHED" and None in (
            bruta.get("home_score"), bruta.get("away_score")):
        return None
    fase, rodada = fase_e_rodada(bruta)
    acabou = status == "FINISHED"
    arbitro = nomes.arbitro_conhecido(bruta.get("referee_id"))
    partida = {
        "id": id_do_projeto(bruta["id"]),
        "utcDate": _instante(bruta["event_date"]),
        "status": status,
        "matchday": rodada,
        "stage": fase,
        "competition": {"name": nome, "code": codigo},
        "homeTeam": _time(bruta, "home"),
        "awayTeam": _time(bruta, "away"),
        "score": {
            # O placar dos 90 minutos: a prorrogacao e os penaltis vem a parte
            # na BSD, e os mercados das casas valem no tempo normal.
            "fullTime": {"home": bruta.get("home_score"),
                         "away": bruta.get("away_score")},
            "halfTime": {"home": bruta.get("home_score_ht") if acabou else None,
                         "away": bruta.get("away_score_ht") if acabou else None},
        },
        "referees": [{"type": "REFEREE", "name": arbitro}] if arbitro else [],
    }
    if status in ("IN_PLAY", "PAUSED"):
        minuto, acrescimo = _minuto(bruta)
        if minuto is not None:
            partida["minute"] = minuto
            partida["injuryTime"] = acrescimo
            # O minuto da BSD vem 1 a 2 atras do relogio (23/12/2026): a hora em
            # que o tempo comecou da o certo (modelo/acompanhamento/relogio.py).
            partida["inicioDoTempo"] = bruta.get("period_started_at")
    return partida


def partidas(dados, codigo, nome):
    """Todas as partidas de uma temporada, ja traduzidas."""
    traduzidas = [p for p in (como_partida(b, codigo, nome) for b in dados["jogos"])
                  if p]
    return validos(traduzidas, Partida, f"BSD {nome}")


# O amistoso de selecoes na BSD: tem termo proprio no modelo de Elo.
AMISTOSOS_DE_SELECOES = 31


# --------------------------------------------------------------------------
# Ao vivo
# --------------------------------------------------------------------------


def jogos_do_dia(dia, ligas, selecoes=()):
    """
    As partidas de um dia (data UTC) das ligas escolhidas, traduzidas - com
    minuto e status ao vivo. E o que o ao vivo do servidor le para as ligas
    desta fonte, que a football-data.org nao conhece. Um pedido por dia (dois
    nos dias de mais de 200 jogos no mundo).
    """
    brutas = rede.buscar_tudo(
        "/events/", {"date_from": dia.isoformat(), "date_to": dia.isoformat()})
    competicoes = {
        **{liga: (codigo(liga, de_selecoes=True), nome) for liga, nome in selecoes},
        **{liga: (codigo(liga), nome) for liga, nome in ligas}}
    traduzidas = [como_partida(b, *competicoes[b["league_id"]])
                  for b in brutas if b.get("league_id") in competicoes]
    return validos([p for p in traduzidas if p], Partida, "BSD (jogos do dia)")


def rolando_agora():
    """
    {id na BSD: partida} de todos os jogos rolando no mundo, num pedido so. A BSD
    refaz esta lista de minuto em minuto.
    """
    brutas = rede.buscar("/events/live/").get("events") or []
    return {b["id"]: p for b in brutas if (p := como_partida(b, "", ""))}


def jogos_de_agora(agora, ligas, selecoes=()):
    """
    As partidas do dia de `agora` - e, de madrugada em UTC (antes das 6h), as
    do dia anterior tambem: jogo da noite no Brasil ja e o dia seguinte em
    UTC, e continua rolando depois da virada.
    """
    dias = {agora.date()}
    if agora.hour < 6:
        dias.add(agora.date() - timedelta(days=1))
    partidas = []
    for dia in sorted(dias):
        partidas += jogos_do_dia(dia, ligas, selecoes)
    return partidas
