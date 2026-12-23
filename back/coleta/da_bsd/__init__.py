"""
Tudo o que vem da BSD (ver fontes/fonte_bsd/).

    coletar_calendarios()           os jogos das ligas das planilhas (K no arquivo)
    coletar_da_bsd()                ligas e copas de config/ligas_bsd.txt
    coletar_selecoes_da_bsd()       jogos de selecao (S no arquivo)
    gols_esperados_das_selecoes()      os lambdas deles, pelo Elo
    escalar_arbitros_da_football_data  arbitro, desfalques e escalacao dos
                                       proximos jogos das ligas de la
    completar_com_detalhes_da_bsd   placar do intervalo para conferir
    linhas_de_mercado_da_bsd        cartoes e escanteios, como planilha
    completar_escudos                  escudo de quem veio sem
    odds_dos_jogos                  a media das odds das casas

Cada funcao trata a falha da BSD sozinha: vira aviso, e o pipeline segue.
"""

from coleta.da_bsd.ao_vivo import (  # noqa: F401
    detalhe_ao_vivo,
    partidas_ao_vivo,
)
from coleta.da_bsd.complementos import (  # noqa: F401
    LIGAS_COM_XG_DA_BSD,
    completar_escudos,
    xg_da_bsd,
)
from coleta.da_bsd.das_selecoes import (  # noqa: F401
    coletar_selecoes_da_bsd,
    gols_esperados_das_selecoes,
)
from coleta.da_bsd.historico import (  # noqa: F401
    FLASHSCORE_POR_EXECUCAO,
    HISTORICO_POR_EXECUCAO,
    LIGAS_COM_DETALHES_DA_BSD,
    SEM_NUMEROS_BASTA,
    completar_com_detalhes_da_bsd,
    completar_com_flashscore,
    detalhes_dos_encerrados,
    linhas_de_mercado_da_bsd,
)
from coleta.da_bsd.ligas import (  # noqa: F401
    anotar_antes_do_jogo,
    coletar_calendarios,
    coletar_da_bsd,
    escalar_arbitros,
    escalar_arbitros_da_football_data,
)
from coleta.da_bsd.odds import odds_dos_jogos  # noqa: F401
