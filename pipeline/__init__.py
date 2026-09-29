"""
O pipeline, fase por fase (o atualizar.py chama na ordem):

    coleta      os jogos das fontes, num formato so
    times       dos jogos para os times
    extras      classificacao, escanteios e cartoes, ajustes de estilo
    prever      prever, guardar, conferir, bilhetes, recalibrar
    relatorio   o resumo no terminal
"""

from pipeline.coleta import (  # noqa: F401
    coletar_tudo,
)
from pipeline.extras import (  # noqa: F401
    COLUNAS_DAS_CONTAGENS,
    anexar_classificacao,
    anexar_escanteios_e_cartoes,
    construir_ajustes_de_estilo,
    contagens_dos_jogos,
)
from pipeline.prever import (  # noqa: F401
    prever_os_jogos,
)
from pipeline.relatorio import (  # noqa: F401
    avisar_se_o_principal_e_o_github,
    contar_o_que_aconteceu,
)
from pipeline.times import (  # noqa: F401
    montar_os_times,
)
