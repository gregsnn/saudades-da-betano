r"""
O xG do FotMob melhora a previsao? Mede antes de ligar no modelo.

O modelo ja mistura xG com gol na forca de cada time (tabela_de_times.
misturar_xg_nos_jogos) - mas so nas ligas do Understat. O FotMob tem xG de
jogo em ligas que o Understat nao cobre: Brasileirao A e B, Argentino,
Colombiano, Eredivisie, Portugal, Championship, Belgica.

Mesmo metodo do backtest principal (ferramentas/backtest.py): percorre os
jogos em ordem, preve cada um so com o que se sabia antes dele e confere
com o placar. A unica diferenca entre as rodadas e o que alimenta a forca
de cada time: o gol puro (peso 0), ou gol*(1-p) + xG*p. A frequencia de
cada mercado no campeonato (a referencia do "ganho") e sempre a do gol.

Estabilidade antes de numero bonito: o ganho sai liga a liga e em cada
metade do periodo. Ganho que aparece so numa liga ou so numa metade e
sorte.

Rodar (precisa do cache de detalhes com xG: baixar_detalhes_fotmob --xg):
    .venv\Scripts\python.exe ferramentas\backtest_xg_fotmob.py
"""

import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ferramentas.backtest import MERCADOS, Base, _quando
from fontes import fonte_fotmob as fotmob
from modelo import modelo_de_gols as previsao
from nucleo import opcoes
from nucleo.forca_dos_times import HistoricoComPeso

LIGAS = {
    268: "Brasileirão Série A", 8814: "Brasileirão Série B",
    112: "Argentino", 274: "Colombiano", 57: "Eredivisie",
    61: "Primeira Liga", 48: "Championship", 40: "Bélgica",
}
PESOS = (0.0, 0.3, 0.5, 0.65, 0.8, 1.0)
AVALIADOS = ("over_2_5", "btts", "home_win", "home_scores", "away_scores")
EPS = 1e-6


def jogos_com_xg():
    """Os jogos encerrados das ligas, com placar e (quando ha) xG."""
    saida = []
    for liga, nome in LIGAS.items():
        atual = fotmob.temporada(liga)
        anteriores = fotmob.temporadas_disponiveis(atual)[1:]
        temporadas = [atual] + [
            fotmob.temporada(liga, qual, encerrada=True)
            for qual in anteriores[:opcoes.TEMPORADAS_ANTERIORES]
        ]
        for dados in temporadas:
            for p in fotmob.partidas(dados, fotmob.codigo(liga), nome):
                gols = p["score"]["fullTime"]
                if p["status"] != "FINISHED" or gols["home"] is None:
                    continue
                resumo = fotmob.detalhes_em_cache(p["id"] - fotmob.BASE_ID) or {}
                saida.append({
                    "date": p["utcDate"], "league": nome,
                    "home": p["homeTeam"]["name"], "away": p["awayTeam"]["name"],
                    "home_goals": gols["home"], "away_goals": gols["away"],
                    "xg": resumo.get("xg"),
                })
    return sorted(saida, key=lambda j: _quando(j["date"]))


class BaseComXg(Base):
    """A forca do time com a mistura; a frequencia dos mercados com o gol."""

    def __init__(self, peso):
        super().__init__()
        self.peso = peso

    def registrar_jogo(self, j):
        gc, gf = j["home_goals"], j["away_goals"]
        pc, pf = float(gc), float(gf)
        if self.peso and j["xg"]:
            pc = gc * (1 - self.peso) + j["xg"][0] * self.peso
            pf = gf * (1 - self.peso) + j["xg"][1] * self.peso
        # A forca com a mistura...
        HistoricoComPeso.registrar(self, j["league"], j["home"], j["away"], pc, pf)
        # ...e a referencia dos mercados com o placar de verdade.
        acumulado = self.ligas[j["league"]]
        total = gc + gf
        acumulado["over_1_5"] += total >= 2
        acumulado["over_2_5"] += total >= 3
        acumulado["over_3_5"] += total >= 4
        acumulado["btts"] += gc >= 1 and gf >= 1
        acumulado["home_scores"] += gc >= 1
        acumulado["away_scores"] += gf >= 1
        acumulado["home_win"] += gc > gf
        acumulado["draw"] += gc == gf
        acumulado["away_win"] += gc < gf


def rodar(jogos, peso):
    """Uma linha por jogo previsto: liga, data, probabilidade e resultado."""
    base = BaseComXg(peso)
    linhas = []
    for j in jogos:
        base.avancar_ate(_quando(j["date"]))
        lambdas = base.prever(j["league"], j["home"], j["away"])
        if lambdas and base.referencia(j["league"]):
            probs = previsao.probabilities(*lambdas)
            placar = (j["home_goals"], j["away_goals"], None, None)
            linhas.append({
                "liga": j["league"], "data": j["date"], "xg": bool(j["xg"]),
                "p": {m: probs[m] for m, _ in MERCADOS},
                "y": {m: previsao.VERIFICADORES[m](*placar) for m, _ in MERCADOS},
            })
        base.registrar_jogo(j)
    return linhas


def log_loss(linhas, mercado):
    soma = 0.0
    for linha in linhas:
        p = min(max(linha["p"][mercado], EPS), 1 - EPS)
        soma -= math.log(p) if linha["y"][mercado] else math.log(1 - p)
    return soma / len(linhas)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    jogos = jogos_com_xg()
    print(f"{len(jogos)} jogos, {sum(1 for j in jogos if j['xg'])} com xG\n")

    por_peso = {peso: rodar(jogos, peso) for peso in PESOS}
    # So os jogos avaliados nas duas rodadas e cujos DOIS times ja tinham xG
    # no historico nao importa: a comparacao e jogo a jogo, a mesma amostra.
    base = por_peso[0.0]
    n = len(base)
    metade = sorted(linha["data"] for linha in base)[n // 2]

    print("Ganho de log loss sobre o gol puro (positivo = xG ajuda)\n")
    colunas = "  ".join(f"{m:>11}" for m in AVALIADOS)
    print(f"{'peso':>5}  {colunas}   1a metade  2a metade")
    for peso in PESOS[1:]:
        linhas = por_peso[peso]
        ganhos = [1 - log_loss(linhas, m) / log_loss(base, m) for m in AVALIADOS]
        metades = []
        for primeira in (True, False):
            a = [x for x in base if (x["data"] < metade) == primeira]
            b = [x for x in linhas if (x["data"] < metade) == primeira]
            ganho = sum(1 - log_loss(b, m) / log_loss(a, m) for m in AVALIADOS)
            metades.append(ganho / len(AVALIADOS))
        print(f"{peso:>5}  " + "  ".join(f"{g:>+10.2%}" for g in ganhos)
              + f"   {metades[0]:>+8.2%}  {metades[1]:>+8.2%}")

    print("\nPor liga, peso 0,5 (media dos cinco mercados):")
    por_liga_base, por_liga_xg = defaultdict(list), defaultdict(list)
    for linha in base:
        por_liga_base[linha["liga"]].append(linha)
    for linha in por_peso[0.5]:
        por_liga_xg[linha["liga"]].append(linha)
    for liga in LIGAS.values():
        a, b = por_liga_base[liga], por_liga_xg[liga]
        if not a:
            continue
        g = sum(1 - log_loss(b, m) / log_loss(a, m) for m in AVALIADOS) / len(AVALIADOS)
        print(f"  {liga:<22} {len(a):>5} jogos   {g:>+7.2%}")


if __name__ == "__main__":
    from nucleo import registro

    registro.configurar()
    main()
