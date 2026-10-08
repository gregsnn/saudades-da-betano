"""
Tudo o que vem do FotMob (fonte nao oficial; ver fontes/fonte_fotmob.py).

    coletar_do_fotmob()                ligas e copas de config/ligas_fotmob.txt
    coletar_calendarios()              so os jogos marcados das ligas K do arquivo
    coletar_selecoes_do_fotmob()       jogos de selecao (S no arquivo)
    gols_esperados_das_selecoes()      os lambdas deles, pelo Elo
    escalar_arbitros_da_football_data  arbitro e desfalques dos proximos jogos
                                       da Serie A
    completar_com_detalhes_do_fotmob   placar do intervalo para conferir
    linhas_de_mercado_do_fotmob        cartoes e escanteios, como planilha
    completar_escudos                  escudo de quem veio sem

Cada funcao trata a falha do FotMob sozinha: vira aviso, e o pipeline segue.
"""

from coleta.do_fotmob.ao_vivo import (  # noqa: F401
    detalhe_ao_vivo,
    partidas_ao_vivo,
)
from coleta.do_fotmob.complementos import (  # noqa: F401
    LIGAS_COM_XG_DO_FOTMOB,
    completar_escudos,
    xg_do_fotmob,
)
from coleta.do_fotmob.das_selecoes import (  # noqa: F401
    coletar_selecoes_do_fotmob,
    gols_esperados_das_selecoes,
)
from coleta.do_fotmob.historico import (  # noqa: F401
    FLASHSCORE_POR_EXECUCAO,
    HISTORICO_POR_EXECUCAO,
    LIGAS_COM_DETALHES_DO_FOTMOB,
    SEM_NUMEROS_BASTA,
    completar_com_detalhes_do_fotmob,
    completar_com_flashscore,
    detalhes_dos_encerrados,
    linhas_de_mercado_do_fotmob,
)
from coleta.do_fotmob.ligas import (  # noqa: F401
    anotar_antes_do_jogo,
    coletar_calendarios,
    coletar_do_fotmob,
    escalar_arbitros,
    escalar_arbitros_da_football_data,
    resumir_calendarios,
)
