"""
O acompanhamento dos jogos do dia (ver `jogos` para o desenho completo): o que
mudou de leitura em leitura, o relogio e os mercados de cada card.
"""

from modelo.acompanhamento.jogos import (  # noqa: F401
    ANTES,
    ENCERRADO,
    FASES_ROLANDO,
    FORA_DE_JOGO,
    INTERVALO,
    STATUS_ROLANDO,
    Acompanhamento,
)
from modelo.acompanhamento.mercados import (  # noqa: F401
    escolher_mercados,
    mercados_do_card,
)
from modelo.acompanhamento.relogio import (  # noqa: F401
    minuto,
    minuto_corrido,
    minutos_jogados,
)
