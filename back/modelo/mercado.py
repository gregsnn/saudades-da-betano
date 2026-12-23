"""
Da media das odds das casas para a chance de cada placar.

Uma odd e uma chance com a margem da casa por cima: 1/odd de cada resultado
soma mais que 1. Dividindo pela soma sobra a chance que o mercado da ao jogo.
Dela saem os gols esperados de cada time - os dois numeros que, na tabela de
placares do projeto (nucleo/poisson.py), mais se aproximam do 1X2 e do mais de
2,5 do mercado - e, deles, os placares mais provaveis.

Desde 23/12/2026 e a previsao principal antes do jogo (decisao do dono); o
calculo de gols do app fica para o jogo sem odds. Medido nos mesmos jogos, o
mercado contra o app:

  * 642 jogos de 20/09 a 22/12/2026, com a previsao gravada antes: log loss do
    1X2 0,939 x 0,972, do mais de 2,5 0,657 x 0,677, do placar 3,014 x 3,080;
  * 5.694 jogos de oito ligas, 06/2024 a 12/2026 (ferramentas/backtest_mercado.py
    com a calibracao do app): melhor nos nove mercados de gol e resultado, e
    encolher o mercado para a media da liga piora - por isso sai sem calibracao.

O 1X2 vai direto das odds: a tabela de placares, com os gols de um lado sem
olhar os do outro, da ao empate 1,6 ponto a menos (23,5% contra 25,1% das odds e
25,6% do que saiu, nos 5.694 jogos) e erra mais.
"""

import math

import numpy as np
from scipy.optimize import brentq, least_squares

from nucleo import poisson

# Uma casa ja basta: em 5.242 jogos desde 07/2025 (so a Bet365, a media das casas
# e a v10), log loss do 1X2 0,9838, 0,9836 e 0,9994; do mais de 2,5, 0,6729, 0,6727
# e 0,6794. Ate 23/12/2026 eram tres, e o jogo com uma ou duas ficava com o app.
MINIMO_DE_CASAS = 1
# 1/odd somadas: fora disto o preco esta errado (a planilha ja trouxe odd
# negativa), e o jogo fica com o calculo do app.
MARGEM_POSSIVEL = (0.98, 1.30)
# Quanto os gols esperados ainda andam da abertura ao fechamento (desvio do
# log, nos 5.694 jogos): a duvida da faixa de cada chance.
ERRO_DOS_GOLS = 0.06
# Marca as previsoes que sairam das odds, para nunca se misturarem com as do
# calculo de gols na recalibracao.
VERSAO = "mercado-v1"
# Quantos placares a tela mostra de cada lado.
PLACARES = 5
# Os mercados que a media das odds da direto: neles a chance do bilhete e a do
# mercado, e da para comparar com o preco da casa.
MERCADOS_COM_ODD = frozenset({
    "home_win", "draw", "away_win", "home_or_draw", "no_draw", "draw_or_away",
    "over_2_5", "under_2_5"})
# As outras linhas de gols com odd das casas (23/12/2026), quando a BSD as tem
# (uns 5 em cada 6 jogos): so para comparar com o preco. A chance do jogo segue
# a da tabela de placares, conferida em 12.000 jogos (preve 75,7% e 30,4% de
# mais de 1.5 e 3.5; saiu 77,1% e 30,7%).
LINHAS_DE_FORA = {"1_5": 1.5, "3_5": 3.5}
# Mais longe que isto da tabela, a odd da linha esta errada: a BSD ja deu mais
# e menos de grupos de casas diferentes, com os dois precos sem conversar.
DIFERENCA_DA_LINHA = 0.05


def sem_margem(*odds):
    """As chances de resultados que se excluem, somando 1."""
    inversas = [1 / odd for odd in odds]
    return [i / sum(inversas) for i in inversas]


def _sem_margem_na_ponta(odd, contraria):
    """
    A chance de `odd` numa linha longe do meio: a margem sai por um expoente
    (1/odd elevado a k, somando 1), que tira menos do lado provavel. Dividir
    pela soma daria 36,0% de mais de 3.5 onde a tabela da 33,4% e este jeito,
    33,8%; nas pontas do 2.5 (18.794 jogos) este tambem errou menos.
    """
    k = brentq(lambda k: odd ** -k + contraria ** -k - 1, 0.2, 50)
    return odd ** -k


def _resumo_da_grade(grade):
    """(casa, empate, fora, mais de 2,5) de uma tabela de placares."""
    g = np.array(grade)
    gols = np.add.outer(np.arange(len(g)), np.arange(len(g)))
    return np.array([np.tril(g, -1).sum(), np.trace(g), np.triu(g, 1).sum(),
                     g[gols > 2].sum()])


def chances_da_grade(gols_casa, gols_fora):
    """(casa, empate, fora, mais de 2,5) que saem destes gols esperados."""
    return tuple(float(p) for p in _resumo_da_grade(
        poisson.matriz_de_placares(gols_casa, gols_fora)))


def gols_esperados(casa, empate, fora, mais_de_2_5):
    """Os gols de cada time que mais se aproximam destas quatro chances."""
    alvo = np.array([casa, empate, fora, mais_de_2_5])

    def distancia(logs):
        return _resumo_da_grade(poisson.matriz_de_placares(*np.exp(logs))) - alvo

    achado = least_squares(distancia, [math.log(1.5), math.log(1.2)],
                           bounds=(math.log(0.02), math.log(8)))
    return tuple(float(x) for x in np.exp(achado.x))


def placares_mais_provaveis(gols_casa, gols_fora, quantos=PLACARES):
    """[{casa, fora, p}] do mais para o menos provavel."""
    grade = poisson.matriz_de_placares(gols_casa, gols_fora)
    todos = sorted(((p, i, j) for i, linha in enumerate(grade)
                    for j, p in enumerate(linha)), reverse=True)
    return [{"casa": i, "fora": j, "p": p} for p, i, j in todos[:quantos]]


def resultado_do_jogo(casa, empate, fora):
    """As chances do 1X2 e da dupla chance, direto das odds."""
    return {"home_win": casa, "draw": empate, "away_win": fora,
            "home_or_draw": casa + empate, "no_draw": casa + fora,
            "draw_or_away": empate + fora}


def _linha_de_fora(chave):
    """"over_1_5" e "under_1_5" -> "1_5"; None no que nao e linha de fora."""
    lado, _, linha = chave.partition("_")
    return linha if lado in ("over", "under") and linha in LINHAS_DE_FORA else None


def tem_odd(mercado, chave):
    """Se a media das odds deste jogo (`mercado`) da a chance de `chave`."""
    linha = _linha_de_fora(chave)
    if linha:
        return mercado.get(f"over_{linha}") is not None
    return chave in MERCADOS_COM_ODD


def chance_nas_odds(mercado, chave):
    """
    A chance de `chave` direto das odds (`mercado`: o que `comparar` devolve),
    ou None se elas nao a dao. O 2.5 gols sai do preco dele, nao da tabela de
    placares, que so chega perto (ate 1 ponto de diferenca).
    """
    if not tem_odd(mercado, chave):
        return None
    lado, _, linha = chave.partition("_")
    if lado in ("over", "under"):
        mais = mercado[f"over_{linha}"]
        return mais if lado == "over" else 1 - mais
    return resultado_do_jogo(
        mercado["home_win"], mercado["draw"], mercado["away_win"])[chave]


def _margem_possivel(*odds):
    return MARGEM_POSSIVEL[0] <= sum(1 / odd for odd in odds) <= MARGEM_POSSIVEL[1]


def _linhas_de_fora(odds, gols):
    """{"over_1_5", "over_3_5"}: a chance pelas odds, ou None sem odd que sirva."""
    saida = {}
    for nome, linha in LINHAS_DE_FORA.items():
        precos = [odds.get(f"{lado}_{nome}") for lado in ("mais", "menos")]
        chance = None
        if all(p and p > 1 for p in precos) and _margem_possivel(*precos):
            chance = _sem_margem_na_ponta(*precos)
            da_tabela = poisson.chance_de_passar(sum(gols), linha)
            if abs(chance - da_tabela) > DIFERENCA_DA_LINHA:
                chance = None
        saida[f"over_{nome}"] = chance
    return saida


def comparar(odds, gols_do_modelo):
    """
    O que a tela mostra: as chances, os gols e os placares do mercado, e os
    placares do modelo ao lado. None quando nao ha casas ou odds suficientes.
    `odds`: a linha do banco (banco/odds.py).
    """
    if not odds:
        return None
    precos = [odds.get(c) for c in ("casa", "empate", "fora", "mais_2_5", "menos_2_5")]
    if (odds.get("casas") or 0) < MINIMO_DE_CASAS or any(
            p is None or p <= 1 for p in precos):
        return None
    if not (_margem_possivel(*precos[:3]) and _margem_possivel(*precos[3:])):
        return None
    casa, empate, fora = sem_margem(*precos[:3])
    mais_de_2_5, _ = sem_margem(*precos[3:])
    gols = gols_esperados(casa, empate, fora, mais_de_2_5)
    return {
        "casas": odds["casas"],
        "visto_em": odds["visto_em"],
        "home_win": casa, "draw": empate, "away_win": fora,
        "over_2_5": mais_de_2_5,
        **_linhas_de_fora(odds, gols),
        "gols_casa": gols[0], "gols_fora": gols[1],
        "placares": placares_mais_provaveis(*gols),
        "placares_do_modelo": placares_mais_provaveis(*gols_do_modelo),
    }
