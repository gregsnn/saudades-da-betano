r"""
Baixa, uma vez, o detalhe de cada jogo encerrado das ligas do FotMob.

O detalhe (cartões por time, escanteios, árbitro, placar do intervalo) é
uma requisição por jogo. O pipeline diário só busca os que faltam - a
rodada nova. Este programa enche o histórico de uma vez, para o modelo de
cartões e escanteios ter de onde aprender: umas mil requisições para três
temporadas de Série B, a uma por segundo.

Pode ser interrompido e rodado de novo: o que já está em cache é pulado.

Rodar (as ligas de ligas_fotmob.txt; ou os ids do FotMob na linha de
comando - 268 é o Brasileirão Série A):
    .venv\Scripts\python.exe ferramentas\baixar_detalhes_fotmob.py
    .venv\Scripts\python.exe ferramentas\baixar_detalhes_fotmob.py 268
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fontes import fonte_fotmob as fotmob
from nucleo import opcoes


def jogos_encerrados(ligas):
    """(id do FotMob, liga) de cada jogo encerrado das ligas pedidas."""
    for liga, nome in ligas:
        atual = fotmob.temporada(liga)
        temporadas = [atual] + [
            fotmob.temporada(liga, qual, encerrada=True)
            for qual in fotmob.temporadas_disponiveis(atual)[1:]
            [:opcoes.TEMPORADAS_ANTERIORES]
        ]
        for dados in temporadas:
            for partida in fotmob.partidas(dados, fotmob.codigo(liga), nome):
                if partida["status"] == "FINISHED":
                    yield partida["id"] - fotmob.BASE_ID, nome


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    ligas = (
        [(int(id_), f"FotMob {id_}") for id_ in argv if id_.isdigit()]
        or fotmob.ler_ligas_escolhidas()
    )
    pasta = Path(opcoes.CACHE_DO_FOTMOB) / "detalhes"
    faltando = [
        (id_, nome) for id_, nome in jogos_encerrados(ligas)
        if not (pasta / f"{id_}.json").exists()
    ]
    print(f"{len(faltando)} jogos sem detalhe em cache")
    for i, (id_, nome) in enumerate(faltando, 1):
        try:
            fotmob.detalhes(id_)
        except fotmob.ErroDoFotmob as erro:
            print(f"  parou em {i}: {erro} (rode de novo depois)")
            return
        if i % 50 == 0 or i == len(faltando):
            print(f"  {i}/{len(faltando)} ({nome})", flush=True)


if __name__ == "__main__":
    main()
