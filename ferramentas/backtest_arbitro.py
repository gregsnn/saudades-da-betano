r"""
O árbitro ajuda a prever os cartões? Refeito com o árbitro sabido antes.

A primeira medição (README, "Enfim testado contra cartões") achou efeito
real do juiz sobre cartões, mas fraco demais para prever: o melhor peso
era zero, e o árbitro só era publicado depois do jogo. Duas coisas mudaram:
o FotMob publica o árbitro antes do jogo, e a Série B trouxe juízes com
mais jogos cada.

Andando no tempo, para cada jogo:

  1. os cartões esperados pelos times (o mesmo modelo do painel:
     escanteios_e_cartoes, encolhimento de 30 jogos, sem separar mando)
  2. a correção do árbitro: o quanto os jogos DELE até a véspera saíram
     acima ou abaixo do que os times previam, encolhido para 1 como se ele
     tivesse mais K jogos exatamente na média: (saiu + K*m) / (previsto +
     K*m), com m os cartões previstos por jogo dele
  3. a perda nas linhas de 3.5 e 4.5 cartões, com e sem a correção

Rodar (depois de ferramentas\baixar_detalhes_fotmob.py):
    .venv\Scripts\python.exe ferramentas\backtest_arbitro.py
"""

import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from coleta import do_fotmob
from fontes import fonte_football_data_uk as planilhas
from fontes import fonte_fotmob as fotmob
from modelo import escanteios_e_cartoes
from nucleo import poisson

KS = (5, 10, 20, 40, 80)
LINHAS = (3.5, 4.5)
EPS = 1e-9


def _perda(media, total):
    """Log loss somada das linhas de cartões, para uma média prevista."""
    soma = 0.0
    for linha in LINHAS:
        p = min(max(poisson.chance_de_passar(media, linha), EPS), 1 - EPS)
        soma -= math.log(p if total > linha else 1 - p)
    return soma


def rodar(linhas):
    """
    Uma linha por jogo com árbitro e cartões: a perda sem correção e com
    cada K, e de que fonte veio.
    """
    historico = escanteios_e_cartoes.construir([], "cartoes")
    por_juiz = defaultdict(lambda: [0.0, 0.0, 0])  # saiu, previsto, jogos
    saida = []
    for linha in sorted(linhas, key=lambda x: x["data"]):
        casa, fora = linha.get("amarelos_casa"), linha.get("amarelos_fora")
        if casa is None or fora is None:
            continue
        historico.avancar_ate(linha["data"])
        previsto = historico.prever(linha["liga"], linha["casa"], linha["fora"])
        juiz = linha.get("arbitro")
        total = casa + fora
        if previsto and juiz:
            media = sum(previsto)
            saiu, esperado, jogos = por_juiz[juiz]
            fonte = "Série B" if "Série B" in linha["liga"] else "planilhas"
            registro = {"fonte": fonte, "sem": _perda(media, total),
                        "jogos_do_juiz": jogos}
            m = esperado / jogos if jogos else 0.0
            for k in KS:
                fator = (saiu + k * m) / (esperado + k * m) if jogos else 1.0
                registro[k] = _perda(media * fator, total)
            saida.append(registro)
            por_juiz[juiz][0] += total
            por_juiz[juiz][1] += media
            por_juiz[juiz][2] += 1
        historico.registrar(linha["liga"], linha["casa"], linha["fora"], casa, fora)
    return saida


def main():
    linhas = planilhas.carregar()
    resultados = [
        {"fixture_id": fotmob.BASE_ID + id_, **dados}
        for id_, dados in _resultados_do_fotmob()
    ]
    linhas += do_fotmob.linhas_de_mercado_do_fotmob(resultados, buscar_ate=0,
                                                   historico_ate=0)
    avaliados = rodar(linhas)
    for fonte in ("planilhas", "Série B"):
        grupo = [a for a in avaliados if a["fonte"] == fonte]
        maduros = [a for a in grupo if a["jogos_do_juiz"] >= 10]
        for titulo, conjunto in ((f"{fonte}, todos", grupo),
                                 (f"{fonte}, juiz com 10+ jogos", maduros)):
            if not conjunto:
                continue
            partes = []
            for k in KS:
                g, baixo, alto = _ganho(conjunto, k)
                partes.append(f"K={k}: {g:+.2%} [{baixo:+.2%},{alto:+.2%}]")
            print(f"{titulo:<34} {len(conjunto):>6} jogos | " + " | ".join(partes))


def _ganho(conjunto, k, reamostras=2000):
    """Ganho da correcao sobre nao corrigir, com intervalo de 90%."""
    sem = np.array([a["sem"] for a in conjunto])
    com = np.array([a[k] for a in conjunto])
    d = (sem - com) / sem.mean()
    sorteio = np.random.default_rng(0)
    medias = [d[sorteio.integers(0, len(d), len(d))].mean() for _ in range(reamostras)]
    return d.mean(), *np.percentile(medias, [5, 95])


def _resultados_do_fotmob():
    """(id, resultado) dos jogos de clube do FotMob em cache."""
    for liga, nome in fotmob.ler_ligas_escolhidas():
        atual = fotmob.temporada(liga)
        todas = [atual] + [
            fotmob.temporada(liga, qual, encerrada=True)
            for qual in fotmob.temporadas_disponiveis(atual)[1:3]
        ]
        for dados in todas:
            for p in fotmob.partidas(dados, fotmob.codigo(liga), nome):
                if p["status"] != "FINISHED":
                    continue
                yield p["id"] - fotmob.BASE_ID, {
                    "league": nome, "date": p["utcDate"],
                    "home": p["homeTeam"]["name"], "away": p["awayTeam"]["name"],
                    "home_goals": p["score"]["fullTime"]["home"],
                    "away_goals": p["score"]["fullTime"]["away"],
                }


if __name__ == "__main__":
    from nucleo import registro

    registro.configurar()
    main()
