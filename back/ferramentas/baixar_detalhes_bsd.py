r"""
Baixa, uma vez, o detalhe de cada jogo encerrado das ligas da BSD.

Os números (cartões e chutes por time, escanteios, xG) são um pedido por
jogo. O pipeline completa o histórico aos poucos; este programa enche de uma
vez, até onde a cota do dia (7.500 pedidos) deixar.

Pode ser interrompido e rodado de novo: o que já está em cache é pulado.

Rodar (as ligas de config/ligas_bsd.txt e as do xG; ou os ids da BSD na linha de
comando - 9 é o Brasileirão Série A):
    .venv\Scripts\python.exe ferramentas\baixar_detalhes_bsd.py
    .venv\Scripts\python.exe ferramentas\baixar_detalhes_bsd.py 9
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from coleta.da_bsd.complementos import LIGAS_COM_XG_DA_BSD
from fontes import fonte_bsd as bsd
from fontes import pares_bsd
from nucleo import opcoes


def jogos_encerrados(ligas):
    """(id da BSD, liga) de cada jogo encerrado das ligas pedidas."""
    for liga, nome in ligas:
        atual = bsd.temporada(liga)
        temporadas = [atual] + [
            bsd.temporada(liga, qual, encerrada=True)
            for qual in bsd.temporadas_disponiveis(atual)[1:]
            [:opcoes.TEMPORADAS_ANTERIORES]
        ]
        for dados in temporadas:
            for partida in bsd.partidas(dados, bsd.codigo(liga), nome):
                if partida["status"] == "FINISHED":
                    yield partida["id"] - bsd.BASE_ID, nome


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    ligas = (
        [(int(id_), f"BSD {id_}") for id_ in argv if id_.isdigit()]
        or bsd.ler_ligas_escolhidas() + [
            (pares_bsd.LIGAS[nome], nome) for nome in sorted(LIGAS_COM_XG_DA_BSD)
            if nome in pares_bsd.LIGAS]
    )
    faltando = [(id_, nome) for id_, nome in jogos_encerrados(ligas)
                if bsd.detalhes_em_cache(id_) is None]
    print(f"{len(faltando)} jogos sem detalhe em cache")
    for i, (id_, nome) in enumerate(faltando, 1):
        try:
            bsd.numeros(id_)
        except bsd.ErroDaBsd as erro:
            print(f"  parou em {i}: {erro} (rode de novo depois)")
            return
        if i % 50 == 0 or i == len(faltando):
            print(f"  {i}/{len(faltando)} ({nome})", flush=True)


if __name__ == "__main__":
    from nucleo import registro

    registro.configurar()
    main()
