"""
A ficha de cada arbitro, contra a media do campeonato dele.

Parte de modelo/modelo_de_gols.py (ver modelo/gols/__init__.py).
"""

import math

# --------------------------------------------------------------------------
# Arbitros
# --------------------------------------------------------------------------

# Abaixo disso a ficha do arbitro nao e mostrada: dez jogos nao dizem nada
# sobre ninguem.
MIN_JOGOS_ARBITRO = 10

# Quantos erros-padrao de distancia da media da liga um arbitro precisa estar
# para a diferenca merecer ser chamada de diferenca. Dois e o corte usual.
SIGMAS = 2.0


def referee_stats(fixture_rows, minimo=MIN_JOGOS_ARBITRO):
    """
    Ficha de cada arbitro, sempre comparada com o campeonato dele.

    Arbitro nao troca de campeonato, entao a media bruta dele e praticamente
    a media da liga onde trabalha: um italiano vai sempre parecer "de poucos
    gols" ao lado de um alemao. O que diz alguma coisa e a distancia entre o
    arbitro e a propria liga dele - e, mesmo assim, so quando essa distancia
    for maior do que o acaso produziria com aquele numero de jogos.
    """
    por_liga: dict = {}
    por_arbitro: dict = {}

    for f in fixture_rows:
        gc, gf = f.get("home_goals"), f.get("away_goals")
        if gc is None or gf is None:
            continue
        total = gc + gf
        por_liga.setdefault(f["league"], []).append(total)

        nome = f.get("referee")
        if nome:
            por_arbitro.setdefault(nome, []).append((f["league"], gc, gf))

    resumo_liga = {}
    for liga, totais in por_liga.items():
        n = len(totais)
        media = sum(totais) / n
        variancia = sum((t - media) ** 2 for t in totais) / n if n > 1 else 0.0
        resumo_liga[liga] = {
            "media": media,
            "desvio": math.sqrt(variancia),
            "over_2_5": sum(1 for t in totais if t >= 3) / n,
        }

    fichas = {}
    for nome, jogos in por_arbitro.items():
        if len(jogos) < minimo:
            continue

        # A liga onde ele mais apita e a referencia dele.
        contagem: dict = {}
        for liga, _, _ in jogos:
            contagem[liga] = contagem.get(liga, 0) + 1
        liga = max(contagem, key=lambda chave: contagem[chave])
        ref = resumo_liga.get(liga, {"media": 0, "desvio": 1, "over_2_5": 0})

        n = len(jogos)
        gols = sum(gc + gf for _, gc, gf in jogos) / n
        diferenca = gols - ref["media"]
        # Com n jogos, a media de qualquer sorteio ja varia isto aqui:
        erro = (ref["desvio"] / math.sqrt(n)) if n else 0.0

        fichas[nome] = {
            "nome": nome,
            "jogos": n,
            "liga": liga,
            "gols_por_jogo": gols,
            "over_2_5": sum(1 for _, gc, gf in jogos if gc + gf >= 3) / n,
            "btts": sum(1 for _, gc, gf in jogos if gc >= 1 and gf >= 1) / n,
            "media_liga": ref["media"],
            "over_2_5_liga": ref["over_2_5"],
            "diferenca": diferenca,
            "erro_padrao": erro,
            # So chamamos de diferenca o que o acaso dificilmente explicaria.
            "fora_do_normal": bool(erro and abs(diferenca) > SIGMAS * erro),
        }

    return fichas
