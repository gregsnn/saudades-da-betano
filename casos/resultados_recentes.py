"""As ultimas rodadas de cada campeonato, com o que previmos (do banco)."""

import banco
from modelo import resultados_recentes
from modelo.resultados_recentes import RODADAS


def montar(resultados, db_path, rodadas=RODADAS):
    """
    modelo.resultados_recentes.montar, com o que dissemos antes de cada jogo.

    So le. A conferencia de resultado acontece em `banco.conferir_previsoes`,
    e duplicar a regra aqui seria pedir para as duas versoes divergirem.
    """
    return resultados_recentes.montar(
        resultados, lambda ids: banco.previsto_antes(db_path, ids), rodadas)
