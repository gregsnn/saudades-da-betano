"""
O jogo rolando: os lances (gols e cartoes, com minuto e jogador) e os
numeros do momento (escanteios, cartoes, chutes, posse).
"""

import re

from fontes.fonte_fotmob import rede

# --------------------------------------------------------------------------
# O detalhe de um jogo encerrado: intervalo, cartoes, escanteios, arbitro
# --------------------------------------------------------------------------
#
# A lista da temporada so traz o placar final. A pagina de cada jogo traz o
# resto - e dela sai o placar do intervalo (sem ele, os mercados de 1o e 2o
# tempo nao se conferem) e os cartoes de cada time por tempo. Uma requisicao
# por jogo, entao so e buscada para jogo encerrado, e fica em cache para
# sempre: e so um resumo pequeno, nao a pagina inteira.


def _por_time(pares):
    """[casa, fora] de uma estatistica do FotMob, ou None."""
    if isinstance(pares, list) and len(pares) == 2:
        try:
            return [int(pares[0]), int(pares[1])]
        except (TypeError, ValueError):
            return None
    return None


def _por_time_decimal(pares):
    """[casa, fora] de uma estatistica decimal (xG: "1.34"), ou None."""
    if isinstance(pares, list) and len(pares) == 2:
        try:
            return [round(float(pares[0]), 2), round(float(pares[1]), 2)]
        except (TypeError, ValueError):
            return None
    return None


# --------------------------------------------------------------------------
# O jogo ao vivo: lances e estatisticas, da pagina do jogo
# --------------------------------------------------------------------------
#
# A mesma pagina dos detalhes (/matchDetails), lida com o jogo rolando: traz
# cada gol e cartao com o minuto e o jogador, e as estatisticas do momento -
# escanteios, cartoes, chutes, posse. E o que deixa a aba Ao vivo mostrar a
# linha do tempo inteira, mesmo a parte em que ninguem estava olhando.

_CARTOES = {"yellow": "amarelo", "red": "vermelho", "yellowred": "vermelho"}

# (chave no FotMob, nome aqui, decimal?)
_ESTATISTICAS_AO_VIVO = (
    ("corners", "escanteios", False),
    ("yellow_cards", "amarelos", False),
    ("red_cards", "vermelhos", False),
    ("total_shots", "chutes", False),
    ("ShotsOnTarget", "chutes_no_gol", False),
    ("big_chance", "grandes_chances", False),
    ("BallPossesion", "posse", False),
    ("expected_goals", "xg", True),
    ("fouls", "faltas", False),
    ("Offsides", "impedimentos", False),
    ("keeper_saves", "defesas", False),
)


def _minuto_do_lance(evento):
    base = evento.get("time")
    extra = evento.get("overloadTime")
    if base is None:
        return None, ""
    return base + (extra or 0) / 100, f"{base}+{extra}'" if extra else f"{base}'"


def _placar_oficial(dados):
    texto = (((dados.get("header") or {}).get("status") or {}).get("scoreStr") or "")
    partes = [p.strip() for p in texto.split("-")]
    if len(partes) == 2 and all(p.isdigit() for p in partes):
        return int(partes[0]), int(partes[1])
    return None


# O que o FotMob poe no lugar do nome quando nao sabe quem fez (comum nas
# selecoes pequenas: Ilhas Cook, Vanuatu...). Nao e preenchido depois.
_SEM_NOME = re.compile(r"^\W*(tbd|unknown|n/?a)?\W*$", re.IGNORECASE)


def _nome_do_jogador(evento):
    """O primeiro nome de verdade entre os campos do evento; senao ""."""
    for nome in (evento.get("nameStr"), (evento.get("player") or {}).get("name"),
                 evento.get("fullName")):
        if nome and not _SEM_NOME.match(nome.strip()):
            return nome.strip()
    return ""


def _montar_lances(brutos, inverter_contra):
    """Os lances em ordem, com o placar depois de cada um. `lado` e sempre o
    lado que ganhou o gol (ou que levou o cartao)."""
    placar = [0, 0]
    lances = []
    for e in brutos:
        lado = "casa" if e.get("isHome") else "fora"
        _, minuto = _minuto_do_lance(e)
        if e["type"] == "Goal":
            if e.get("ownGoal") and inverter_contra:
                lado = "fora" if lado == "casa" else "casa"
            placar[0 if lado == "casa" else 1] += 1
            tipo = "gol_contra" if e.get("ownGoal") else "gol"
        else:
            cartao = (e.get("card") or "").lower().replace(" ", "")
            tipo = _CARTOES.get(cartao, "amarelo")
        lances.append({
            "tipo": tipo, "lado": lado, "minuto": minuto,
            "jogador": _nome_do_jogador(e),
            "placar": list(placar),
        })
    return lances


def resumir_ao_vivo(dados):
    """{"lances": [...], "estatisticas": {...}} da pagina de um jogo."""
    fatos = (dados.get("content") or {}).get("matchFacts") or {}
    brutos = [
        e for e in (fatos.get("events") or {}).get("events") or []
        if e.get("type") in ("Goal", "Card") and not e.get("isPenaltyShootoutEvent")
    ]
    brutos.sort(key=lambda e: _minuto_do_lance(e)[0] or 0)
    lances = _montar_lances(brutos, inverter_contra=False)
    # No gol contra, o isHome pode ser o lado de quem chutou ou o de quem
    # ganhou o gol. Em vez de apostar, confere com o placar oficial: se o
    # placar montado nao bate e ha gol contra, e o outro jeito.
    oficial = _placar_oficial(dados)
    gols = [x for x in lances if x["tipo"].startswith("gol")]
    montado = gols[-1]["placar"] if gols else [0, 0]
    if oficial and list(oficial) != montado and any(e.get("ownGoal") for e in brutos):
        lances = _montar_lances(brutos, inverter_contra=True)

    periodos = ((dados.get("content") or {}).get("stats") or {}).get("Periods") or {}
    estatisticas = _estatisticas_do_periodo(periodos.get("All"))
    # Os numeros de cada tempo, quando o FotMob tem (escanteios no 1o tempo,
    # faltas no 2o...): guardados para mercados de tempo no futuro.
    por_tempo = {
        nome: numeros
        for nome, chave in (("1t", "FirstHalf"), ("2t", "SecondHalf"))
        if (numeros := _estatisticas_do_periodo(periodos.get(chave)))
    }
    if por_tempo:
        estatisticas["por_tempo"] = por_tempo
    return {"lances": lances, "estatisticas": estatisticas}


def _estatisticas_do_periodo(periodo):
    brutas: dict = {}
    for grupo in (periodo or {}).get("stats") or []:
        for item in grupo.get("stats") or []:
            brutas.setdefault(item.get("key"), item.get("stats"))
    estatisticas = {}
    for chave, nome, decimal in _ESTATISTICAS_AO_VIVO:
        par = (_por_time_decimal if decimal else _por_time)(brutas.get(chave))
        if par:
            estatisticas[nome] = par
    return estatisticas


def ao_vivo(id_fotmob):
    """Lances e estatisticas de um jogo agora (sem cache: muda a cada minuto)."""
    return resumir_ao_vivo(rede.buscar("/matchDetails", {"matchId": int(id_fotmob)}))
