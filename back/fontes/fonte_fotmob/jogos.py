"""
Cada partida no formato da football-data.org (o que o resto do projeto
le), os jogos de um dia e os que estao rolando agora.
"""

import re
from datetime import UTC, datetime, timedelta

from fontes.contratos import Partida, validos
from fontes.fonte_fotmob import rede
from fontes.fonte_fotmob.ids import codigo, escudo, id_do_projeto

# --------------------------------------------------------------------------
# Traducao para o formato da football-data.org
# --------------------------------------------------------------------------


def _instante(texto):
    """'2026-09-26T19:30:00.000Z' ou '...Z' -> o formato das outras fontes."""
    quando = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    return quando.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _placar(bruta):
    """Os gols, do scoreStr ('2 - 1') ou dos campos de cada time."""
    casa = (bruta.get("home") or {}).get("score")
    fora = (bruta.get("away") or {}).get("score")
    if casa is not None and fora is not None:
        return int(casa), int(fora)
    texto = (bruta.get("status") or {}).get("scoreStr") or ""
    partes = [p.strip() for p in texto.split("-")]
    if len(partes) == 2 and all(p.isdigit() for p in partes):
        return int(partes[0]), int(partes[1])
    return None, None


def _status(bruta):
    """Os status da football-data.org, a partir dos booleanos do FotMob."""
    status = bruta.get("status") or {}
    motivo = ((status.get("reason") or {}).get("short") or "").upper()
    if status.get("cancelled"):
        return "POSTPONED" if "PP" in motivo or "POST" in motivo else "CANCELLED"
    if status.get("finished") or status.get("awarded"):
        return "FINISHED"
    if status.get("started"):
        # O intervalo vem no relogio ao vivo (liveTime.short = "HT",
        # "Half-Time"); o `reason` fica como segunda via. Sem ler o liveTime,
        # o intervalo passava por primeiro tempo e o relogio seguia ate 45+15.
        relogio = ((status.get("liveTime") or {}).get("short") or "").upper()
        return "PAUSED" if "HT" in (relogio, motivo) else "IN_PLAY"
    return "TIMED"


def _minuto(bruta):
    """
    (minuto, acrescimo) do relogio ao vivo do FotMob ('34'', '45+2''), ou
    (None, None). E o que o acompanhamento ao vivo prefere ao proprio relogio.
    """
    relogio = (bruta.get("status") or {}).get("liveTime") or {}
    # O texto vem com marcas invisiveis de direcao (U+200E) em volta do "96’":
    # so os numeros interessam. Sem isto o minuto nao era lido, o relogio
    # proprio assumia e parava em 90+10.
    achado = re.search(r"(\d+)\s*(?:\+\s*(\d+))?", relogio.get("short") or "")
    if not achado:
        return None, None
    base = int(achado.group(1))
    extra = int(achado.group(2)) if achado.group(2) else None
    # Nos acrescimos o FotMob as vezes escreve 96 em vez de 90+6: com o fim
    # do tempo em maxTime (45 ou 90), vira 90 mais 6.
    limite = relogio.get("maxTime")
    if extra is None and isinstance(limite, int) and base > limite:
        base, extra = limite, base - limite
    return base, extra


def fase_e_rodada(rodada):
    """
    O "round" do FotMob em (fase, numero). Ele mistura as duas coisas: "7",
    "Clausura - Round 7", "Round of 16", "Final". Ate 29/09/2026 so o numero
    puro era lido - o Clausura colombiano inteiro ficava sem rodada e virava
    uma "rodada" de quatro meses na aba Ja aconteceram.
    """
    texto = str(rodada or "").strip()
    if not texto:
        return None, None
    if texto.isdigit():
        return None, int(texto)
    com_numero = re.fullmatch(r"(?:(.+?)\s*-\s*)?Round\s+(\d+)", texto)
    if com_numero:
        return (com_numero.group(1) or None), int(com_numero.group(2))
    return texto, None


def como_partida(bruta, codigo, nome, pais):
    """Uma partida do FotMob no formato da football-data.org."""
    casa, fora = bruta.get("home") or {}, bruta.get("away") or {}
    quando = (bruta.get("status") or {}).get("utcTime")
    if not quando or not casa.get("name") or not fora.get("name"):
        return None
    gols_casa, gols_fora = _placar(bruta)
    status = _status(bruta)
    if status == "FINISHED" and gols_casa is None:
        return None
    fase, rodada = fase_e_rodada(bruta.get("round"))
    partida = {
        "id": id_do_projeto(bruta["id"]),
        "utcDate": _instante(quando),
        "status": status,
        "matchday": rodada,
        "stage": fase,
        "competition": {"name": nome, "code": codigo},
        "area": {"name": pais},
        "homeTeam": {"id": id_do_projeto(casa.get("id") or 0), "name": casa["name"],
                     "shortName": casa.get("shortName") or casa["name"],
                     "crest": escudo(casa["id"]) if casa.get("id") else ""},
        "awayTeam": {"id": id_do_projeto(fora.get("id") or 0), "name": fora["name"],
                     "shortName": fora.get("shortName") or fora["name"],
                     "crest": escudo(fora["id"]) if fora.get("id") else ""},
        "score": {
            "fullTime": {"home": gols_casa, "away": gols_fora},
            # A lista da temporada nao traz o placar do intervalo; as
            # metricas de tempo simplesmente ignoram estes jogos.
            "halfTime": {"home": None, "away": None},
        },
        "referees": [],
    }
    minuto, acrescimo = _minuto(bruta)
    if minuto is not None:
        partida["minute"] = minuto
        partida["injuryTime"] = acrescimo
    return partida


def partidas(dados, codigo, nome):
    """Todas as partidas de uma temporada, ja traduzidas."""
    pais = (dados.get("details") or {}).get("country") or ""
    brutas = ((dados.get("fixtures") or {}).get("allMatches")) or []
    traduzidas = [p for p in (como_partida(b, codigo, nome, pais) for b in brutas) if p]
    return validos(traduzidas, Partida, f"FotMob {nome}")

# O amistoso de selecoes no FotMob: tem termo proprio no modelo de Elo.
AMISTOSOS_DE_SELECOES = 114


# --------------------------------------------------------------------------
# Ao vivo
# --------------------------------------------------------------------------


def jogos_do_dia(dia, ligas, selecoes=()):
    """
    As partidas de um dia (data UTC) das ligas escolhidas, traduzidas - com
    minuto e status ao vivo. E o que o ao vivo do servidor le para as ligas desta
    fonte, que a football-data.org nao conhece.
    """
    dados = rede.buscar("/matches", {"date": dia.strftime("%Y%m%d")})
    nomes = dict(ligas)
    de_selecoes = dict(selecoes)
    saida = []
    for bloco in dados.get("leagues") or []:
        liga = bloco.get("primaryId")
        if liga in nomes:
            nome, cod = nomes[liga], codigo(liga)
        elif liga in de_selecoes:
            nome, cod = de_selecoes[liga], codigo(liga, de_selecoes=True)
        else:
            continue
        for bruta in bloco.get("matches") or []:
            partida = como_partida(bruta, cod, nome, bloco.get("ccode") or "")
            if partida:
                saida.append(partida)
    return validos(saida, Partida, "FotMob (jogos do dia)")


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
