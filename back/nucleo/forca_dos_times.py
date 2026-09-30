"""
Quanto cada time produz e concede, com o passado pesando menos.

E a peca central do modelo, e ate agora estava escrita tres vezes: uma no
backtest (para gols), uma em escanteios e cartoes, e uma em pandas dentro do
coletor. As tres faziam a mesma coisa com nomes diferentes, e so a primeira
tinha teste. Mudar a regra de decaimento exigia lembrar dos tres lugares.

A ideia e simples. Cada jogo entra numa soma por time e numa soma por
campeonato. Quando o tempo avanca, a base inteira e multiplicada pelo fator
de decaimento de uma vez - como o peso e exponencial, isso preserva as
proporcoes e evita refazer a conta jogo a jogo.

Depois, a forca de um time e o quanto ele foge da media do campeonato dele,
puxada de volta para essa media enquanto a amostra e curta.

Duas decisoes mudam conforme o que se esta medindo, e por isso sao
parametros e nao constantes:

  * `separar_mando` - em gols, medir casa e fora separadamente ajuda. Em
    escanteios, corta a amostra por time pela metade sem trazer sinal: a
    correlacao com o que aconteceu caiu de 0,15 para 0,11 no teste.
  * `encolhimento` - gols pedem 6, escanteios e cartoes pedem 30. Com o
    valor dos gols, o modelo de escanteios perdia para a media simples.
"""

import math
from collections import defaultdict

from nucleo import opcoes


def _ou(valor, padrao):
    """
    None e NaN viram o padrao.

    A tabela de times tem buraco onde faltou jogo - um time que ainda nao
    jogou fora de casa tem NaN na forca de visitante. Sem isto, esse NaN
    contamina a multiplicacao inteira e o jogo some da tela sem explicacao.
    """
    if valor is None:
        return padrao
    try:
        return padrao if math.isnan(valor) else valor
    except TypeError:
        return padrao


def encolher(forca, jogos, encolhimento=None):
    """
    Puxa a forca de volta para 1,00 - a media do campeonato.

    Um time com quatro jogos "acima da media" provavelmente so teve quatro
    jogos bons. O encolhimento vale em jogos ficticios de media: com 6, um
    time de 6 jogos fica exatamente no meio do caminho entre o que mostrou e
    a media; com 30 jogos o efeito praticamente some.
    """
    if encolhimento is None:
        encolhimento = opcoes.ENCOLHIMENTO_DOS_GOLS
    forca = _ou(forca, 1.0)
    jogos = _ou(jogos, 0) or 0
    return (jogos * forca + encolhimento) / (jogos + encolhimento)


class HistoricoComPeso:
    """
    O que se sabia ate um instante, com o passado valendo menos.

    O tempo so anda para frente. Chame `avancar_ate` antes de consultar e
    `registrar` depois - nessa ordem, senao o jogo entra na base que o
    previu e a medicao vira autoelogio.
    """

    def __init__(self, meia_vida=None, encolhimento=None, separar_mando=True,
                 jogos_minimos_do_time=4, jogos_minimos_da_liga=40):
        self.meia_vida = meia_vida or opcoes.MEIA_VIDA_EM_DIAS
        self.encolhimento = (
            opcoes.ENCOLHIMENTO_DOS_GOLS if encolhimento is None
            else encolhimento
        )
        self.separar_mando = separar_mando
        self.jogos_minimos_do_time = jogos_minimos_do_time
        self.jogos_minimos_da_liga = jogos_minimos_da_liga

        self.momento = None
        self.times: defaultdict = defaultdict(lambda: defaultdict(float))
        self.ligas: defaultdict = defaultdict(lambda: defaultdict(float))

    # ----------------------------------------------------------------------
    # O tempo
    # ----------------------------------------------------------------------

    def avancar_ate(self, quando):
        """Envelhece a base inteira ate este instante."""
        if self.momento is None:
            self.momento = quando
            return

        dias = self._dias_entre(self.momento, quando)
        if dias <= 0:
            return

        fator = 0.5 ** (dias / self.meia_vida)
        for acumulado in (*self.times.values(), *self.ligas.values()):
            for chave in acumulado:
                # A contagem crua de jogos nao decai: ela responde "ja houve
                # campeonato suficiente para a media significar algo?", que
                # e pergunta sobre quantidade, nao sobre atualidade.
                if chave != "jogos":
                    acumulado[chave] *= fator
        self.momento = quando

    @staticmethod
    def _dias_entre(antes, depois):
        """Aceita data ou instante: as fontes trazem os dois formatos."""
        diferenca = depois - antes
        segundos = getattr(diferenca, "total_seconds", None)
        return segundos() / 86400 if segundos else diferenca.days

    # ----------------------------------------------------------------------
    # O que entra
    # ----------------------------------------------------------------------

    def registrar(self, liga, casa, fora, produzido_casa, produzido_fora):
        """Soma o jogo a base. Sempre depois de prever, nunca antes."""
        dono = self.times[(liga, casa)]
        dono["casa_peso"] += 1
        dono["casa_produziu"] += produzido_casa
        dono["casa_concedeu"] += produzido_fora

        visita = self.times[(liga, fora)]
        visita["fora_peso"] += 1
        visita["fora_produziu"] += produzido_fora
        visita["fora_concedeu"] += produzido_casa

        # Sem separar mando, cada time tem um par unico de somas. Mantemos os
        # dois conjuntos sempre: custa pouco e permite trocar a estrategia
        # sem recoletar nada.
        for alvo, produziu, concedeu in (
            (dono, produzido_casa, produzido_fora),
            (visita, produzido_fora, produzido_casa),
        ):
            alvo["peso"] += 1
            alvo["produziu"] += produziu
            alvo["concedeu"] += concedeu

        campeonato = self.ligas[liga]
        campeonato["jogos"] += 1
        campeonato["peso"] += 1
        campeonato["casa"] += produzido_casa
        campeonato["fora"] += produzido_fora

    # ----------------------------------------------------------------------
    # O que sai
    # ----------------------------------------------------------------------

    def medias_do_campeonato(self, liga):
        """Media do mandante e do visitante, ou None se ainda for cedo."""
        campeonato = self.ligas.get(liga)
        if not campeonato:
            return None
        if campeonato["jogos"] < self.jogos_minimos_da_liga:
            return None
        if campeonato["peso"] <= 0:
            return None
        media_casa = campeonato["casa"] / campeonato["peso"]
        media_fora = campeonato["fora"] / campeonato["peso"]
        if media_casa <= 0 or media_fora <= 0:
            return None
        return media_casa, media_fora

    def _amostra(self, time, mando):
        """Peso e somas do time, no recorte que esta estrategia usa."""
        if self.separar_mando:
            return (time[mando + "_peso"], time[mando + "_produziu"],
                    time[mando + "_concedeu"])
        return time["peso"], time["produziu"], time["concedeu"]

    def prever(self, liga, casa, fora):
        """
        Quanto cada lado deve produzir, ou None se a amostra nao sustenta.

        Devolver None e a resposta certa quando falta historico. O painel
        prefere nao mostrar o jogo a mostrar um numero que nao se apoia em
        nada.
        """
        medias = self.medias_do_campeonato(liga)
        if not medias:
            return None
        media_casa, media_fora = medias

        dono = self.times.get((liga, casa))
        visita = self.times.get((liga, fora))
        if not dono or not visita:
            return None

        peso_dono, dono_produziu, dono_concedeu = self._amostra(dono, "casa")
        peso_visita, visita_produziu, visita_concedeu = self._amostra(
            visita, "fora"
        )
        if (peso_dono < self.jogos_minimos_do_time
                or peso_visita < self.jogos_minimos_do_time):
            return None

        # Sem separar mando, a referencia do time e a media geral: as somas
        # dele misturam jogos dentro e fora de casa.
        if self.separar_mando:
            referencia_casa, referencia_fora = media_casa, media_fora
        else:
            geral = (media_casa + media_fora) / 2
            referencia_casa = referencia_fora = geral

        def forca(soma, peso, media):
            return encolher((soma / peso) / media, peso, self.encolhimento)

        ataque_do_dono = forca(dono_produziu, peso_dono, referencia_casa)
        defesa_da_visita = forca(visita_concedeu, peso_visita, referencia_casa)
        ataque_da_visita = forca(visita_produziu, peso_visita, referencia_fora)
        defesa_do_dono = forca(dono_concedeu, peso_dono, referencia_fora)

        return (
            ataque_do_dono * defesa_da_visita * media_casa,
            ataque_da_visita * defesa_do_dono * media_fora,
        )
