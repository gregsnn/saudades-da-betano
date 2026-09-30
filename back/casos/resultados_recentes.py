"""As ultimas rodadas de cada campeonato, com o que previmos (do banco)."""

from collections.abc import Iterable

import banco
from banco.conexao import Caminho, Dado
from modelo import resultados_recentes
from modelo.resultados_recentes import RODADAS


def montar(resultados: Iterable[Dado], db_path: Caminho,
           rodadas: int = RODADAS) -> Dado:
    """
    modelo.resultados_recentes.montar, com o que dissemos antes de cada jogo.

    So le. A conferencia de resultado acontece em `banco.conferir_previsoes`,
    e duplicar a regra aqui seria pedir para as duas versoes divergirem.
    """
    return resultados_recentes.montar(
        resultados, lambda ids: banco.previsto_antes(db_path, ids), rodadas)
