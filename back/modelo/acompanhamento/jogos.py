"""
O acompanhamento dos jogos do dia: de leitura em leitura da API, o que mudou.

A API nao avisa quando sai um gol - ela so diz, a cada consulta, o placar e
o status de cada jogo. Os eventos saem da diferenca entre uma leitura e a
anterior:

    antes      -> rolando       comecou
    placar     -> placar maior  gol (um evento por gol)
    rolando    -> intervalo     intervalo
    intervalo  -> rolando       comecou o 2o tempo
    qualquer   -> encerrado     fim de jogo

A cada evento, a chance de cada mercado e recalculada a partir daquele
minuto e daquele placar (modelo.ao_vivo) e guardada junto do evento - e o
que vira a linha do tempo da aba Ao vivo: "antes do jogo 55%, gol aos 23'
68%, intervalo 61%...". Entre um evento e outro, a chance "de agora" tambem
anda, porque o tempo passa.

O minuto: a API as vezes traz, as vezes nao (depende do plano). Quando nao
traz, ele sai do horario de inicio no primeiro tempo e do instante em que o
monitor viu o segundo tempo comecar. Se o monitor foi ligado com o segundo
tempo ja rolando, conta 47 minutos de primeiro tempo e 15 de intervalo a
partir do horario marcado.

Nada aqui fala com a rede nem com o disco: recebe as partidas como a API as
devolve e as previsoes como o banco as guarda. Quem busca e grava e o
servidor (servidor/leitura_ao_vivo.py).
"""

from modelo import ao_vivo
from modelo import modelo_de_gols as previsao
from modelo.acompanhamento.mercados import RESUMO
from modelo.acompanhamento.relogio import (
    MINUTOS_DE_INTERVALO,
    instante,
    minuto,
    minutos_jogados,
)

ANTES = frozenset({"SCHEDULED", "TIMED"})
STATUS_ROLANDO = frozenset({"IN_PLAY", "LIVE"})
INTERVALO = frozenset({"PAUSED"})
ENCERRADO = frozenset({"FINISHED", "AWARDED"})
FORA_DE_JOGO = frozenset({"POSTPONED", "SUSPENDED", "CANCELLED"})

# As fases em que o jogo esta rolando: quem decide e este modulo, e a tela
# recebe pronto (`rolando` no retrato).
FASES_ROLANDO = frozenset({"1t", "intervalo", "2t"})

# As chances que cada evento da linha do tempo guarda.
CHANCES_DO_EVENTO = ("over_2_5", "btts")

TEXTOS = {
    "inicio": "Começou",
    "gol_casa": "Gol do {casa}",
    "gol_fora": "Gol do {fora}",
    "intervalo": "Intervalo",
    "segundo_tempo": "Começou o 2º tempo",
    "fim": "Fim de jogo",
    "adiado": "Jogo adiado ou suspenso",
    "acompanhando": "Acompanhando a partir daqui",
}


def _escudos(partida):
    """[casa, fora] do escudo de cada time, quando a fonte manda."""
    return [(partida.get("homeTeam") or {}).get("crest") or None,
            (partida.get("awayTeam") or {}).get("crest") or None]


def _placar(partida):
    """O placar de agora. Na v4 da API, `fullTime` e atualizado ao vivo."""
    placar = (partida.get("score") or {}).get("fullTime") or {}
    return placar.get("home") or 0, placar.get("away") or 0


class Acompanhamento:
    """O que se sabe de cada jogo do dia, de leitura em leitura."""

    def __init__(self, jogos=None):
        # fixture_id (texto, para o dicionario ir e voltar de JSON) -> estado
        self.jogos = jogos or {}

    # ----------------------------------------------------------------------
    # Guardar e retomar: o monitor pode ser reiniciado no meio de um jogo
    # ----------------------------------------------------------------------

    def para_dict(self):
        return {"jogos": self.jogos}

    @classmethod
    def de_dict(cls, dados):
        return cls((dados or {}).get("jogos") or {})

    # ----------------------------------------------------------------------
    # Uma leitura
    # ----------------------------------------------------------------------

    def atualizar(self, partidas, previsoes, medias, agora):
        """
        Compara a leitura nova com o que se sabia e devolve os eventos
        novos, na ordem em que aconteceram. So acompanha jogo que tem
        previsao: sem os gols esperados, nao ha chance para recalcular.

        `previsoes`: fixture_id -> dict de banco.previsoes_dos_jogos.
        `medias`: liga -> media de gols por jogo (ou None).
        """
        novos = []
        for partida in partidas:
            previsto = previsoes.get(partida["id"])
            if not previsto:
                continue
            chave = str(partida["id"])
            if chave not in self.jogos:
                self.jogos[chave] = self._novo(partida, previsto, medias)
                if partida.get("status") not in ANTES:
                    # Ligado com o jogo ja rolando: os gols que ja sairam
                    # nao viram eventos, porque o minuto deles seria
                    # inventado.
                    estado = self.jogos[chave]
                    novos.append((estado, self._sincronizar(estado, partida, agora)))
                    self._recalcular_agora(estado, partida, agora)
                    continue
            elif self.jogos[chave]["fase"] == "antes":
                # Ate o apito a previsao muda (as odds, de hora em hora): vale
                # a ultima, e nao a da primeira leitura do dia (23/12/2026).
                velho, novo = self.jogos[chave], self._novo(partida, previsto, medias)
                self.jogos[chave] = {**velho, **{
                    c: novo[c] for c in ("inicio", "lambda_casa", "lambda_fora",
                                         "media_da_liga", "medias_extras", "antes")}}
            estado = self.jogos[chave]
            # Estado guardado antes de haver escudo (ou que veio sem): a
            # partida de agora pode trazer.
            if not any(estado.get("escudos") or []):
                estado["escudos"] = _escudos(partida)
            if not estado.get("medias_extras"):
                estado["medias_extras"] = previsto.get("extras") or {}
            for evento in self._comparar(estado, partida, agora):
                novos.append((estado, evento))
            self._recalcular_agora(estado, partida, agora)
        return novos

    def _novo(self, partida, previsto, medias):
        estado = {
            "id": partida["id"],
            "liga": previsto["liga"],
            "casa": previsto["casa"],
            "fora": previsto["fora"],
            "inicio": partida["utcDate"],
            "lambda_casa": previsto["lambda_casa"],
            "lambda_fora": previsto["lambda_fora"],
            "media_da_liga": ao_vivo.media_para_encolher(previsto, medias),
            "fase": "antes",
            "placar": [0, 0],
            "placar_1t": None,
            "inicio_2t": None,
            "eventos": [],
            "escudos": _escudos(partida),
            "medias_extras": previsto.get("extras") or {},
        }
        # A referencia de "antes do jogo": o mesmo calculo ao vivo aos 0' e
        # 0x0, para que a diferenca entre antes e agora seja so o que
        # aconteceu em campo.
        estado["antes"] = self._chances(estado, "0", 0, 0)
        estado["agora"] = dict(estado["antes"])
        return estado

    def _sincronizar(self, estado, partida, agora):
        """Primeira leitura de um jogo que ja comecou: acerta tudo de uma vez."""
        status = partida.get("status")
        estado["placar"] = list(_placar(partida))
        if status in FORA_DE_JOGO:
            estado["fase"] = "adiado"
        elif status in ENCERRADO:
            estado["fase"] = "fim"
        elif status in INTERVALO:
            estado["fase"] = "intervalo"
            estado["placar_1t"] = list(estado["placar"])
        else:
            estado["fase"] = "1t"
            if self._ja_no_segundo_tempo(estado, partida, agora):
                estado["fase"] = "2t"
                meio = (partida.get("score") or {}).get("halfTime") or {}
                if meio.get("home") is not None and meio.get("away") is not None:
                    estado["placar_1t"] = [meio["home"], meio["away"]]
        return self._evento(estado, "acompanhando", agora, partida)

    @staticmethod
    def _ja_no_segundo_tempo(estado, partida, agora):
        """Sem ter visto o intervalo: decide pelo minuto da API ou pelo relogio."""
        minuto_da_api = partida.get("minute")
        if minuto_da_api is not None:
            return int(minuto_da_api) > 45
        passou = (agora - instante(estado["inicio"])).total_seconds() / 60
        return passou > ao_vivo.DURACAO_DO_PRIMEIRO_TEMPO + MINUTOS_DE_INTERVALO

    def _comparar(self, estado, partida, agora):
        status = partida.get("status")
        eventos = []

        if status in FORA_DE_JOGO:
            if estado["fase"] != "adiado":
                estado["fase"] = "adiado"
                eventos.append(self._evento(estado, "adiado", agora, partida))
            return eventos

        if estado["fase"] == "antes" and status not in ANTES:
            estado["fase"] = "1t"
            eventos.append(self._evento(estado, "inicio", agora, partida))

        # Gols antes da troca de fase: um gol e o apito do intervalo na mesma
        # leitura aconteceram nessa ordem.
        eventos += self._gols(estado, partida, agora)
        eventos += self._fase(estado, partida, agora)
        return eventos

    def _gols(self, estado, partida, agora):
        """Os gols novos, e o gol que o VAR anulou saindo da linha do tempo."""
        gols_casa, gols_fora = _placar(partida)
        eventos = []
        casa_antes, fora_antes = estado["placar"]
        for _ in range(max(gols_casa - casa_antes, 0)):
            estado["placar"][0] += 1
            eventos.append(self._evento(estado, "gol_casa", agora, partida))
        for _ in range(max(gols_fora - fora_antes, 0)):
            estado["placar"][1] += 1
            eventos.append(self._evento(estado, "gol_fora", agora, partida))
        # Gol anulado pelo VAR: o placar volta, e o gol que a leitura
        # anterior tinha visto sai da linha do tempo (senao ficava la um gol
        # fantasma, com o placar que nao existe mais). A chance de agora ja
        # acompanha.
        for tipo, sobra in (("gol_casa", casa_antes - gols_casa),
                            ("gol_fora", fora_antes - gols_fora)):
            for _ in range(max(sobra, 0)):
                ultimo = next((e for e in reversed(estado["eventos"])
                               if e["tipo"] == tipo), None)
                if ultimo:
                    estado["eventos"].remove(ultimo)
        estado["placar"] = [gols_casa, gols_fora]
        return eventos

    def _fase(self, estado, partida, agora):
        """Intervalo, segundo tempo e fim: a troca de fase desta leitura."""
        status = partida.get("status")
        gols_casa, gols_fora = _placar(partida)
        eventos = []
        if status in INTERVALO and estado["fase"] != "intervalo":
            estado["fase"] = "intervalo"
            estado["placar_1t"] = [gols_casa, gols_fora]
            eventos.append(self._evento(estado, "intervalo", agora, partida))
        elif status in STATUS_ROLANDO and estado["fase"] == "intervalo":
            estado["fase"] = "2t"
            estado["inicio_2t"] = agora.isoformat()
            eventos.append(self._evento(estado, "segundo_tempo", agora, partida))
        elif status in STATUS_ROLANDO and estado["fase"] == "1t":
            # O intervalo pode ter passado entre duas leituras (monitor
            # parado por um tempo): sem ter visto a troca, decide pelo relogio.
            if self._ja_no_segundo_tempo(estado, partida, agora):
                estado["fase"] = "2t"

        if status in ENCERRADO and estado["fase"] != "fim":
            estado["fase"] = "fim"
            eventos.append(self._evento(estado, "fim", agora, partida))
        return eventos

    def _minuto(self, estado, partida, agora):
        inicio_2t = estado.get("inicio_2t")
        return minuto(
            estado["fase"],
            instante(estado["inicio"]),
            instante(inicio_2t) if inicio_2t else None,
            agora,
            partida.get("minute"),
            partida.get("injuryTime"),
        )

    def _evento(self, estado, tipo, agora, partida):
        tela, para_o_modelo = self._minuto(estado, partida, agora)
        gols_casa, gols_fora = estado["placar"]
        evento = {
            "tipo": tipo,
            "texto": TEXTOS[tipo].format(casa=estado["casa"], fora=estado["fora"]),
            "minuto": tela,
            "placar": [gols_casa, gols_fora],
            "quando": agora.isoformat(),
            "chances": {
                chave: chance for chave, chance
                in self._chances(estado, para_o_modelo, gols_casa, gols_fora).items()
                if chave in CHANCES_DO_EVENTO
            },
        }
        estado["eventos"].append(evento)
        return evento

    def _recalcular_agora(self, estado, partida, agora):
        tela, para_o_modelo = self._minuto(estado, partida, agora)
        estado["minuto"] = tela
        estado["minuto_jogado"] = minutos_jogados(para_o_modelo)
        estado["inicio_do_tempo"] = partida.get("inicioDoTempo")
        gols_casa, gols_fora = estado["placar"]
        estado["agora"] = self._chances(
            estado, para_o_modelo, gols_casa, gols_fora
        )

    @staticmethod
    def _chances(estado, minuto_do_modelo, gols_casa, gols_fora):
        """As chances do card. Jogo encerrado: so 0 ou 1, o que aconteceu."""
        if estado["fase"] == "fim":
            return {
                chave: float(bool(previsao.VERIFICADORES[chave](
                    gols_casa, gols_fora, None, None
                )))
                for _, _, chave in ao_vivo.MERCADOS_AO_VIVO
            }
        probs = ao_vivo.probabilidades(
            estado["lambda_casa"], estado["lambda_fora"], minuto_do_modelo,
            gols_casa, gols_fora, estado.get("media_da_liga"),
        )
        chaves = [chave for _, _, chave in ao_vivo.MERCADOS_AO_VIVO] + list(RESUMO)
        return {chave: probs[chave] for chave in chaves}

    # ----------------------------------------------------------------------
    # O que a aba Ao vivo le
    # ----------------------------------------------------------------------

    def em_andamento(self):
        return any(e["fase"] in FASES_ROLANDO for e in self.jogos.values())

    def retrato(self, agora, proxima_leitura=None, encerrado=False):
        """Tudo que a aba precisa, pronto para virar JSON."""
        ordem = {"1t": 0, "2t": 0, "intervalo": 0, "antes": 1, "fim": 2, "adiado": 3}
        jogos = sorted(
            self.jogos.values(),
            key=lambda e: (ordem.get(e["fase"], 9), e["inicio"], e["casa"]),
        )
        return {
            "atualizado_em": agora.isoformat(),
            "proxima_leitura": proxima_leitura.isoformat() if proxima_leitura else None,
            "encerrado": encerrado,
            "jogos": [
                {
                    "id": e["id"], "liga": e["liga"], "casa": e["casa"],
                    "fora": e["fora"], "inicio": e["inicio"], "fase": e["fase"],
                    "rolando": e["fase"] in FASES_ROLANDO,
                    "minuto": e.get("minuto", ""), "placar": e["placar"],
                    "placar_1t": e["placar_1t"], "antes": e["antes"],
                    "agora": e["agora"], "eventos": e["eventos"],
                    "escudos": e.get("escudos"),
                    # Para quem serve a aba (servidor/ao_vivo.py), que tira os tres.
                    "inicio_do_tempo": e.get("inicio_do_tempo"),
                    "medias_extras": e.get("medias_extras") or {},
                    "minuto_jogado": e.get("minuto_jogado", 0),
                }
                for e in jogos
            ],
        }
