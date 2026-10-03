"""
Do historico para a previsao.

A planilha descreve cada time isolado. Aqui os times finalmente se cruzam:
o ataque de um lado encontra a defesa do outro e vira gol esperado, e o gol
esperado vira probabilidade.

A conta e a de sempre em modelo de futebol:

    gols esperados do mandante = forca de ataque em casa (A)
                               x forca de defesa fora (B)
                               x media de gols do mandante na liga

Com os dois lambdas, Poisson da a distribuicao de placares, e dela sai tudo:
over, BTTS, cada time marcar, vitoria, empate, derrota.

Nada aqui usa odds. E previsao a partir do que os times fizeram, nao aposta
com vantagem sobre o mercado - para isso faltaria a odd e a margem da casa.
"""

# O que mora em modelo/gols/, reexportado: quem importava daqui segue igual.
from modelo.gols.arbitros import (  # noqa: F401 (reexportados)
    MIN_JOGOS_ARBITRO,
    SIGMAS,
    referee_stats,
)
from modelo.gols.calibracao import (  # noqa: F401 (reexportados)
    CALIBRACAO,
    aplicar_calibracao,
    calibrar,
)
from modelo.gols.combinadas import (  # noqa: F401 (reexportados)
    COMBINADAS,
    combined_baselines,
    combined_probabilities,
)
from modelo.gols.conferencia import (  # noqa: F401 (reexportados)
    VERIFICADORES,
    _com_ht,
    _sem_ht,
    conferir_no_fim,
)
from modelo.gols.entradas import ENTRADAS  # noqa: F401 (reexportado)
from modelo.gols.incerteza import (  # noqa: F401 (reexportados)
    COM_INTERVALO,
    SEMENTE,
    SORTEIOS,
    _intervals_em_python_puro,
    _mercados_em_lote,
    intervals,
    relative_error,
)
from modelo.gols.nomes import (  # noqa: F401 (reexportados)
    NOMES_LIGA,
    nome_da_liga,
)
from modelo.gols.probabilidades import (  # noqa: F401 (reexportados)
    MAX_GOALS,
    _num,
    probabilities,
    sample_size,
)
from modelo.gols.tempos import (  # noqa: F401 (reexportados)
    SHARE_HT_PADRAO,
    SHARE_K,
    _share,
    half_time_lambdas,
    half_time_probabilities,
)
from modelo.modelo_de_gols.forca import (  # noqa: F401
    SHRINK_K,
    ajustar_forca_entre_ligas,
    ajustar_forcas_mle,
    expected_goals,
)
from modelo.modelo_de_gols.leitura import (  # noqa: F401
    LEITURA_FORTE,
    MERCADOS,
    _drivers,
    assess,
    confidence,
)
from modelo.modelo_de_gols.ligas import (  # noqa: F401
    COMPETICOES_CONTINENTAIS,
    COPAS_COM_MANDO_DAS_LIGAS,
    COPAS_SUL_AMERICANAS,
    LIGAS_SUL_AMERICANAS,
    MIN_AMOSTRA_PROPRIA,
    _linha_nacional,
    bases_do_jogo,
    league_baselines,
    league_bases,
    melhor_linha,
)
from modelo.modelo_de_gols.previsoes import (  # noqa: F401
    MODEL_VERSION,
    GolsDoJogo,
    montar_previsoes,
)
