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

from datetime import datetime, timedelta

from modelo import ao_vivo
from modelo import modelo_de_gols as previsao

ANTES = frozenset({"SCHEDULED", "TIMED"})
ROLANDO = frozenset({"IN_PLAY", "LIVE"})
INTERVALO = frozenset({"PAUSED"})
ENCERRADO = frozenset({"FINISHED", "AWARDED"})
FORA_DE_JOGO = frozenset({"POSTPONED", "SUSPENDED", "CANCELLED"})

# Intervalo entre os dois tempos, para estimar o comeco do segundo quando o
# monitor nao viu a troca acontecer.
MINUTOS_DE_INTERVALO = 15

# Quando o minuto sai do relogio (a fonte nao manda minuto nem avisa do
# intervalo), o relogio nao sabe que o jogo parou. Passou disto de
# acrescimo no primeiro tempo, o mais provavel e que ja seja intervalo: a
# tela mostra "Intervalo" ate a hora estimada do segundo tempo, em vez de
# "45+12'". No segundo tempo, o relogio para em 90+10.
ACRESCIMO_MAXIMO_1T = 6
ACRESCIMO_MAXIMO_2T = 10

# As chances que cada evento da linha do tempo guarda.
CHANCES_DO_EVENTO = ("over_2_5", "btts")

# Os mercados de cada card mudam com o jogo: os mais provaveis de agora, de
# gols, resultado, quem marca e - com os numeros do FotMob - cartoes,
# escanteios, chutes, faltas e defesas. De cada grupo (a mesma familia, o
# mesmo time e o mesmo sentido), a linha mais dificil que ainda passa do
# LIMIAR: "Mais de 1.5" a 70% diz mais que "Mais de 0.5" a 95%, e "Vitoria
# do mandante" a 80% mais que "mandante ou empate" a 93%.
LIMIAR = 0.60
DECIDIDO = 0.995        # ja bateu: so completa o card
PISO = 0.50             # abaixo disso, nem para completar
MERCADOS_POR_CARD = 7
POR_FAMILIA = {"resultado": 1}   # as outras familias: ate 2
GRUPOS_DE_GOLS = {
    "btts": ("marca", "ambas"), "home_scores": ("marca", "casa"),
    "away_scores": ("marca", "fora"),
    "home_win": ("resultado", "1x2"), "draw": ("resultado", "1x2"),
    "away_win": ("resultado", "1x2"),
    "home_or_draw": ("resultado", "1x2"),
    "draw_or_away": ("resultado", "1x2"),
    "no_draw": ("resultado", "1x2"),
}
# O resumo do card, que vai junto do "agora".
RESUMO = ("gols_restantes", "proximo_gol_casa", "proximo_gol_fora", "sem_mais_gols")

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


def _instante(texto):
    return datetime.fromisoformat(str(texto).replace("Z", "+00:00"))


def _escudos(partida):
    """[casa, fora] do escudo de cada time, quando a fonte manda."""
    return [(partida.get("homeTeam") or {}).get("crest") or None,
            (partida.get("awayTeam") or {}).get("crest") or None]


def _placar(partida):
    """O placar de agora. Na v4 da API, `fullTime` e atualizado ao vivo."""
    placar = (partida.get("score") or {}).get("fullTime") or {}
    return placar.get("home") or 0, placar.get("away") or 0


def minuto(fase, inicio, inicio_2t, agora, minuto_da_api=None, acrescimo=None):
    """
    O minuto em dois formatos: o da tela ("34'", "45+2'", "Intervalo") e o
    que modelo.ao_vivo entende ("34", "45+2", "90+3").
    """
    if fase == "antes":
        return "", "0"
    if fase == "intervalo":
        return "Intervalo", "45+2"
    if fase == "fim":
        return "Encerrado", "90+10"
    if fase == "adiado":
        return "Adiado", "0"

    if minuto_da_api is not None:
        jogados = int(minuto_da_api)
        extra = int(acrescimo or 0)
        limite = 45 if fase == "1t" else 90
        texto = f"{limite}+{extra}" if extra else str(jogados)
        return texto + "'", texto

    if fase == "1t":
        jogados = (agora - inicio).total_seconds() / 60
        limite, base = 45, 0
    else:
        comeco = inicio_2t or inicio + timedelta(
            minutes=ao_vivo.DURACAO_DO_PRIMEIRO_TEMPO + MINUTOS_DE_INTERVALO
        )
        jogados = 45 + (agora - comeco).total_seconds() / 60
        limite, base = 90, 45

    jogados = max(jogados, base)
    if fase == "1t" and jogados > limite + ACRESCIMO_MAXIMO_1T:
        return "Intervalo", "45+2"
    if fase == "2t":
        jogados = min(jogados, limite + ACRESCIMO_MAXIMO_2T)
    if jogados > limite:
        texto = f"{limite}+{int(jogados - limite)}"
    else:
        texto = str(int(jogados))
    return texto + "'", texto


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
            "media_da_liga": medias.get(previsto["liga"]),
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
        passou = (agora - _instante(estado["inicio"])).total_seconds() / 60
        return passou > ao_vivo.DURACAO_DO_PRIMEIRO_TEMPO + MINUTOS_DE_INTERVALO

    def _comparar(self, estado, partida, agora):
        status = partida.get("status")
        gols_casa, gols_fora = _placar(partida)
        fase_antes = estado["fase"]
        eventos = []

        if status in FORA_DE_JOGO:
            if fase_antes != "adiado":
                estado["fase"] = "adiado"
                eventos.append(self._evento(estado, "adiado", agora, partida))
            return eventos

        if fase_antes == "antes" and status not in ANTES:
            estado["fase"] = "1t"
            eventos.append(self._evento(estado, "inicio", agora, partida))

        # Gols antes da troca de fase: um gol e o apito do intervalo na mesma
        # leitura aconteceram nessa ordem.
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

        if status in INTERVALO and estado["fase"] != "intervalo":
            estado["fase"] = "intervalo"
            estado["placar_1t"] = [gols_casa, gols_fora]
            eventos.append(self._evento(estado, "intervalo", agora, partida))
        elif status in ROLANDO and estado["fase"] == "intervalo":
            estado["fase"] = "2t"
            estado["inicio_2t"] = agora.isoformat()
            eventos.append(self._evento(estado, "segundo_tempo", agora, partida))
        elif status in ROLANDO and estado["fase"] == "1t":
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
            _instante(estado["inicio"]),
            _instante(inicio_2t) if inicio_2t else None,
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
        return any(e["fase"] in ("1t", "intervalo", "2t") for e in self.jogos.values())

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
                    "minuto": e.get("minuto", ""), "placar": e["placar"],
                    "placar_1t": e["placar_1t"], "antes": e["antes"],
                    "agora": e["agora"], "eventos": e["eventos"],
                    "escudos": e.get("escudos"),
                    # Para mercados_do_card (quem serve a aba), que tira os dois.
                    "medias_extras": e.get("medias_extras") or {},
                    "minuto_jogado": e.get("minuto_jogado", 0),
                }
                for e in jogos
            ],
        }


def minutos_jogados(minuto_do_modelo):
    """ "67" -> 67, "45+2" -> 47, "90+10" -> 100: o minuto corrido do jogo."""
    tempo, jogados = ao_vivo.ler_minuto(minuto_do_modelo)
    return jogados if tempo == 1 else 45 + jogados


# --------------------------------------------------------------------------
# Os mercados de cada card
# --------------------------------------------------------------------------

def _grupo(chave):
    """(familia, grupo) de um mercado: linhas do mesmo grupo se excluem no card."""
    from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS

    if chave in MERCADOS_DOS_EXTRAS:
        familia, quem, _, mais = MERCADOS_DOS_EXTRAS[chave]
        return familia, (familia, quem, mais)
    if chave in GRUPOS_DE_GOLS:
        familia, grupo = GRUPOS_DE_GOLS[chave]
        return familia, (familia, grupo)
    return "gols", ("gols", chave.startswith("over"))


def escolher_mercados(chances):
    """
    Os mercados do card. De cada grupo, a linha menos provavel que ainda
    passa do LIMIAR; sem nenhuma, a mais alta que ja bateu; sem essa, a mais
    provavel acima de PISO. Primeiro os do LIMIAR, depois os que ja bateram,
    depois os do PISO - cada faixa do mais provavel para o menos -, ate 2 por
    familia (1 de resultado) e MERCADOS_POR_CARD no total.
    """
    from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS, MERCADOS_OFERECIDOS

    por_grupo: dict = {}
    for chave, chance in chances.items():
        if chave in RESUMO or chance < PISO:
            continue
        # Linha que as casas nao vendem (o total de defesas dos dois goleiros).
        if chave in MERCADOS_DOS_EXTRAS and chave not in MERCADOS_OFERECIDOS:
            continue
        faixa = 0 if LIMIAR <= chance < DECIDIDO else 1 if chance >= DECIDIDO else 2
        # Na faixa 0, a menos provavel; na 1, a ultima (a linha mais alta);
        # na 2, a mais provavel.
        ordem = (faixa, chance if faixa == 0 else 0 if faixa == 1 else -chance)
        familia, grupo = _grupo(chave)
        if grupo not in por_grupo or ordem <= por_grupo[grupo][0]:
            por_grupo[grupo] = (ordem, familia, chave, chance)
    escolhidos: list = []
    usados: dict = {}
    for _, familia, chave, _chance in sorted(
        por_grupo.values(), key=lambda x: (x[0][0], -x[3])
    ):
        if usados.get(familia, 0) >= POR_FAMILIA.get(familia, 2):
            continue
        usados[familia] = usados.get(familia, 0) + 1
        escolhidos.append(chave)
        if len(escolhidos) == MERCADOS_POR_CARD:
            break
    return escolhidos


def mercados_do_card(jogo, contagens=None, fixados=None):
    """
    O jogo do retrato pronto para a tela: as chances de cartoes, escanteios,
    chutes, faltas e defesas somadas as de placar (antes do jogo, pelas
    medias; rolando, com o que o FotMob ja contou em `contagens`), a lista
    dos mercados do card e, em antes/agora, so as chances deles.

    `fixados`: a lista de quando o jogo ainda rolava. Encerrado, o card
    confere os mercados que mostrava - e nao escolhe de novo entre 0 e 1.
    """
    medias = jogo.pop("medias_extras", None) or {}
    minuto_jogado = jogo.pop("minuto_jogado", 0)
    fase = jogo.get("fase")
    antes, agora = dict(jogo.get("antes") or {}), dict(jogo.get("agora") or {})
    if medias:
        zerado = dict.fromkeys(medias, (0, 0))
        antes.update(ao_vivo.chances_dos_extras(medias, 0, zerado))
        if fase == "antes":
            agora.update(ao_vivo.chances_dos_extras(medias, 0, zerado))
        elif contagens:
            minuto = ao_vivo.MINUTOS_DO_JOGO if fase == "fim" else minuto_jogado
            agora.update(ao_vivo.chances_dos_extras(medias, minuto, contagens))
    if fase == "fim":
        mercados = fixados or escolher_mercados(antes)
    else:
        mercados = escolher_mercados(agora)
    jogo["mercados"] = mercados
    jogo["antes"] = {c: antes[c] for c in mercados if c in antes}
    jogo["agora"] = {c: agora[c] for c in [*mercados, *RESUMO] if c in agora}
    return jogo
