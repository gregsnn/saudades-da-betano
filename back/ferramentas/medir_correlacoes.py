r"""
Como gols, cartoes, escanteios, chutes, faltas e defesas andam juntos no
mesmo jogo - alem do que o modelo ja sabe.

O modelo preve cada familia separada. Numa selecao que junta duas ("menos
de 2.5 gols + 5 ou mais amarelos"), multiplicar as chances supoe que, dado
o que o modelo ja preve para aquele jogo, uma nao tem nada a ver com a
outra. Aqui isso e medido nas planilhas (15 mil jogos de 22 ligas
europeias, com tudo no mesmo jogo), andando no tempo - cada jogo previsto
so com o que veio antes dele:

    fator(A, B) = (jogos em que A e B sairam) / soma de P(A) x P(B)

com P(A) e P(B) as chances que o modelo daria AQUELE jogo. Medir contra a
media da liga (a primeira versao) contaria duas vezes o que o modelo ja
sabe: time que chuta muito faz mais chute no gol e mais defesa do goleiro
adversario, e as chances do jogo ja sobem por isso. Encolhido para 1
quando o par e raro. 1 = independentes; 1,15 = saem juntos 15% mais.

Validacao: o fator medido so na temporada 2024/25 e usado para prever os
pares na 2025/26 (log loss contra a multiplicacao simples), e os fatores
fortes precisam manter o sentido de um ano para o outro. So assim ele vai
para modelo/correlacoes.json (modelo/bilhetes.chance_conjunta).

    .venv\Scripts\python.exe ferramentas\medir_correlacoes.py
"""

import json
import math
import sys
from datetime import date
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from ferramentas.backtest import Base
from fontes import fonte_football_data_uk as planilhas
from modelo import escanteios_e_cartoes as ec
from modelo.gols.conferencia import VERIFICADORES
from modelo.gols.probabilidades import probabilities
from nucleo import opcoes, poisson
from nucleo.forca_dos_times import HistoricoComPeso

SAIDA = Path(__file__).resolve().parent.parent / "modelo" / "correlacoes.json"
ENCOLHIMENTO = 60  # jogos "juntos" esperados para o fator valer pela metade
EPS = 1e-9

# As condicoes de gol que os bilhetes juntam com o resto.
DE_GOL = [
    "over_1_5", "over_2_5", "over_3_5", "under_2_5", "under_3_5", "btts", "btts_nao",
    "home_win", "draw", "away_win", "home_or_draw", "draw_or_away",
    "home_win_by_2", "away_win_by_2", "home_clean_sheet", "away_clean_sheet",
    "decided_by_1", "home_over_1_5", "away_over_1_5",
]
DOS_EXTRAS = list(ec.MERCADOS_DOS_EXTRAS)
CONDICOES = DE_GOL + DOS_EXTRAS


def _temporada(dia):
    return dia.year if dia.month >= 7 else dia.year - 1


def _historico():
    return HistoricoComPeso(
        encolhimento=opcoes.ENCOLHIMENTO_DOS_EXTRAS, separar_mando=False,
        jogos_minimos_do_time=ec.JOGOS_MINIMOS_DO_TIME,
        jogos_minimos_da_liga=ec.JOGOS_MINIMOS_DA_LIGA,
    )


def carregar():
    """
    Andando no tempo: de cada jogo com tudo previsto, o que saiu (bateu) e a
    chance que o modelo daria (prob), numa linha por jogo e uma coluna por
    condicao de CONDICOES. Devolve (temporadas, bateu, prob).
    """
    campos = [c for par in ec.COLUNAS.values() for c in par
              if not c.startswith("defesas")]
    linhas = sorted(
        (ec.defesas_derivadas(x) for x in planilhas.carregar()
         if x.get("data") and all(x.get(c) is not None for c in campos)),
        key=lambda x: x["data"],
    )
    dispersoes = {f: ec.construir(linhas, f).dispersao for f in ec.COLUNAS}
    extras = {f: _historico() for f in ec.COLUNAS}
    gols = Base()
    temporadas, bateu, prob = [], [], []
    for linha in linhas:
        gols.avancar_ate(linha["data"])
        for h in extras.values():
            h.avancar_ate(linha["data"])
        lambdas = gols.prever(linha["liga"], linha["casa"], linha["fora"])
        medias = {f: h.prever(linha["liga"], linha["casa"], linha["fora"])
                  for f, h in extras.items()}
        if lambdas and all(medias.values()):
            chances = probabilities(*lambdas)
            gc, gf = linha["gols_casa"], linha["gols_fora"]
            saiu = [VERIFICADORES[c](gc, gf, None, None) for c in DE_GOL]
            previsto = [chances[c] for c in DE_GOL]
            contagens = {f: (linha[a], linha[b]) for f, (a, b) in ec.COLUNAS.items()}
            for chave in DOS_EXTRAS:
                familia, quem, corte, mais = ec.MERCADOS_DOS_EXTRAS[chave]
                m = medias[familia]
                media = {"total": m[0] + m[1], "casa": m[0], "fora": m[1]}[quem]
                espalha = dispersoes[familia]["total" if quem == "total" else "time"]
                passa = poisson.chance_de_passar_dispersa(media, corte, espalha)
                previsto.append(passa if mais else 1 - passa)
                saiu.append(ec.extra_bateu(chave, contagens))
            temporadas.append(_temporada(linha["data"]))
            bateu.append(saiu)
            prob.append(previsto)
        gols.registrar(linha["liga"], linha["casa"], linha["fora"],
                       linha["gols_casa"], linha["gols_fora"])
        for f, h in extras.items():
            a, b = ec.COLUNAS[f]
            h.registrar(linha["liga"], linha["casa"], linha["fora"], linha[a], linha[b])
    return (np.array(temporadas), np.array(bateu, dtype=bool),
            np.array(prob, dtype=float))


def _pares():
    """Gol x extra e extra x extra de familias diferentes, como indices."""
    indice = {c: i for i, c in enumerate(CONDICOES)}
    for a in DE_GOL:
        for b in DOS_EXTRAS:
            yield a, b, indice[a], indice[b]
    for a, b in combinations(DOS_EXTRAS, 2):
        if ec.MERCADOS_DOS_EXTRAS[a][0] != ec.MERCADOS_DOS_EXTRAS[b][0]:
            yield a, b, indice[a], indice[b]


def fatores(bateu, prob):
    """(a, b) -> (fator encolhido, jogos juntos esperados pelo modelo)."""
    saida = {}
    for a, b, i, j in _pares():
        juntos = float((bateu[:, i] & bateu[:, j]).sum())
        esperados = float((prob[:, i] * prob[:, j]).sum())
        if esperados < 1:
            continue
        cru = juntos / esperados
        peso = esperados / (esperados + ENCOLHIMENTO)
        saida[(a, b)] = (1 + (cru - 1) * peso, esperados)
    return saida


def validar(temporadas, bateu, prob, treino, teste):
    """
    Ganho de log loss, na temporada `teste`, de prever cada par com
    P(A) x P(B) x fator (fator medido so em `treino`) contra P(A) x P(B).
    """
    t = temporadas == treino
    medidos = fatores(bateu[t], prob[t])
    v = temporadas == teste
    b, p = bateu[v], prob[v]
    indice = {c: i for i, c in enumerate(CONDICOES)}
    simples = com_fator = 0.0
    for (a, c), (fator, _) in medidos.items():
        i, j = indice[a], indice[c]
        produto = p[:, i] * p[:, j]
        ajustado = np.minimum(np.minimum(produto * fator, p[:, i]), p[:, j])
        juntos = b[:, i] & b[:, j]
        for chance, soma in ((produto, "simples"), (ajustado, "com")):
            perda = -np.log(np.clip(np.where(juntos, chance, 1 - chance), EPS, 1))
            if soma == "simples":
                simples += perda.sum()
            else:
                com_fator += perda.sum()
    return (simples - com_fator) / simples


def estabilidade(temporadas, bateu, prob, treino, teste, minimo=0.05):
    """Dos pares com fator forte em `treino`: quantos mantem o sentido em `teste`."""
    a = fatores(bateu[temporadas == treino], prob[temporadas == treino])
    b = fatores(bateu[temporadas == teste], prob[temporadas == teste])
    fortes = [k for k, (f, _) in a.items() if abs(f - 1) >= minimo and k in b]
    if len(fortes) < 3:
        return len(fortes), 0, 0.0
    xa = np.array([a[k][0] - 1 for k in fortes])
    xb = np.array([b[k][0] - 1 for k in fortes])
    mesmo = int(((xa > 0) == (xb > 0)).sum())
    return len(fortes), mesmo, float(np.corrcoef(xa, xb)[0, 1])


def main():
    temporadas, bateu, prob = carregar()
    anos = sorted(set(temporadas.tolist()))
    print(f"{len(temporadas)} jogos com tudo previsto; temporadas {anos}")
    ganho = validar(temporadas, bateu, prob, anos[0], anos[1])
    print(f"Medido em {anos[0]}, testado em {anos[1]}: log loss dos pares "
          f"{ganho:+.2%} com o fator")
    fortes, mesmo, correlacao = estabilidade(
        temporadas, bateu, prob, anos[0], anos[1])
    print(f"  {fortes} pares com fator de 5% ou mais: {mesmo} mantêm o sentido na "
          f"temporada seguinte (correlação {correlacao:.2f})")
    todos = fatores(bateu, prob)
    for (a, b), (fator, esperados) in sorted(
            todos.items(), key=lambda kv: -abs(math.log(kv[1][0])))[:15]:
        print(f"  {a} + {b}: {fator:.3f} ({esperados:.0f} juntos esperados)")
    if ganho <= 0 or correlacao < 0.5:
        print("O fator não se sustentou fora da amostra: nada foi gravado.")
        return
    SAIDA.write_text(json.dumps({
        "medido_em": date.today().isoformat(),
        "jogos": int(len(temporadas)),
        "ganho_fora_da_amostra": round(ganho, 5),
        "estabilidade": {"pares_fortes": fortes, "mesmo_sentido": mesmo,
                         "correlacao": round(correlacao, 3)},
        "fatores": {f"{a}|{b}": round(f, 4) for (a, b), (f, _) in todos.items()
                    if abs(f - 1) >= 0.01},
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Gravado: {SAIDA}")


if __name__ == "__main__":
    from nucleo import registro

    registro.configurar()
    main()
