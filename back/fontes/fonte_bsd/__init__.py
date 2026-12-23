"""
A BSD (sports.bzzoiro.com): calendario, placar, numeros, lances, escalacao e
ao vivo das ligas e copas que a football-data.org gratuita nao tem, e os
detalhes de jogo das que ela tem.

Entrou em 23/12/2026 no lugar do FotMob, que desde 01/12 exige um desafio do
Cloudflare e nao responde mais a programa. E uma API oficial e gratuita, com
chave (BSD_API_KEY no .env) e 7.500 pedidos por dia. A licenca deixa guardar,
usar e modelar os dados, e nao deixa revender nem redistribuir.

E opcional em tudo: sem chave ela fica desligada; as ligas vem de um arquivo
(config/ligas_bsd.txt) que pode ficar vazio; qualquer erro aqui vira aviso,
nunca queda do pipeline; e as temporadas encerradas ficam em cache.

Como nas outras fontes, tudo e traduzido na entrada para o formato da
football-data.org. Daqui para baixo, nada no projeto sabe que a BSD existe.
"""

from fontes.fonte_bsd.antes_do_jogo import proximo_jogo  # noqa: F401
from fontes.fonte_bsd.ids import (  # noqa: F401
    BASE_ID,
    codigo,
    e_da_bsd,
    escudo,
)
from fontes.fonte_bsd.jogo_rolando import ao_vivo  # noqa: F401
from fontes.fonte_bsd.jogos import (  # noqa: F401
    AMISTOSOS_DE_SELECOES,
    como_partida,
    jogos_de_agora,
    jogos_do_dia,
    partidas,
    rolando_agora,
)
from fontes.fonte_bsd.ligas import (  # noqa: F401
    ids_de_copas,
    ler_calendarios,
    ler_competicoes_de_selecoes,
    ler_ligas_escolhidas,
)
from fontes.fonte_bsd.nomes import aprender_arbitros  # noqa: F401
from fontes.fonte_bsd.odds import medias_das_casas  # noqa: F401
from fontes.fonte_bsd.pagina_do_jogo import (  # noqa: F401
    VERSAO_DO_RESUMO,
    detalhes,
    detalhes_em_cache,
    estatisticas_curtas,
    guardar_resumo,
    linha_de_mercado,
    numeros,
)
from fontes.fonte_bsd.rede import ErroDaBsd, cabem, ligada  # noqa: F401
from fontes.fonte_bsd.temporadas import (  # noqa: F401
    temporada,
    temporadas_disponiveis,
)
