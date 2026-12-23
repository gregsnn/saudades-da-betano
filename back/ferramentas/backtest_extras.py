r"""
As linhas de cartao, escanteio, chute, chute no gol, falta e defesa batem?

Andando no tempo pelas planilhas (cada jogo previsto so com o que veio antes
dele), cada linha de modelo/escanteios_e_cartoes.MERCADOS_DOS_EXTRAS ganha a
chance que o modelo teria dado - com a dispersao medida ate ali (binomial
negativa onde a estatistica varia mais que um Poisson) - e e conferida com o
que saiu. Duas contas:

  * por faixa de chance, previsto contra aconteceu;
  * o nivel recente da liga (ec.NIVEL_RECENTE), com e sem, nos mesmos jogos:
    o vies das linhas "mais de" e o log loss. Os numeros dele foram
    escolhidos nos jogos de 2025; os de 2026 sao a prova.

    .venv\Scripts\python.exe ferramentas\backtest_extras.py [familia...]
"""

import math
import sys
from collections import defaultdict
from datetime import date
from itertools import groupby
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fontes import fonte_football_data_uk as planilhas
from modelo import escanteios_e_cartoes as ec

# A dispersao dos primeiros jogos, antes de haver residuo para medir.
RESIDUOS_INICIAIS = {"total": [1300.0, 1000.0], "time": [1300.0, 1000.0]}
PERIODOS = (("2025", date(2025, 1, 1), date(2026, 1, 1)),
            ("2026", date(2026, 1, 1), date(2027, 1, 1)),
            ("desde 08/2026", date(2026, 8, 1), date(2027, 1, 1)))


def previsoes(linhas, estatistica, nivel_recente=None):
    """[(data, [(chave, chance, bateu)])] de cada jogo, andando no tempo."""
    coluna_casa, coluna_fora = ec.COLUNAS[estatistica]
    historico = ec.historico_vazio(estatistica, nivel_recente)
    residuos = {quem: list(r) for quem, r in RESIDUOS_INICIAIS.items()}
    chaves = {c: m for c, m in ec.MERCADOS_DOS_EXTRAS.items() if m[0] == estatistica}
    saida = []
    com_numero = (x for x in linhas if x.get(coluna_casa) is not None
                  and x.get(coluna_fora) is not None)
    for quando, grupo in groupby(com_numero, key=lambda x: x["data"]):
        do_dia = list(grupo)
        historico.avancar_ate(quando)
        previstos = [historico.prever(x["liga"], x["casa"], x["fora"]) for x in do_dia]
        niveis = [historico.nivel_da_liga(x["liga"]) for x in do_dia]
        dispersao = {q: soma / media for q, (soma, media) in residuos.items()}
        for x, previsto, nivel in zip(do_dia, previstos, niveis, strict=True):
            saiu = (x[coluna_casa], x[coluna_fora])
            if previsto:
                chances = ec.chances_dos_extras({estatistica: {
                    "total": sum(previsto), "casa": previsto[0], "fora": previsto[1],
                    "dispersao": dispersao}})
                saida.append((quando, [
                    (c, chances[c], ec.extra_bateu(c, {estatistica: saiu}))
                    for c in chaves]))
                residuos["total"][0] += (sum(saiu) - sum(previsto)) ** 2
                residuos["total"][1] += sum(previsto)
                for s, p in zip(saiu, previsto, strict=True):
                    residuos["time"][0] += (s - p) ** 2
                    residuos["time"][1] += p
                historico.anotar_nivel(x["liga"], sum(saiu), sum(previsto) / nivel)
            historico.registrar(x["liga"], x["casa"], x["fora"], *saiu)
    return saida


def por_faixa(previstas):
    """faixa (0-9) -> [linhas, bateram, soma das chances]."""
    faixas = defaultdict(lambda: [0, 0, 0.0])
    for _, linhas in previstas:
        for _, chance, bateu in linhas:
            faixa = faixas[min(int(chance * 10), 9)]
            faixa[0] += 1
            faixa[1] += bateu
            faixa[2] += chance
    return faixas


def _perda(linhas):
    return sum(-math.log(min(max(p if bateu else 1 - p, 1e-6), 1.0))
               for _, p, bateu in linhas) / len(linhas)


def _vies(previstas):
    """Pontos que as linhas "mais de" do jogo sairam acima do previsto."""
    do_jogo = {c for c, (_, quem, _, mais) in ec.MERCADOS_DOS_EXTRAS.items()
               if quem == "total" and mais}
    sobras = [bateu - p for _, linhas in previstas for c, p, bateu in linhas
              if c in do_jogo]
    return 100 * sum(sobras) / len(sobras)


def comparar_o_nivel(sem, com):
    """Uma linha de texto por periodo: o vies e o ganho de log loss."""
    for nome, de, ate in PERIODOS:
        pares = [(a, b) for a, b in zip(sem, com, strict=True) if de <= a[0] < ate]
        if not pares:
            continue
        perdas = [_perda(a[1]) for a, _ in pares]
        ganhos = [p - _perda(b[1]) for p, (_, b) in zip(perdas, pares, strict=True)]
        media, base = sum(ganhos) / len(ganhos), sum(perdas) / len(perdas)
        erro = math.sqrt(sum((g - media) ** 2 for g in ganhos)) / len(ganhos)
        antes, depois = (_vies(lado) for lado in zip(*pares, strict=True))
        yield (f"  nivel recente, {nome} ({len(pares)} jogos): viés "
               f"{antes:+.1f} -> {depois:+.1f} "
               f"pontos, log loss {100 * media / base:+.2f}% ± {100 * erro / base:.2f}")


def main():
    linhas = sorted((ec.defesas_derivadas(x) for x in planilhas.carregar()),
                    key=lambda x: x["data"])
    for estatistica in sys.argv[1:] or ec.COLUNAS:
        print(estatistica)
        sem, com = (previsoes(linhas, estatistica, nivel) for nivel in (False, True))
        vale = com if estatistica in ec.NIVEL_RECENTE else sem
        for faixa, (n, bateram, soma) in sorted(por_faixa(vale).items()):
            if n >= 200:
                print(f"  {faixa * 10:>2}% a {faixa * 10 + 10}%: "
                      f"previsto {soma / n:.0%}, saiu {bateram / n:.0%} ({n} linhas)")
        for texto in comparar_o_nivel(sem, com):
            print(texto)


if __name__ == "__main__":
    from nucleo import registro

    registro.configurar()
    main()
