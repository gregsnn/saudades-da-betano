r"""
Baixa, uma vez, o detalhe de cada jogo encerrado das ligas do FotMob.

O detalhe (cartões por time, escanteios, árbitro, placar do intervalo) é
uma requisição por jogo. O pipeline diário só busca os que faltam - a
rodada nova. Este programa enche o histórico de uma vez, para o modelo de
cartões e escanteios ter de onde aprender: umas mil requisições para três
temporadas de Série B, a uma por segundo.

Pode ser interrompido e rodado de novo: o que já está em cache é pulado.

Rodar (as ligas de config/ligas_fotmob.txt; ou os ids do FotMob na linha de
comando - 268 é o Brasileirão Série A):
    .venv\Scripts\python.exe ferramentas\baixar_detalhes_fotmob.py
    .venv\Scripts\python.exe ferramentas\baixar_detalhes_fotmob.py 268

Com --xg, baixa de novo também os jogos cujo resumo é de antes do xG
entrar nele (não tem a chave "xg"):
    .venv\Scripts\python.exe ferramentas\baixar_detalhes_fotmob.py --xg 268 8814
"""

import json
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
    com_xg = "--xg" in argv
    ligas = (
        [(int(id_), f"FotMob {id_}") for id_ in argv if id_.isdigit()]
        or fotmob.ler_ligas_escolhidas()
    )
    pasta = Path(opcoes.CACHE_DO_FOTMOB) / "detalhes"

    def falta(id_):
        arquivo = pasta / f"{id_}.json"
        if not arquivo.exists():
            return True
        resumo = json.loads(arquivo.read_text(encoding="utf-8"))
        return com_xg and "xg" not in resumo

    faltando = [(id_, nome) for id_, nome in jogos_encerrados(ligas) if falta(id_)]
    print(f"{len(faltando)} jogos sem detalhe em cache")
    for i, (id_, nome) in enumerate(faltando, 1):
        try:
            fotmob.detalhes(id_, refazer=com_xg)
        except fotmob.ErroDoFotmob as erro:
            print(f"  parou em {i}: {erro} (rode de novo depois)")
            return
        if i % 50 == 0 or i == len(faltando):
            print(f"  {i}/{len(faltando)} ({nome})", flush=True)


if __name__ == "__main__":
    from nucleo import registro

    registro.configurar()
    main()
