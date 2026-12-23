"""
Quantos pedidos o ao vivo do servidor faz a BSD por minuto, somando todos os
jogos. A cota da BSD e por dia (7.500): sem teto, uma tarde de sabado com
vinte jogos rolando gastaria a do dia inteiro. Passou do teto, os lances dos
jogos esperam a vez (o de dado mais velho primeiro), e o relogio, que da o
placar, tem prioridade. E quando a cota do dia esta no fim, os lances param:
o que resta e do calendario e da conferencia.
"""

import threading
import time
from collections import deque

from fontes import fonte_bsd as bsd

# O teto por minuto: os lances de oito jogos.
POR_MINUTO = 16
# O que os lances ao vivo deixam da cota do dia.
COTA_GUARDADA = 1500


class Cota:
    def __init__(self, por_minuto=POR_MINUTO, relogio=time.monotonic):
        self._por_minuto = por_minuto
        self._relogio = relogio
        self._pedidos: deque[float] = deque()
        self._trava = threading.Lock()

    def _limpar(self, agora):
        while self._pedidos and agora - self._pedidos[0] >= 60:
            self._pedidos.popleft()

    def usar(self, pedidos=1):
        """Reserva `pedidos`, se ainda cabem no minuto e no dia. False: espere."""
        if not bsd.cabem(COTA_GUARDADA):
            return False
        with self._trava:
            agora = self._relogio()
            self._limpar(agora)
            if len(self._pedidos) + pedidos > self._por_minuto:
                return False
            self._pedidos.extend([agora] * pedidos)
            return True

    def registrar(self):
        """Conta um pedido que vai de qualquer jeito (o relogio do placar)."""
        with self._trava:
            agora = self._relogio()
            self._limpar(agora)
            self._pedidos.append(agora)

    def usados(self):
        with self._trava:
            self._limpar(self._relogio())
            return len(self._pedidos)


COTA = Cota()
