"""
O ao vivo feito pelo proprio servidor, sob demanda: cada pedido a
/api/ao-vivo ve se ja passou a hora da proxima leitura (a cada 20 s com
jogo rolando, perto do inicio do proximo jogo quando nao ha) e, se passou,
le (servidor/leitura_ao_vivo.py). Sem ninguem olhando, a central pede o
retrato a cada 2 minutos (central.acompanhar_sozinho), e os eventos do jogo
entram na lista mesmo com a aba fechada. Os lances e numeros da BSD, que
custam mais da cota, so com a aba aberta.
"""

import contextlib
import logging
import threading
import time
from datetime import UTC, datetime, timedelta

from fontes import fonte_football_data_org as api
from modelo import ao_vivo
from modelo.acompanhamento import mercados_do_card, minuto_corrido
from nucleo import opcoes
from servidor import leitura_ao_vivo
from servidor.cota_da_bsd import COTA
from servidor.placar_ao_vivo import PARES, PLACAR

log = logging.getLogger(__name__)

# Quanto um pedido espera a leitura nova quando o retrato esta velho: a
# football-data e a BSD costumam responder em 2 a 4 segundos.
ESPERA_PELO_NOVO = 10

class AoVivoSobDemanda:
    """
    O retrato dos jogos de hoje, lido quando alguem abre a tela. So a
    primeira leitura do dia faz o pedido esperar: dali em diante, quando
    passa a hora da proxima, a tela recebe na hora o retrato que ja esta
    aqui e a leitura nova corre numa thread (ate 28/09/2026 o pedido que
    pegava a hora vencida esperava a football-data e a BSD, ~4 s).
    """

    def __init__(self):
        self._trava = threading.Lock()
        self._dia = None
        self._acompanhamento = None
        self._proxima = None
        self._retrato = None
        self._lido_em: datetime | None = None
        self._lendo: threading.Thread | None = None
        self._partidas: list = []
        self._completa_em: datetime | None = None

    def _do_dia(self, agora):
        """
        O acompanhamento de hoje: o salvo, se houver, ou um novo. Hoje em
        Brasilia - pelo UTC, as 21h o dia virava e os jogos da noite sumiam
        do ao vivo (e dos cards de bilhete) ainda rolando (28/09/2026).
        """
        hoje = agora.astimezone(opcoes.BRASILIA).date().isoformat()
        if self._dia != hoje:
            self._dia = hoje
            self._acompanhamento = leitura_ao_vivo.ler_estado(
                opcoes.ESTADO_AO_VIVO, hoje)
            self._proxima = None
            self._retrato = None
            self._partidas = []
        return self._acompanhamento

    def retrato(self, agora=None):
        """
        O estado dos jogos de hoje, lendo o placar so se ja for a hora. O
        retrato velho (passou de dois intervalos: a aba voltou do segundo
        plano, ninguem olhou por um tempo) espera a leitura nova, em vez de
        ir para a tela e o novo so chegar no pedido seguinte - ate 05/10/2026
        a pessoa recarregava a pagina e via o placar de antes.
        """
        agora = agora or datetime.now(UTC)
        esperar = None
        with self._trava:
            self._do_dia(agora)
            ainda_vale = self._proxima is None or agora < self._proxima
            if self._retrato is not None:
                if ainda_vale:
                    return self._retrato
                lendo = self._lendo is not None and self._lendo.is_alive()
                if not self._velho(agora):
                    if not lendo:
                        self._lendo = threading.Thread(
                            target=self._ler, args=(agora,), name="ler-ao-vivo",
                            daemon=True)
                        self._lendo.start()
                    return self._retrato
                if lendo:
                    esperar = self._lendo
        if esperar is not None:
            esperar.join(ESPERA_PELO_NOVO)
            return self._retrato
        return self._ler(agora)

    def _velho(self, agora):
        idade = timedelta(seconds=2 * opcoes.INTERVALO_AO_VIVO)
        return self._lido_em is None or agora - self._lido_em > idade

    def esperar_leitura(self, segundos=10):
        """Espera a leitura em segundo plano terminar (os testes usam)."""
        if self._lendo:
            self._lendo.join(segundos)

    def _partidas_de_agora(self, acompanhamento, agora):
        """So o placar da BSD; de minuto em minuto, ou se um jogo saiu dela, tudo."""
        completa = timedelta(seconds=opcoes.LEITURA_COMPLETA)
        if (self._partidas and self._completa_em and not PLACAR.sumiu
                and agora - self._completa_em < completa):
            return leitura_ao_vivo.so_o_placar(acompanhamento, self._partidas, agora)
        self._completa_em = agora
        return leitura_ao_vivo.uma_leitura(acompanhamento, agora)

    def _ler(self, agora):
        with self._trava:
            acompanhamento = self._do_dia(agora)
            # Outro pedido leu enquanto este esperava a vez: vale o dele.
            if self._retrato is not None and (self._proxima is None
                                              or agora < self._proxima):
                return self._retrato
            if not opcoes.CHAVE_DA_API:
                return {"jogos": [], "erro": "sem chave da football-data.org"}
            try:
                partidas = self._partidas_de_agora(acompanhamento, agora)
            except (api.ErroQueInterrompeTudo, api.ErroDeCota,
                    api.ErroDeUmaCompeticao, OSError) as erro:
                # Rede ou cota: tenta de novo daqui a dois intervalos, com o
                # que ja se sabia.
                partidas = []
                espera = timedelta(seconds=opcoes.INTERVALO_AO_VIVO * 2)
                self._proxima = agora + espera
                log.warning(f"  (ao vivo: leitura falhou: {erro})")
            else:
                self._partidas = partidas
                self._proxima = leitura_ao_vivo.proxima_leitura(
                    acompanhamento, partidas, agora
                )
            leitura_ao_vivo.gravar_estado(
                opcoes.ESTADO_AO_VIVO, acompanhamento, self._dia)
            self._retrato = acompanhamento.retrato(
                agora, self._proxima, encerrado=self._proxima is None
            )
            self._lido_em = agora
            return self._retrato


# --------------------------------------------------------------------------
# Lances e estatisticas da BSD, por cima do retrato
# --------------------------------------------------------------------------
#
# O retrato diz placar, minuto e chance. A BSD diz o resto: cada gol e
# cartao com minuto e jogador, e escanteios, cartoes, chutes e posse do
# momento. Dois pedidos por jogo, entao:
#   * so para jogo rolando (e uma ultima vez quando acaba);
#   * no maximo a cada DETALHE_A_CADA segundos por jogo, e todos juntos
#     dentro da cota por minuto (servidor/cota_da_bsd.py), o jogo de
#     dado mais velho primeiro;
#   * em segundo plano: a resposta a tela nunca espera a BSD - ela leva o
#     que ja chegou, e o resto aparece na leitura seguinte.

DETALHE_A_CADA = 60  # segundos (90 ate 05/10/2026)
PEDIDOS_POR_DETALHE = 2  # os lances e os numeros


class DetalhesDaBsd:
    def __init__(self):
        self._trava = threading.Lock()
        self._guardados = {}      # id do jogo no painel -> (instante, detalhe)
        self._finais = set()      # jogos ja lidos depois do apito final
        self._mercados = {}       # id -> os mercados do card na ultima leitura rolando
        self._trabalhando = False

    def _precisa(self, jogo, agora):
        if jogo.get("rolando"):
            guardado = self._guardados.get(jogo["id"])
            return not guardado or agora - guardado[0] >= DETALHE_A_CADA
        # Acabou: uma leitura depois do apito, para os ultimos lances.
        return jogo.get("fase") == "fim" and jogo["id"] not in self._finais

    def _trabalhar(self, jogos):
        from fontes import fonte_bsd as bsd
        from fontes import fonte_flashscore as flashscore

        try:
            PARES.achar(jogos)
            for jogo in jogos:
                id_bsd = PARES.id_na_bsd(jogo["id"])
                if id_bsd is None:
                    continue
                # Passou da cota do minuto: os que faltam ficam para a
                # proxima volta (ja vem na frente, pelo dado mais velho).
                if not COTA.usar(PEDIDOS_POR_DETALHE):
                    break
                try:
                    detalhe = bsd.ao_vivo(id_bsd)
                except bsd.ErroDaBsd:
                    continue
                # Liga sem numero na BSD: os do
                # Flashscore. Fora do ar, o card segue so com os lances.
                with contextlib.suppress(flashscore.ErroDoFlashscore):
                    detalhe = flashscore.completar_ao_vivo(
                        detalhe, jogo["liga"], jogo["inicio"], jogo["casa"],
                        jogo["fora"])
                with self._trava:
                    self._guardados[jogo["id"]] = (time.monotonic(), detalhe)
                    if jogo["fase"] == "fim":
                        self._finais.add(jogo["id"])
        finally:
            with self._trava:
                self._trabalhando = False

    def completar(self, retrato):
        """O retrato com lances e estatisticas; pede em segundo plano o que falta."""
        agora = time.monotonic()
        with self._trava:
            faltam = sorted(
                (j for j in retrato.get("jogos", []) if self._precisa(j, agora)),
                key=lambda j: self._guardados.get(j["id"], (0.0, None))[0])
            if faltam and not self._trabalhando:
                self._trabalhando = True
                threading.Thread(
                    target=self._trabalhar, args=(faltam,), daemon=True
                ).start()
            guardados = dict(self._guardados)
        jogos = []
        instante = datetime.now(UTC)
        for jogo in retrato.get("jogos", []):
            guardado = guardados.get(jogo["id"])
            detalhe = guardado[1] if guardado else {}
            # O relogio anda a cada pedido da tela, e nao so a cada leitura.
            jogo = {**jogo}
            comecou = jogo.pop("inicio_do_tempo", None)
            if corrido := minuto_corrido(jogo["fase"], comecou,
                                         jogo.get("minuto_jogado", 0), instante):
                jogo["minuto"] = corrido
            jogo = mercados_do_card(
                {**jogo, **detalhe}, ao_vivo.contagens(detalhe),
                self._mercados.get(jogo["id"]),
            )
            if jogo.get("rolando"):
                self._mercados[jogo["id"]] = jogo["mercados"]
            jogos.append(jogo)
        return {**retrato, "jogos": jogos}
