"""
O ao vivo feito pelo proprio servidor, sob demanda - sem acompanhar.bat.

O acompanhar.py le o placar uma vez por minuto o dia inteiro, e precisa do
PC ligado. Aqui a leitura so acontece quando alguem esta com a aba aberta:
cada pedido a /api/ao-vivo ve se ja passou a hora da proxima leitura (a
mesma regra do monitor: a cada minuto com jogo rolando, perto do inicio do
proximo jogo quando nao ha) e, se passou, le. Ninguem olhando, nenhuma
requisicao.

O que se perde: evento que aconteceu com a aba fechada entra na lista so
quando alguem abre de novo (o placar e a chance de agora estao sempre
certos; o historico de eventos comeca de quando alguem olhou). E o mesmo
que abrir o acompanhar.bat no meio do jogo.

Se o acompanhar.bat estiver rodando no PC (ao_vivo.json escrito ha pouco),
o servidor so repassa o que ele escreveu: e o mesmo calculo, e ele nao perde
evento nenhum.
"""

import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path

import acompanhar
from fontes import fonte_football_data_org as api
from nucleo import opcoes

# O ao_vivo.json conta como "monitor rodando" se foi escrito ha menos disto:
# o monitor reescreve a cada leitura, no maximo a cada 30 minutos.
MONITOR_RODANDO = timedelta(minutes=35)


class AoVivoSobDemanda:
    def __init__(self):
        self._trava = threading.Lock()
        self._dia = None
        self._acompanhamento = None
        self._proxima = None
        self._retrato = None

    def _do_dia(self, agora):
        """O acompanhamento de hoje: o salvo, se houver, ou um novo."""
        hoje = agora.date().isoformat()
        if self._dia != hoje:
            self._dia = hoje
            self._acompanhamento = acompanhar.ler_estado(opcoes.ESTADO_AO_VIVO, hoje)
            self._proxima = None
            self._retrato = None
        return self._acompanhamento

    def retrato(self, agora=None):
        """O estado dos jogos de hoje, lendo o placar so se ja for a hora."""
        agora = agora or datetime.now(UTC)
        with self._trava:
            acompanhamento = self._do_dia(agora)
            ainda_vale = self._proxima is None or agora < self._proxima
            if self._retrato is not None and ainda_vale:
                return self._retrato
            if not opcoes.CHAVE_DA_API:
                return {"jogos": [], "erro": "sem chave da football-data.org"}
            try:
                partidas = acompanhar.uma_leitura(acompanhamento, agora)
            except (api.ErroQueInterrompeTudo, OSError) as erro:
                # Rede ou cota: tenta de novo daqui a dois intervalos, com o
                # que ja se sabia.
                partidas = []
                espera = timedelta(seconds=opcoes.INTERVALO_AO_VIVO * 2)
                self._proxima = agora + espera
                print(f"  (ao vivo: leitura falhou: {erro})")
            else:
                self._proxima = acompanhar.proxima_leitura(
                    acompanhamento, partidas, agora
                )
            acompanhar.gravar_estado(opcoes.ESTADO_AO_VIVO, acompanhamento, self._dia)
            self._retrato = acompanhamento.retrato(
                agora, self._proxima, encerrado=self._proxima is None
            )
            return self._retrato


def monitor_do_pc_rodando(agora=None):
    """O acompanhar.bat esta escrevendo o ao_vivo.json agora?"""
    arquivo = Path(opcoes.ARQUIVO_AO_VIVO)
    if not arquivo.exists():
        return False
    escrito = datetime.fromtimestamp(arquivo.stat().st_mtime, UTC)
    return (agora or datetime.now(UTC)) - escrito < MONITOR_RODANDO
