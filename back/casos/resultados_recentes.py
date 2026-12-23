"""As ultimas rodadas de cada campeonato, com o que previmos (do banco)."""

from collections.abc import Iterable
from pathlib import Path

import banco
from banco.conexao import Caminho, Dado
from fontes.identidade_do_jogo import BSD
from modelo import resultados_recentes
from modelo.resultados_recentes import RODADAS


def _previsto(db_path: Caminho, ids: Iterable[int]) -> dict[int, Dado]:
    """
    O que dissemos de cada jogo, pelo id dele ou pelo do irmao na BSD: na
    Turquia, Belgica, Escocia e Grecia o resultado vem da planilha e a
    previsao nasceu com o id da BSD.
    """
    ids = list(ids)
    achados = banco.previsto_antes(db_path, ids)
    faltam = [i for i in ids if i not in achados]
    if not faltam or not db_path or not Path(db_path).exists():
        return achados
    irmaos = {i: int(irmao) for i, irmao in
              banco.ids_do_mesmo_jogo(db_path, faltam, BSD).items()}
    dos_irmaos = banco.previsto_antes(db_path, list(irmaos.values()))
    return achados | {i: dos_irmaos[irmao] for i, irmao in irmaos.items()
                      if irmao in dos_irmaos}


def montar(resultados: Iterable[Dado], db_path: Caminho,
           rodadas: int = RODADAS) -> Dado:
    """
    modelo.resultados_recentes.montar, com o que dissemos antes de cada jogo.

    So le. A conferencia de resultado acontece em `banco.conferir_previsoes`,
    e duplicar a regra aqui seria pedir para as duas versoes divergirem.
    """
    return resultados_recentes.montar(
        resultados, lambda ids: _previsto(db_path, ids), rodadas)
