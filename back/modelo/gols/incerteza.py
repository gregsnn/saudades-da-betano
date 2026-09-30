"""
Incerteza: a faixa de cada chance, da duvida sobre os gols esperados.

Parte de modelo/modelo_de_gols.py (ver modelo/gols/__init__.py).
"""

import math
import random

import numpy as np

from modelo.gols.probabilidades import MAX_GOALS, _num, probabilities, sample_size

# --------------------------------------------------------------------------
# Incerteza: 58% com 4 jogos e 58% com 40 nao sao a mesma frase
# --------------------------------------------------------------------------

# Sorteios usados para propagar a incerteza dos lambdas ate a probabilidade.
# 400 ja da estabilidade suficiente nas pontas de 10% e 90%.
SORTEIOS = 400

# Semente fixa: rodar duas vezes seguidas tem que dar o mesmo intervalo,
# senao o numero parece se mexer sozinho entre execucoes.
SEMENTE = 20260920

# Mercados que ganham faixa. Nao vale gastar sorteio no que ninguem le.
COM_INTERVALO = [
    "over_1_5", "over_2_5", "over_3_5", "under_2_5", "under_3_5",
    "btts", "home_scores", "away_scores", "home_win", "draw", "away_win",
    "home_or_draw", "draw_or_away",
]


def relative_error(home, away):
    """
    Quanto os lambdas podem estar errados, em termos relativos.

    Gol e contagem: estimar uma media de gols a partir de N gols observados
    tem erro relativo da ordem de 1/raiz(N). Vinte gols de amostra ja e uma
    estimativa razoavel; tres gols nao e estimativa nenhuma.
    """
    def gols(time, prefixo, coluna):
        media = _num(time.get(f"{prefixo}_{coluna}"), 0) or 0
        return max(media * sample_size(time, prefixo), 1.0)

    ataque_casa = gols(home, "home", "gf_per_game")
    defesa_fora = gols(away, "away", "ga_per_game")
    ataque_fora = gols(away, "away", "gf_per_game")
    defesa_casa = gols(home, "home", "ga_per_game")

    # Dois parametros estimados entram em cada lambda, e os erros se somam
    # em quadratura.
    erro_casa = math.sqrt(1 / ataque_casa + 1 / defesa_fora)
    erro_fora = math.sqrt(1 / ataque_fora + 1 / defesa_casa)
    return erro_casa, erro_fora


def _mercados_em_lote(lh, la, teto=MAX_GOALS):
    """
    Os mercados de COM_INTERVALO para muitos pares de lambdas de uma vez -
    a mesma conta de `probabilities`, em numpy. Com 400 sorteios por jogo e
    quinhentos jogos, o laco em Python puro levava 38 dos 434 segundos do
    pipeline.
    """
    gols = np.arange(teto + 1)
    fatorial = np.array([math.factorial(k) for k in gols], dtype=float)
    pc = np.exp(-lh[:, None]) * lh[:, None] ** gols / fatorial
    pf = np.exp(-la[:, None]) * la[:, None] ** gols / fatorial
    grade = pc[:, :, None] * pf[:, None, :]
    grade /= grade.sum(axis=(1, 2), keepdims=True)
    i, j = np.meshgrid(gols, gols, indexing="ij")

    def soma(mascara):
        return (grade * mascara).sum(axis=(1, 2))

    home_win, draw, away_win = soma(i > j), soma(i == j), soma(i < j)
    home_scores, away_scores = 1 - np.exp(-lh), 1 - np.exp(-la)
    saida = {
        "home_win": home_win, "draw": draw, "away_win": away_win,
        "home_or_draw": home_win + draw, "draw_or_away": draw + away_win,
        "btts": home_scores * away_scores,
        "home_scores": home_scores, "away_scores": away_scores,
    }
    for linha in (1, 2, 3):
        abaixo = soma(i + j <= linha)
        saida[f"over_{linha}_5"] = 1 - abaixo
        saida[f"under_{linha}_5"] = abaixo
    return saida


def intervals(lambda_home, lambda_away, erro_casa, erro_fora,
              chaves=None, sorteios=SORTEIOS):
    """
    Faixa de 10% a 90% de cada probabilidade.

    Sorteia lambdas plausiveis em torno dos estimados (lognormal, que nunca
    devolve gol esperado negativo), recalcula tudo em cada sorteio e olha
    onde as pontas caem. Os sorteios sao os mesmos de sempre (random, com a
    semente fixa); so a conta de cada um e feita em lote.
    """
    chaves = chaves or COM_INTERVALO
    sorteio = random.Random(SEMENTE)
    lh, la = np.empty(sorteios), np.empty(sorteios)
    for k in range(sorteios):
        lh[k] = lambda_home * math.exp(sorteio.gauss(0, erro_casa) - erro_casa**2 / 2)
        la[k] = lambda_away * math.exp(sorteio.gauss(0, erro_fora) - erro_fora**2 / 2)
    lote = _mercados_em_lote(lh, la)

    saida = {}
    for chave in chaves:
        valores = np.sort(lote[chave])
        baixo = float(valores[int(0.10 * len(valores))])
        alto = float(valores[int(0.90 * len(valores)) - 1])
        saida[chave] = {"lo": baixo, "hi": alto, "largura": alto - baixo}
    return saida


def _intervals_em_python_puro(lambda_home, lambda_away, erro_casa, erro_fora,
                              chaves=None, sorteios=SORTEIOS):
    """
    A versao anterior, laco por laco. Fica para o teste provar que a em
    lote da exatamente o mesmo resultado.
    """
    chaves = chaves or COM_INTERVALO
    sorteio = random.Random(SEMENTE)
    coletado: dict = {chave: [] for chave in chaves}
    for _ in range(sorteios):
        lh = lambda_home * math.exp(sorteio.gauss(0, erro_casa) - erro_casa**2 / 2)
        la = lambda_away * math.exp(sorteio.gauss(0, erro_fora) - erro_fora**2 / 2)
        amostra = probabilities(lh, la)
        for chave in chaves:
            coletado[chave].append(amostra[chave])
    saida = {}
    for chave, valores in coletado.items():
        valores.sort()
        baixo = valores[int(0.10 * len(valores))]
        alto = valores[int(0.90 * len(valores)) - 1]
        saida[chave] = {"lo": baixo, "hi": alto, "largura": alto - baixo}
    return saida
