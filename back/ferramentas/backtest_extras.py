r"""
As linhas de cartao, escanteio, chute, chute no gol, falta e defesa batem?

Andando no tempo pelas planilhas (cada jogo previsto so com o que veio antes
dele), cada linha de modelo/escanteios_e_cartoes.MERCADOS_DOS_EXTRAS ganha a
chance que o modelo teria dado - com a dispersao medida (binomial negativa
onde a estatistica varia mais que um Poisson) - e e conferida com o que saiu.
Por faixa de chance: previsto contra aconteceu.

Medido em 27/09/2026 (15.505 jogos, 22 ligas): todas as faixas com mais de
200 linhas ficaram a 1-3 pontos do previsto, nas seis familias.

    .venv\Scripts\python.exe ferramentas\backtest_extras.py
"""

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fontes import fonte_football_data_uk as planilhas
from modelo import escanteios_e_cartoes as ec
from nucleo import opcoes, poisson
from nucleo.forca_dos_times import HistoricoComPeso


def calibracao(linhas, estatistica):
    """faixa (0-9) -> [linhas, bateram, soma das chances], andando no tempo."""
    coluna_casa, coluna_fora = ec.COLUNAS[estatistica]
    dispersao = ec.construir(linhas, estatistica).dispersao
    historico = HistoricoComPeso(
        encolhimento=opcoes.ENCOLHIMENTO_DOS_EXTRAS, separar_mando=False,
        jogos_minimos_do_time=ec.JOGOS_MINIMOS_DO_TIME,
        jogos_minimos_da_liga=ec.JOGOS_MINIMOS_DA_LIGA,
    )
    faixas = defaultdict(lambda: [0, 0, 0.0])
    for linha in linhas:
        casa, fora = linha.get(coluna_casa), linha.get(coluna_fora)
        if casa is None or fora is None:
            continue
        historico.avancar_ate(linha["data"])
        previsto = historico.prever(linha["liga"], linha["casa"], linha["fora"])
        if previsto:
            medias = {"total": sum(previsto), "casa": previsto[0], "fora": previsto[1]}
            for chave, (familia, quem, corte, mais) in ec.MERCADOS_DOS_EXTRAS.items():
                if familia != estatistica:
                    continue
                espalha = dispersao["total" if quem == "total" else "time"]
                chance = poisson.chance_de_passar_dispersa(medias[quem], corte, espalha)
                if not mais:
                    chance = 1 - chance
                bateu = ec.extra_bateu(chave, {estatistica: (casa, fora)})
                faixa = faixas[min(int(chance * 10), 9)]
                faixa[0] += 1
                faixa[1] += bateu
                faixa[2] += chance
        historico.registrar(linha["liga"], linha["casa"], linha["fora"], casa, fora)
    return faixas


def main():
    linhas = sorted((ec.defesas_derivadas(x) for x in planilhas.carregar()),
                    key=lambda x: x["data"])
    for estatistica in ec.COLUNAS:
        faixas = calibracao(linhas, estatistica)
        print(estatistica)
        for faixa, (n, bateram, soma) in sorted(faixas.items()):
            if n >= 200:
                print(f"  {faixa * 10:>2}% a {faixa * 10 + 10}%: "
                      f"previsto {soma / n:.0%}, saiu {bateram / n:.0%} ({n} linhas)")


if __name__ == "__main__":
    from nucleo import registro

    registro.configurar()
    main()
