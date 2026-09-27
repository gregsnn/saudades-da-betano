r"""
Como gols, cartoes e escanteios andam juntos no mesmo jogo.

O modelo preve cada familia separada: gols por um lado, cartoes e
escanteios por outro. Numa selecao que junta as duas ("menos de 2.5 gols +
5 ou mais amarelos"), multiplicar as chances supoe que elas nao tem nada a
ver uma com a outra - e jogo travado costuma ter mais cartao. Aqui isso e
medido nas planilhas (15 mil jogos de 22 ligas europeias, com gols,
cartoes, escanteios e faltas no mesmo jogo):

    fator(A, B) = P(A e B) / (P(A) x P(B))

dentro de cada liga e temporada (a diferenca entre ligas nao entra), e
encolhido para 1 quando o par e raro. 1 = independentes; 1,15 = os dois
saem juntos 15% mais do que a multiplicacao diz.

Validacao: o fator medido so na temporada 2024/25 e usado para prever os
pares na 2025/26 (log loss contra a multiplicacao simples). So se ajudar
fora da amostra ele vai para modelo/correlacoes.json, que os bilhetes usam
(modelo/bilhetes.chance_conjunta).

    .venv\Scripts\python.exe ferramentas\medir_correlacoes.py
"""

import json
import math
import sys
from collections import defaultdict
from datetime import date
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fontes import fonte_football_data_uk as planilhas
from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS, extra_bateu
from modelo.gols.conferencia import VERIFICADORES

SAIDA = Path(__file__).resolve().parent.parent / "modelo" / "correlacoes.json"
ENCOLHIMENTO = 60  # jogos "juntos" esperados para o fator valer pela metade
EPS = 1e-9

# As condicoes de gol que os bilhetes juntam com cartao e escanteio.
DE_GOL = [
    "over_1_5", "over_2_5", "over_3_5", "under_2_5", "under_3_5", "btts", "btts_nao",
    "home_win", "draw", "away_win", "home_or_draw", "draw_or_away",
    "home_win_by_2", "away_win_by_2", "home_clean_sheet", "away_clean_sheet",
]
DOS_EXTRAS = list(MERCADOS_DOS_EXTRAS)


def _temporada(dia):
    return dia.year if dia.month >= 7 else dia.year - 1


def _condicoes(linha):
    """chave -> bateu, de uma linha de planilha."""
    gc, gf = linha["gols_casa"], linha["gols_fora"]
    saida = {c: VERIFICADORES[c](gc, gf, None, None) for c in DE_GOL}
    contagens = {"cartoes": (linha["amarelos_casa"], linha["amarelos_fora"]),
                 "escanteios": (linha["escanteios_casa"], linha["escanteios_fora"])}
    for chave in DOS_EXTRAS:
        saida[chave] = extra_bateu(chave, contagens)
    return saida


def carregar():
    campos = ("amarelos_casa", "amarelos_fora", "escanteios_casa", "escanteios_fora")
    jogos = []
    for linha in planilhas.carregar():
        if linha.get("data") and all(linha.get(c) is not None for c in campos):
            jogos.append({"grupo": (linha["liga"], _temporada(linha["data"])),
                          "temporada": _temporada(linha["data"]),
                          "bateu": _condicoes(linha)})
    return jogos


def _pares():
    """Gol x extra e extra x extra de familias diferentes."""
    for a in DE_GOL:
        for b in DOS_EXTRAS:
            yield a, b
    for a, b in combinations(DOS_EXTRAS, 2):
        if MERCADOS_DOS_EXTRAS[a][0] != MERCADOS_DOS_EXTRAS[b][0]:
            yield a, b


def fatores(jogos):
    """(a, b) -> (fator encolhido, jogos juntos esperados), por liga e temporada."""
    por_grupo = defaultdict(list)
    for j in jogos:
        por_grupo[j["grupo"]].append(j["bateu"])
    saida = {}
    for a, b in _pares():
        juntos = esperados = 0.0
        for linhas in por_grupo.values():
            n = len(linhas)
            pa = sum(x[a] for x in linhas) / n
            pb = sum(x[b] for x in linhas) / n
            juntos += sum(x[a] and x[b] for x in linhas)
            esperados += n * pa * pb
        if esperados < 1:
            continue
        cru = juntos / esperados
        peso = esperados / (esperados + ENCOLHIMENTO)
        saida[(a, b)] = (1 + (cru - 1) * peso, esperados)
    return saida


def _perda(p, aconteceu):
    return -math.log(max(p if aconteceu else 1 - p, EPS))


def validar(jogos, treino, teste):
    """
    Ganho de log loss, na temporada `teste`, de prever cada par com a
    multiplicacao x fator (medido so em `treino`) contra a multiplicacao
    simples. As chances de cada lado sao as taxas da liga na temporada.
    """
    medidos = fatores([j for j in jogos if j["temporada"] == treino])
    por_grupo = defaultdict(list)
    for j in jogos:
        if j["temporada"] == teste:
            por_grupo[j["grupo"]].append(j["bateu"])
    simples = com_fator = 0.0
    for (a, b), (fator, _) in medidos.items():
        for linhas in por_grupo.values():
            n = len(linhas)
            pa = sum(x[a] for x in linhas) / n
            pb = sum(x[b] for x in linhas) / n
            produto = pa * pb
            ajustado = min(produto * fator, pa, pb, 1 - EPS)
            for x in linhas:
                juntos = bool(x[a] and x[b])
                simples += _perda(produto, juntos)
                com_fator += _perda(ajustado, juntos)
    return (simples - com_fator) / simples


def estabilidade(jogos, treino, teste, minimo=0.05):
    """
    Os pares com fator forte (>= `minimo`) em `treino`: quantos mantem o
    sentido em `teste`, e a correlacao entre os dois. Fator que vira de
    lado de um ano para o outro e ruido; que se repete, e do jogo.
    """
    a = fatores([j for j in jogos if j["temporada"] == treino])
    b = fatores([j for j in jogos if j["temporada"] == teste])
    fortes = [k for k, (f, _) in a.items() if abs(f - 1) >= minimo and k in b]
    xa = [a[k][0] - 1 for k in fortes]
    xb = [b[k][0] - 1 for k in fortes]
    mesmo = sum((x > 0) == (y > 0) for x, y in zip(xa, xb, strict=True))
    media_a, media_b = sum(xa) / len(xa), sum(xb) / len(xb)
    cov = sum((x - media_a) * (y - media_b) for x, y in zip(xa, xb, strict=True))
    var = math.sqrt(sum((x - media_a) ** 2 for x in xa)
                    * sum((y - media_b) ** 2 for y in xb))
    return len(fortes), mesmo, cov / var


def main():
    jogos = carregar()
    temporadas = sorted({j["temporada"] for j in jogos})
    print(f"{len(jogos)} jogos com gols, cartões e escanteios; temporadas {temporadas}")
    ganho = validar(jogos, temporadas[0], temporadas[1])
    print(f"Medido em {temporadas[0]}, testado em {temporadas[1]}: "
          f"log loss dos pares {ganho:+.2%} com o fator")
    fortes, mesmo, correlacao = estabilidade(jogos, temporadas[0], temporadas[1])
    print(f"  {fortes} pares com fator de 5% ou mais: {mesmo} mantêm o sentido na "
          f"temporada seguinte (correlação {correlacao:.2f})")
    todos = fatores(jogos)
    fortes = sorted(todos.items(), key=lambda kv: -abs(kv[1][0] - 1))[:15]
    for (a, b), (fator, esperados) in fortes:
        print(f"  {a} + {b}: {fator:.3f} ({esperados:.0f} juntos esperados)")
    if ganho <= 0 or correlacao < 0.5:
        print("O fator não se sustentou fora da amostra: nada foi gravado.")
        return
    SAIDA.write_text(json.dumps({
        "medido_em": date.today().isoformat(),
        "jogos": len(jogos),
        "ganho_fora_da_amostra": round(ganho, 5),
        "estabilidade": {"pares_fortes": fortes, "mesmo_sentido": mesmo,
                         "correlacao": round(correlacao, 3)},
        "fatores": {f"{a}|{b}": round(f, 4) for (a, b), (f, _) in todos.items()
                    if abs(f - 1) >= 0.01},
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Gravado: {SAIDA}")


if __name__ == "__main__":
    main()
