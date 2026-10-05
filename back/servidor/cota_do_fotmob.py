"""
Quantos pedidos o servidor faz ao FotMob por minuto, somando todos os jogos
(05/10/2026). A API nao e nossa nem oficial: com o ao vivo mais rapido (a
cada 30 s o relogio dos jogos, a cada 60 s os lances de cada jogo), um dia
de 20 jogos rolando ao mesmo tempo pediria 20+ por minuto. A cota segura
isso: passou do teto, os lances dos jogos esperam a vez (o de dado mais
velho primeiro), e o relogio, que da o placar, tem prioridade.

Junto com a pausa de fontes/fonte_fotmob/rede.py (403 ou 429: 15 minutos
sem pedir nada), e o cuidado para nao tomar bloqueio.
"""

import threading
import time
from collections import deque

# O teto: um pedido a cada 3 segundos, em media. O site do proprio FotMob,
# aberto num jogo, pede mais que isso.
POR_MINUTO = 20


class Cota:
    def __init__(self, por_minuto=POR_MINUTO, relogio=time.monotonic):
        self._por_minuto = por_minuto
        self._relogio = relogio
        self._pedidos: deque[float] = deque()
        self._trava = threading.Lock()

    def _limpar(self, agora):
        while self._pedidos and agora - self._pedidos[0] >= 60:
            self._pedidos.popleft()

    def usar(self):
        """Reserva um pedido, se ainda cabe neste minuto. False: espere a vez."""
        with self._trava:
            agora = self._relogio()
            self._limpar(agora)
            if len(self._pedidos) >= self._por_minuto:
                return False
            self._pedidos.append(agora)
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
