"""
A terceira fonte: FotMob, para as ligas que as outras duas nao cobrem.

A football-data.org gratuita tem 13 competicoes; as planilhas da
football-data.co.uk, mais 14 divisoes europeias. Serie B, Serie C, MLS e
quase todo o resto do mundo nao estao em nenhuma das duas. O FotMob tem,
com calendario, placar e temporadas antigas, e responde ao Python sem chave.

A ressalva que importa: a API do FotMob **nao e oficial**. E a que o proprio
site usa, sem documentacao e sem promessa - pode mudar de formato ou passar
a bloquear sem aviso. Por isso ela e opcional em tudo: as ligas vem de um
arquivo (config/ligas_fotmob.txt) que pode ficar vazio; qualquer erro aqui vira
aviso, nunca queda do pipeline; e as temporadas encerradas ficam em cache,
para que um bloqueio futuro nao apague o historico ja baixado. E educada:
um segundo entre uma requisicao e outra, e poucas por dia (uma por liga,
mais as temporadas antigas na primeira vez).

Como a segunda fonte, tudo e traduzido na entrada para o formato da
football-data.org. Daqui para baixo, nada no projeto sabe que o FotMob
existe.
"""

from fontes.fonte_fotmob.antes_do_jogo import (  # noqa: F401
    MOTIVOS_DO_DESFALQUE,
    PERTO_DO_JOGO,
    TIPOS_DE_ESCALACAO,
    VALIDADE_DO_PROXIMO,
    VALIDADE_PERTO_DO_JOGO,
    _previsao_de_volta,
    proximo_jogo,
    resumir_antes_do_jogo,
)
from fontes.fonte_fotmob.ids import (  # noqa: F401
    BASE_ID,
    URL_DO_ESCUDO,
    codigo,
    e_do_fotmob,
    escudo,
    id_do_projeto,
)
from fontes.fonte_fotmob.jogo_rolando import (  # noqa: F401
    _nome_do_jogador,
    ao_vivo,
    resumir_ao_vivo,
)
from fontes.fonte_fotmob.jogos import (  # noqa: F401
    AMISTOSOS_DE_SELECOES,
    como_partida,
    jogos_de_agora,
    jogos_do_dia,
    partidas,
)
from fontes.fonte_fotmob.ligas import (  # noqa: F401
    ids_de_copas,
    ler_calendarios,
    ler_competicoes_de_selecoes,
    ler_ligas_escolhidas,
)
from fontes.fonte_fotmob.pagina_do_jogo import (  # noqa: F401
    VERSAO_DO_RESUMO,
    detalhes,
    detalhes_em_cache,
    guardar_resumo,
    linha_de_mercado,
    resumir_detalhes,
)
from fontes.fonte_fotmob.rede import (  # noqa: F401
    ENDERECO,
    PAUSA,
    ErroDoFotmob,
    sessao,
)
from fontes.fonte_fotmob.temporadas import (  # noqa: F401
    IDADE_MAXIMA_TEMPORADA_ATUAL,
    PARTES_USADAS,
    REVALIDAR_A_TEMPORADA_ATUAL,
    temporada,
    temporada_atual_ainda_vale,
    temporadas_disponiveis,
)
