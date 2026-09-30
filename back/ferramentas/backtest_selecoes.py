r"""
O modelo de seleções pelo Elo ajuda de verdade? Mede ano a ano.

Cada ano é previsto com os parâmetros ajustados só nos anos anteriores, e
cada jogo com o Elo de ANTES dele - nada do futuro entra. A comparação é
com o mesmo modelo sem o Elo (só mando de campo e amistoso): é o quanto a
diferença de Elo, sozinha, acrescenta.

Rodar:
    .venv\Scripts\python.exe ferramentas\backtest_selecoes.py
"""

import math
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fontes import fonte_eloratings as eloratings
from modelo import modelo_de_gols as previsao
from modelo.selecoes import AMISTOSO, ModeloDeSelecoes

EPS = 1e-9


def _perdas(lambda_casa, lambda_fora, gols_casa, gols_fora):
    p = previsao.probabilities(lambda_casa, lambda_fora)
    saiu = ("home_win" if gols_casa > gols_fora
            else "draw" if gols_casa == gols_fora else "away_win")
    over = gols_casa + gols_fora >= 3
    ambas = gols_casa > 0 and gols_fora > 0
    return {
        "1x2": -math.log(max(p[saiu], EPS)),
        "over_2_5": -math.log(max(p["over_2_5"] if over else 1 - p["over_2_5"], EPS)),
        "btts": -math.log(max(p["btts"] if ambas else 1 - p["btts"], EPS)),
    }


def _sem_elo(jogos):
    return [{**j, "elo_casa": 1500, "elo_fora": 1500} for j in jogos]


def rodar(jogos, anos):
    """Por ano: jogos, perdas médias com e sem Elo, e os parâmetros."""
    saida = []
    for ano in anos:
        treino = [j for j in jogos if j["data"] < date(ano, 1, 1)]
        teste = [j for j in jogos if j["data"].year == ano]
        if not teste:
            continue
        com, sem = ModeloDeSelecoes(), ModeloDeSelecoes()
        if not (com.ajustar(treino) and sem.ajustar(_sem_elo(treino))):
            continue
        soma_com = {"1x2": 0.0, "over_2_5": 0.0, "btts": 0.0}
        soma_sem = dict(soma_com)
        for j in teste:
            amistoso = j["torneio"] == AMISTOSO
            for modelo, soma, casa, fora in (
                (com, soma_com, j["elo_casa"], j["elo_fora"]),
                (sem, soma_sem, 1500, 1500),
            ):
                perdas = _perdas(
                    *modelo.lambdas(casa, fora, j["local"], amistoso),
                    j["gols_casa"], j["gols_fora"],
                )
                for chave, valor in perdas.items():
                    soma[chave] += valor
        n = len(teste)
        saida.append({
            "ano": ano, "jogos": n,
            "com": {k: v / n for k, v in soma_com.items()},
            "sem": {k: v / n for k, v in soma_sem.items()},
            "modelo": com,
        })
    return saida


def erro_dos_gols_esperados(jogos, anos):
    """
    O desvio relativo s dos gols esperados, pela variacao alem do Poisson:
    soma de (gols - lambda)^2 - lambda, sobre a soma de lambda^2, e
    e^(s^2) - 1. Cada ano com os parametros ajustados so nos anteriores.
    """
    numerador = denominador = 0.0
    por_ano = {}
    for ano in anos:
        modelo = ModeloDeSelecoes()
        if not modelo.ajustar([j for j in jogos if j["data"] < date(ano, 1, 1)]):
            continue
        num_ano = den_ano = 0.0
        for j in (x for x in jogos if x["data"].year == ano):
            lambdas = modelo.lambdas(
                j["elo_casa"], j["elo_fora"], j["local"], j["torneio"] == AMISTOSO
            )
            placar = (j["gols_casa"], j["gols_fora"])
            for lam, gols in zip(lambdas, placar, strict=True):
                num_ano += (gols - lam) ** 2 - lam
                den_ano += lam ** 2
        numerador += num_ano
        denominador += den_ano
        k = num_ano / den_ano if den_ano else 0.0
        por_ano[ano] = math.sqrt(math.log(1 + k)) if k > 0 else 0.0
    k = numerador / denominador if denominador else 0.0
    return (math.sqrt(math.log(1 + k)) if k > 0 else 0.0), por_ano


def main():
    jogos = eloratings.resultados(desde=2010)
    print(f"{len(jogos)} jogos de seleção desde 2010")
    linhas = rodar(jogos, range(2021, date.today().year + 1))
    print()
    print(f"{'ano':<6}{'jogos':>7}{'1X2 com':>10}{'sem':>8}{'ganho':>8}"
          f"{'+2.5 com':>10}{'sem':>8}{'ambas com':>11}{'sem':>8}")
    for linha in linhas:
        c, s = linha["com"], linha["sem"]
        print(f"{linha['ano']:<6}{linha['jogos']:>7}{c['1x2']:>10.4f}{s['1x2']:>8.4f}"
              f"{1 - c['1x2'] / s['1x2']:>+8.1%}{c['over_2_5']:>10.4f}"
              f"{s['over_2_5']:>8.4f}{c['btts']:>11.4f}{s['btts']:>8.4f}")
    if linhas:
        print()
        print("Parâmetros do último ajuste:", linhas[-1]["modelo"].descrever())
    geral, por_ano = erro_dos_gols_esperados(jogos, range(2021, date.today().year + 1))
    print(
        f"Erro relativo dos gols esperados: {geral:.3f} "
        f"(por ano: {', '.join(f'{a} {s:.2f}' for a, s in por_ano.items())})"
    )


if __name__ == "__main__":
    from nucleo import registro

    registro.configurar()
    main()
