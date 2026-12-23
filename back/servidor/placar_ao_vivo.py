"""
O placar da BSD por cima do das outras leituras: um pedido (/events/live/) traz
todos os jogos rolando, inclusive os das ligas da football-data.org, que no
plano gratis manda o placar atrasado e nao diz o minuto (23/12/2026).
"""

import logging
from datetime import datetime, timedelta

from fontes import fonte_bsd as bsd
from fontes import pares_bsd
from modelo.acompanhamento import ANTES, ENCERRADO, FORA_DE_JOGO
from servidor.cota_da_bsd import COTA, COTA_GUARDADA

log = logging.getLogger(__name__)

# O jogo que saiu da lista (acabou, ou a BSD falhou) fica com o ultimo placar
# visto por este tempo, se a outra leitura nao trouxer novidade: ela pode estar
# atrasada, e o gol sumiria da tela para voltar depois.
SEGURAR = timedelta(minutes=5)
# De quando a quando um jogo pode estar rolando, pelo horario marcado.
ANTES_DO_INICIO = timedelta(minutes=5)
DEPOIS_DO_INICIO = timedelta(hours=4)


class ParesDaBsd:
    """O id na BSD de cada jogo do dia (dicts com id, liga, inicio, casa, fora)."""

    def __init__(self):
        self._ids = {}

    def achar(self, jogos):
        faltam = [j for j in jogos
                  if j["id"] < bsd.BASE_ID and j["id"] not in self._ids]
        for liga in {j["liga"] for j in faltam}:
            linhas = [{"fixture_id": j["id"], "date": j["inicio"], "home": j["casa"],
                       "away": j["fora"]} for j in faltam if j["liga"] == liga]
            try:
                achados = pares_bsd.ids_dos_jogos(linhas, liga)
            except bsd.ErroDaBsd as erro:
                log.warning(f"  (sem par na BSD para {liga} desta vez: {erro})")
                continue
            for linha in linhas:            # sem par: nao tenta de novo
                id_ = linha["fixture_id"]
                self._ids[id_] = achados.get(id_)

    def id_na_bsd(self, id_):
        return id_ - bsd.BASE_ID if id_ >= bsd.BASE_ID else self._ids.get(id_)


PARES = ParesDaBsd()


def _gols(partida):
    placar = partida["score"]["fullTime"]
    return (placar.get("home") or 0) + (placar.get("away") or 0)


def _por_cima(partida, vivo):
    return {**partida, "status": vivo["status"],
            "score": {**partida["score"], "fullTime": vivo["score"]["fullTime"]},
            **{c: vivo.get(c) for c in ("minute", "injuryTime", "inicioDoTempo")}}


class PlacarDaBsd:
    def __init__(self, pares=PARES):
        self._pares = pares
        self._vistos = {}       # id do jogo -> (quando, a partida na BSD)
        self._na_lista = set()
        # Um jogo saiu da lista na ultima leitura: hora de ler tudo de novo.
        self.sumiu = False

    def aplicar(self, partidas, previsoes, agora):
        """As partidas, as que estao rolando com o placar e o relogio da BSD."""
        self.sumiu = False
        podem = [p for p in partidas if self._pode_estar_rolando(p, agora)]
        if not podem or not bsd.ligada() or not bsd.cabem(COTA_GUARDADA):
            return partidas
        self._pares.achar([
            {"id": p["id"], "liga": previsoes[p["id"]]["liga"], "inicio": p["utcDate"],
             "casa": previsoes[p["id"]]["casa"], "fora": previsoes[p["id"]]["fora"]}
            for p in podem])
        COTA.registrar()
        try:
            rolando = bsd.rolando_agora()
        except bsd.ErroDaBsd as erro:
            log.warning(f"  (sem o placar da BSD nesta leitura: {erro})")
            rolando = None
        novos = {p["id"]: self._uma(p, rolando or {}, agora) for p in podem}
        if rolando is not None:
            na_lista = {p["id"] for p in podem
                        if self._pares.id_na_bsd(p["id"]) in rolando}
            self.sumiu = bool(self._na_lista - na_lista)
            self._na_lista = na_lista
        return [novos.get(p["id"], p) for p in partidas]

    @staticmethod
    def _pode_estar_rolando(partida, agora):
        if partida.get("status") in ENCERRADO | FORA_DE_JOGO:
            return False
        inicio = datetime.fromisoformat(partida["utcDate"].replace("Z", "+00:00"))
        return inicio - ANTES_DO_INICIO <= agora <= inicio + DEPOIS_DO_INICIO

    def _uma(self, partida, rolando, agora):
        vivo = rolando.get(self._pares.id_na_bsd(partida["id"]))
        if vivo and vivo["status"] not in ANTES:
            self._vistos[partida["id"]] = (agora, vivo)
            return _por_cima(partida, vivo)
        quando, antes = self._vistos.get(partida["id"], (None, None))
        if antes and agora - quando <= SEGURAR and _gols(partida) <= _gols(antes):
            return _por_cima(partida, antes)
        return partida


PLACAR = PlacarDaBsd()
