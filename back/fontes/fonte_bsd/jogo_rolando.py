"""
O jogo rolando: os lances (gols e cartoes, com minuto e jogador) e os
numeros do momento (escanteios, cartoes, chutes, posse). Sao dois pedidos, um
de cada - o que deixa a aba Ao vivo mostrar a linha do tempo inteira, mesmo a
parte em que ninguem estava olhando.
"""

import re

from fontes.fonte_bsd import rede

_CARTOES = {"yellow": "amarelo", "red": "vermelho", "yellowred": "vermelho"}

# (as chaves na BSD, a primeira que tiver numero; o nome aqui)
_ESTATISTICAS = (
    (("corner_kicks",), "escanteios"),
    (("yellow_cards",), "amarelos"),
    (("red_cards",), "vermelhos"),
    (("total_shots",), "chutes"),
    (("shots_on_target",), "chutes_no_gol"),
    (("big_chances",), "grandes_chances"),
    (("ball_possession",), "posse"),
    (("fouls",), "faltas"),
    (("offsides",), "impedimentos"),
    (("goalkeeper_saves", "total_saves"), "defesas"),
)

# O que as fontes poem no lugar do nome quando nao sabem quem fez.
_SEM_NOME = re.compile(r"^\W*(tbd|unknown|n/?a)?\W*$", re.IGNORECASE)


def _momento(evento):
    return (evento.get("minute") or 0, evento.get("added_time") or 0)


def _minuto(evento):
    minuto, extra = evento.get("minute"), evento.get("added_time")
    if minuto is None:
        return ""
    return f"{minuto}+{extra}'" if extra else f"{minuto}'"


def _nome_do_jogador(evento):
    nome = (evento.get("player") or "").strip()
    return "" if _SEM_NOME.match(nome) else nome


def gols_e_cartoes(incidentes):
    """
    Os gols e cartoes na ordem em que aconteceram (a BSD manda do ultimo para
    o primeiro), sem os cartoes anulados pelo VAR nem os do banco sem lado.
    """
    return sorted(
        (e for e in reversed(incidentes)
         if e.get("type") in ("goal", "card") and e.get("is_home") is not None
         and not e.get("rescinded")),
        key=_momento)


def cor_do_cartao(evento):
    """O segundo amarelo conta como vermelho, como nas casas e nas planilhas."""
    return _CARTOES.get((evento.get("card_type") or "").lower(), "amarelo")


def montar_lances(incidentes):
    """
    Os lances em ordem, com o placar depois de cada um. `lado` e sempre o
    lado que ganhou o gol (na BSD tambem no gol contra) ou levou o cartao.
    """
    placar = [0, 0]
    lances = []
    for e in gols_e_cartoes(incidentes):
        lado = 0 if e["is_home"] else 1
        if e["type"] == "goal":
            placar[lado] += 1
            tipo = "gol_contra" if e.get("goal_type") == "ownGoal" else "gol"
        else:
            tipo = cor_do_cartao(e)
        lances.append({
            "tipo": tipo, "lado": ("casa", "fora")[lado], "minuto": _minuto(e),
            "jogador": _nome_do_jogador(e), "placar": list(placar),
        })
    return lances


def _par(casa, fora, chaves):
    """[casa, fora] da primeira das `chaves` que os dois lados tem, ou None."""
    for chave in chaves:
        par = [casa.get(chave), fora.get(chave)]
        if all(isinstance(n, int | float) for n in par):
            return [int(n) for n in par]
    return None


def _xg(casa, fora):
    """
    [casa, fora] do xG medido chute a chute, ou None. O `estimated` da BSD e
    chute dela pelos numeros do jogo, e nao entra.
    """
    par = [(lado.get("xg") or {}).get("actual") for lado in (casa, fora)]
    numeros = [round(n, 2) for n in par if isinstance(n, int | float)]
    return numeros if len(numeros) == 2 else None


def _do_periodo(periodo):
    casa, fora = periodo.get("home") or {}, periodo.get("away") or {}
    numeros = {nome: par for chaves, nome in _ESTATISTICAS
               if (par := _par(casa, fora, chaves))}
    if xg := _xg(casa, fora):
        numeros["xg"] = xg
    return numeros


def resumir_estatisticas(stats):
    """Os numeros do jogo, e os de cada tempo em `por_tempo` quando ha."""
    stats = stats or {}
    estatisticas = _do_periodo(stats)
    por_tempo = {
        nome: numeros
        for nome, chave in (("1t", "first_half"), ("2t", "second_half"))
        if (numeros := _do_periodo(stats.get(chave) or {}))
    }
    if por_tempo:
        estatisticas["por_tempo"] = por_tempo
    return estatisticas


def buscar_estatisticas(id_bsd):
    return resumir_estatisticas(
        rede.buscar_se_houver(f"/events/{int(id_bsd)}/stats/").get("stats"))


def buscar_incidentes(id_bsd):
    return rede.buscar_se_houver(
        f"/events/{int(id_bsd)}/incidents/").get("incidents") or []


def ao_vivo(id_bsd):
    """Lances e estatisticas de um jogo agora (sem cache: muda a cada minuto)."""
    return {"lances": montar_lances(buscar_incidentes(id_bsd)),
            "estatisticas": buscar_estatisticas(id_bsd)}
