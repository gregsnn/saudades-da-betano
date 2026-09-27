"""
Mercado "abaixo do normal" rende menos do que promete?

O desvio de um mercado e a chance do modelo menos a taxa do campeonato
(o "normal" da liga). A aba Destaques mostrava que os de desvio negativo
entregavam uns pontos abaixo do prometido. Antes de levar isso para o
gerador de bilhetes, a pergunta nas faixas que ele usa: em cada faixa de
chance, o residuo (bateu - prometido) por faixa de desvio, com o erro
padrao. Tudo no backtest (ferramentas/backtest.py): cada jogo previsto so
com o que se sabia antes dele.

Rodar:
    .venv\\Scripts\\python.exe ferramentas\\medir_desvio.py
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ferramentas.backtest import MERCADOS, carregar_do_cache, rodar  # noqa: E402

FAIXAS_DE_CHANCE = [(0.45, 0.60), (0.60, 0.75), (0.75, 0.90), (0.90, 1.0)]
FAIXAS_DE_DESVIO = [(-1.0, -0.04, "abaixo do normal (-4+)"),
                    (-0.04, 0.04, "no normal (±4)"),
                    (0.04, 1.0, "acima do normal (+4+)")]


def medir(avaliados):
    linhas = []
    for lo, hi in FAIXAS_DE_CHANCE:
        for dlo, dhi, nome in FAIXAS_DE_DESVIO:
            pares = []
            for a in avaliados:
                for chave, _ in MERCADOS:
                    if a["resultado"][chave] is None or a["base"].get(chave) is None:
                        continue
                    # O mercado e o contrario dele ("menos de", "nao marca"):
                    # chance, normal e resultado, todos do outro lado.
                    chance, normal = a["probs"][chave], a["base"][chave]
                    bateu = 1.0 if a["resultado"][chave] else 0.0
                    for p, base, y in ((chance, normal, bateu),
                                       (1 - chance, 1 - normal, 1 - bateu)):
                        if lo <= p < hi and dlo <= p - base < dhi:
                            pares.append((p, y))
            if not pares:
                continue
            n = len(pares)
            prometido = sum(p for p, _ in pares) / n
            bateu = sum(y for _, y in pares) / n
            erro = math.sqrt(sum(p * (1 - p) for p, _ in pares)) / n
            linhas.append((f"{lo:.0%}-{hi:.0%}", nome, n, prometido, bateu,
                           bateu - prometido, erro))
    return linhas


def main():
    avaliados = rodar(carregar_do_cache())
    print(f"{len(avaliados)} jogos no backtest\n")
    print(f"{'chance':<9} {'desvio':<24} {'n':>6} {'prometido':>10} {'bateu':>7} "
          f"{'residuo':>8} {'2 erros':>8}")
    for faixa, nome, n, prometido, bateu, residuo, erro in medir(avaliados):
        marca = "  <- fora" if abs(residuo) > 2 * erro else ""
        print(f"{faixa:<9} {nome:<24} {n:>6} {prometido:>10.1%} {bateu:>7.1%} "
              f"{residuo:>+8.1%} {2 * erro:>8.1%}{marca}")


if __name__ == "__main__":
    main()
