"""
Escanteios e cartoes: as duas estatisticas alem do placar que temos.

Vem da football-data.co.uk, junto com as odds, e cobrem 22 campeonatos da
Europa - nao todos os que o painel mostra. Fora deles nao ha numero nenhum
aqui, e preferimos nao mostrar nada a mostrar um palpite.

O modelo e o mesmo dos gols: forca de ataque vezes fraqueza da defesa vezes
a media do campeonato. A maquina esta em `forca_dos_times`; o que este
modulo traz e o ajuste que escanteio pede e gol nao, e os dois foram
medidos, nao escolhidos:

  * NAO separamos casa e fora na forca do time. Nos gols, separar ajuda; em
    escanteios corta a amostra por time pela metade sem trazer sinal - a
    correlacao com o que aconteceu caiu de 0,15 para 0,11 quando testamos.

  * O encolhimento e cinco vezes maior: 30 jogos, contra 6 dos gols.
    Escanteios variam muito mais do que o time explica, e com encolhimento
    baixo o modelo vira ruido - chegava a perder para a media simples do
    campeonato.

Com esse ajuste, medido em 12.027 partidas (escanteios) e 13.012 (cartoes)
previstas so com o que se sabia antes delas, o modelo supera a media do
campeonato em todas as linhas:

    escanteios  +0,73% a +0,82% de Brier   (decil baixo 8,9 / alto 10,6)
    cartoes     +0,87% a +1,35% de Brier   (decil baixo 3,2 / alto 5,0)

O ganho e pequeno. Em cartoes a separacao entre jogos e boa: o decimo mais
calmo tem pouco mais da metade dos cartoes do decimo mais quente, e isso da
para ler na tela. Em escanteios a diferenca e de 1,7 escanteio entre os
extremos, o que e pouco para apostar e suficiente para informar.

Nao ha correcao de vies aqui, e isso tambem foi medido. Os cartoes previstos
ficaram 0,16 acima do que aconteceu no historico completo, o que parecia
pedir um fator de correcao. Treinando o fator na primeira metade e testando
na segunda, ele piorou: o vies que sobrava sem correcao era +0,08 e a
"correcao" jogou para -0,18. O desvio era do periodo, nao do modelo.

Chutes, chutes no gol e defesas sao outra historia: ver NIVEL_RECENTE.
"""

from collections import defaultdict

from nucleo import opcoes, poisson
from nucleo.forca_dos_times import HistoricoComPeso


class HistoricoDeExtras(HistoricoComPeso):
    """
    O historico de uma estatistica extra (escanteios, cartoes...): o de
    qualquer estatistica, mais a ficha de cada arbitro ([saiu, previsto,
    jogos]), quanto a estatistica varia alem do Poisson e, nas de
    NIVEL_RECENTE, o nivel das ultimas semanas de cada liga.
    """

    def __init__(self, nivel_recente=False, **opcoes_do_historico):
        super().__init__(**opcoes_do_historico)
        self.nivel_recente = nivel_recente
        self.arbitros: dict[str, list] = {}
        self.dispersao: dict = {}
        # liga -> [saiu, previsto, jogos], envelhecendo depressa.
        self.niveis: defaultdict = defaultdict(lambda: [0.0, 0.0, 0.0])

    def avancar_ate(self, quando):
        dias = self._dias_entre(self.momento, quando) if self.momento else 0
        super().avancar_ate(quando)
        if dias > 0:
            fator = 0.5 ** (dias / MEIA_VIDA_DO_NIVEL)
            for nivel in self.niveis.values():
                nivel[:] = [valor * fator for valor in nivel]

    def nivel_da_liga(self, liga):
        """Quanto a liga tem saido acima do previsto: 1,05 = 5% a mais."""
        saiu, previsto, jogos = self.niveis.get(liga, (0.0, 0.0, 0.0))
        if not self.nivel_recente or previsto <= 0:
            return 1.0
        no_normal = JOGOS_NO_NIVEL_NORMAL * previsto / jogos
        return (saiu + no_normal) / (previsto + no_normal)

    def anotar_nivel(self, liga, saiu, previsto):
        """Soma um jogo ao nivel. `previsto`: o total sem o nivel."""
        nivel = self.niveis[liga]
        nivel[0] += saiu
        nivel[1] += previsto
        nivel[2] += 1

    def prever(self, liga, casa, fora):
        previsto = super().prever(liga, casa, fora)
        if not previsto:
            return previsto
        nivel = self.nivel_da_liga(liga)
        return previsto[0] * nivel, previsto[1] * nivel


# As estatisticas que mudam de patamar de uma temporada para a outra: a
# meia-vida de um ano demora meses para notar. Em 2026/27 a Bundesliga foi de
# 26 para 31 chutes por jogo, e o app dizia 51% onde acontecia 60% (2.972
# jogos, 12/2026). O previsto e multiplicado por quanto cada liga tem saido
# acima dele nas ultimas semanas, encolhido como se houvesse mais
# JOGOS_NO_NIVEL_NORMAL jogos exatamente no previsto.
#
# Meia-vida e encolhimento escolhidos nos jogos de 2025 e medidos nos de 2026
# (ferramentas/backtest_extras.py). Escanteios pioram e cartoes quase nao mudam:
# ficam sem. Faltas melhoram (+0,80% de log loss em 2026) e ainda estao de fora.
NIVEL_RECENTE = frozenset({"chutes", "chutes_no_gol", "defesas"})
MEIA_VIDA_DO_NIVEL = 30
JOGOS_NO_NIVEL_NORMAL = 30

# Amostra minima. Dez jogos, contra os quatro que os gols pedem: com
# encolhimento de 30, abaixo disso a forca do time e quase toda media da
# liga e a previsao nao diz nada que a media ja nao dissesse.
JOGOS_MINIMOS_DO_TIME = 10
JOGOS_MINIMOS_DA_LIGA = 40

# O arbitro, nos cartoes: o quanto os jogos dele sairam acima ou abaixo do
# que os times previam, encolhido como se ele tivesse mais este tanto de
# jogos exatamente na media. Medido em walk-forward nos 5.813 jogos das
# planilhas com arbitro (ferramentas/backtest_arbitro.py), log loss das
# linhas de 3.5 e 4.5 cartoes contra nao corrigir:
#
#     K=10  +0,27% [-0,21%, +0,70%]
#     K=20  +0,49% [+0,14%, +0,81%]
#     K=40  +0,50% [+0,26%, +0,72%]
#     K=80  +0,39% [+0,24%, +0,52%]
#
# Na Serie B (559 jogos com arbitro, do FotMob), mesma direcao: K=40 da
# +0,38% [-0,04%, +0,79%] - com menos jogos o intervalo encosta no zero,
# mas confirma o sinal das planilhas.
#
# Pouco, mas o intervalo nao cruza o zero - diferente da primeira medicao
# (README), que usava uma fracao fixa do desvio do juiz e achava peso
# otimo zero. Encolher pela quantidade de jogos dele e o que faz a
# diferenca: juiz com tres jogos quase nao mexe, juiz com cem mexe.
PESO_DO_ARBITRO_EM_JOGOS = 40

# As linhas que as casas costumam oferecer.
LINHAS = {
    "escanteios": (8.5, 9.5, 10.5, 11.5),
    "cartoes": (2.5, 3.5, 4.5),
    "chutes": (21.5, 24.5, 27.5),
    "chutes_no_gol": (6.5, 8.5, 10.5),
    "faltas": (20.5, 23.5, 26.5),
    "defesas": (4.5, 5.5, 6.5),
}

# Onde cada estatistica mora nas linhas da segunda fonte. Chutes e faltas
# vem das planilhas europeias (e do FotMob desde 27/09/2026); chutes no gol
# e defesas, das duas. As defesas das planilhas sao derivadas: chutes no gol
# do adversario menos os gols dele (defesas_derivadas).
COLUNAS = {
    "escanteios": ("escanteios_casa", "escanteios_fora"),
    "cartoes": ("amarelos_casa", "amarelos_fora"),
    "chutes": ("chutes_casa", "chutes_fora"),
    "chutes_no_gol": ("chutes_gol_casa", "chutes_gol_fora"),
    "faltas": ("faltas_casa", "faltas_fora"),
    "defesas": ("defesas_casa", "defesas_fora"),
}


def defesas_derivadas(linha):
    """
    A linha com as defesas de cada goleiro, onde a fonte nao da: os chutes
    no gol do adversario que nao viraram gol. Gol contra e penalti perdido
    para fora desviam um pouco; e a mesma conta que a estatistica faz.
    """
    if linha.get("defesas_casa") is not None:
        return linha
    chutes_fora = linha.get("chutes_gol_fora")
    chutes_casa = linha.get("chutes_gol_casa")
    if chutes_fora is None or chutes_casa is None or linha.get("gols_casa") is None:
        return linha
    return {**linha,
            "defesas_casa": max(chutes_fora - linha["gols_fora"], 0),
            "defesas_fora": max(chutes_casa - linha["gols_casa"], 0)}


def historico_vazio(estatistica, nivel_recente=None):
    """
    O historico sem jogo nenhum, com o ajuste desta estatistica.
    `nivel_recente`: para medir com e sem; None = o que vale (NIVEL_RECENTE).
    """
    return HistoricoDeExtras(
        nivel_recente=(estatistica in NIVEL_RECENTE if nivel_recente is None
                       else nivel_recente),
        encolhimento=opcoes.ENCOLHIMENTO_DOS_EXTRAS,
        separar_mando=False,
        jogos_minimos_do_time=JOGOS_MINIMOS_DO_TIME,
        jogos_minimos_da_liga=JOGOS_MINIMOS_DA_LIGA,
    )


def construir(linhas_do_mercado, estatistica, hoje=None):
    """
    Percorre o historico em ordem e devolve o acumulado ate o ultimo jogo -
    ou ate `hoje`, nas de NIVEL_RECENTE: o nivel de antes de uma pausa do
    campeonato vale menos na volta.

    A ordem importa: o decaimento so funciona com o tempo andando para
    frente, e linha fora de ordem seria envelhecida de menos.
    """
    coluna_casa, coluna_fora = COLUNAS[estatistica]
    historico = historico_vazio(estatistica)
    # Nos cartoes, a ficha de cada arbitro (historico.arbitros) conta so os
    # jogos em que os times ja tinham historico para prever.
    # Quanto a estatistica varia alem do Poisson, medido andando no tempo:
    # soma de (saiu - previsto)^2 e soma do previsto, do jogo e de cada time.
    residuos = {"total": [0.0, 0.0], "time": [0.0, 0.0]}
    for linha in sorted(linhas_do_mercado, key=lambda x: x["data"]):
        linha = defesas_derivadas(linha)
        if linha.get(coluna_casa) is None or linha.get(coluna_fora) is None:
            continue
        historico.avancar_ate(linha["data"])
        juiz = linha.get("arbitro")
        previsto = historico.prever(linha["liga"], linha["casa"], linha["fora"])
        if previsto:
            saiu = (linha[coluna_casa], linha[coluna_fora])
            residuos["total"][0] += (sum(saiu) - sum(previsto)) ** 2
            residuos["total"][1] += sum(previsto)
            for s, prev in zip(saiu, previsto, strict=True):
                residuos["time"][0] += (s - prev) ** 2
                residuos["time"][1] += prev
            historico.anotar_nivel(
                linha["liga"], sum(saiu),
                sum(previsto) / historico.nivel_da_liga(linha["liga"]))
        if estatistica == "cartoes" and juiz and previsto:
            ficha = historico.arbitros.setdefault(juiz, [0.0, 0.0, 0])
            ficha[0] += linha[coluna_casa] + linha[coluna_fora]
            ficha[1] += sum(previsto)
            ficha[2] += 1
        historico.registrar(
            linha["liga"], linha["casa"], linha["fora"],
            linha[coluna_casa], linha[coluna_fora],
        )
    if hoje and historico.nivel_recente:
        historico.avancar_ate(hoje)
    # Variancia / media dos residuos: 1 e Poisson; acima, a conta das linhas
    # usa a binomial negativa (poisson.chance_de_passar_dispersa).
    historico.dispersao = {
        quem: (quadrados / media if media else 1.0)
        for quem, (quadrados, media) in residuos.items()
    }
    return historico


def fator_do_arbitro(ficha, peso=PESO_DO_ARBITRO_EM_JOGOS):
    """
    Quanto multiplicar os cartoes previstos pelo arbitro: o desvio dele,
    encolhido como se tivesse mais `peso` jogos exatamente na media.
    """
    saiu, previsto, jogos = ficha
    if not jogos or previsto <= 0:
        return 1.0
    por_jogo = previsto / jogos
    return (saiu + peso * por_jogo) / (previsto + peso * por_jogo)


def prever_jogo(historicos, liga, casa, fora, arbitro=None):
    """
    Escanteios e cartoes esperados num jogo, e as linhas que isso implica.

    Devolve so as estatisticas que tem historico suficiente. Time recem
    promovido, ou campeonato fora dos que a fonte cobre, sai de fora - e a
    ausencia e a resposta certa, nao um numero inventado.
    """
    saida = {}
    for estatistica, historico in historicos.items():
        previsto = historico.prever(liga, casa, fora)
        if not previsto:
            continue
        media_casa, media_fora = previsto
        juiz = None
        ficha = (getattr(historico, "arbitros", None) or {}).get(arbitro)
        if estatistica == "cartoes" and ficha:
            fator = fator_do_arbitro(ficha)
            media_casa, media_fora = media_casa * fator, media_fora * fator
            juiz = {"nome": arbitro, "fator": fator, "jogos": ficha[2]}
        total = media_casa + media_fora
        dispersao = getattr(historico, "dispersao", None) or {}
        saida[estatistica] = {
            "casa": media_casa,
            "fora": media_fora,
            "total": total,
            "linhas": {
                linha: poisson.chance_de_passar_dispersa(
                    total, linha, dispersao.get("total", 1.0))
                for linha in LINHAS[estatistica]
            },
            "dispersao": dispersao,
        }
        if juiz:
            saida[estatistica]["arbitro"] = juiz
    return saida


# --------------------------------------------------------------------------
# Os mercados de cartoes e escanteios dos bilhetes
# --------------------------------------------------------------------------
#
# Linhas do jogo e de cada time, tiradas das medias de `prever_jogo` pela
# mesma conta de Poisson das linhas acima. Vao para o banco (tabela
# mercados) e sao conferidas pela contagem de cada jogo
# (banco.conferir_extras). Estimativa mais fraca que a de gols: e para os
# bilhetes medirem, nao para confiar de olhos fechados.


def _linhas(familia, total, casa, fora, abaixo=()):
    """
    chave -> (familia, de quem, linha, mais de?) de uma familia: "mais de"
    em cada linha de `total`, `casa` e `fora`, e "no maximo" nas `abaixo`.
    """
    saida = {}
    for quem, linhas in (("total", total), ("casa", casa), ("fora", fora)):
        meio = "" if quem == "total" else f"_{quem}"
        for linha in linhas:
            texto = str(linha).replace(".", "_")
            saida[f"{familia}{meio}_over_{texto}"] = (familia, quem, linha, True)
    for linha in abaixo:
        texto = str(linha).replace(".", "_")
        saida[f"{familia}_under_{texto}"] = (familia, "total", linha, False)
    return saida


# chave -> (familia, de quem: "total", "casa" ou "fora", a linha, mais de?)
MERCADOS_DOS_EXTRAS = {
    **_linhas("cartoes", total=(1.5, 2.5, 3.5, 4.5, 5.5), casa=(0.5, 1.5),
              fora=(0.5, 1.5), abaixo=(3.5, 4.5)),
    **_linhas("escanteios", total=(7.5, 8.5, 9.5, 10.5, 11.5), casa=(3.5, 4.5, 5.5),
              fora=(2.5, 3.5, 4.5), abaixo=(8.5, 9.5, 10.5)),
    **_linhas("chutes", total=(19.5, 22.5, 25.5, 28.5), casa=(10.5, 13.5, 16.5),
              fora=(8.5, 11.5, 14.5), abaixo=(22.5, 25.5)),
    **_linhas("chutes_no_gol", total=(6.5, 8.5, 10.5), casa=(3.5, 4.5, 5.5),
              fora=(2.5, 3.5, 4.5), abaixo=(7.5, 9.5)),
    **_linhas("faltas", total=(19.5, 22.5, 25.5, 28.5), casa=(9.5, 11.5, 13.5),
              fora=(9.5, 11.5, 13.5), abaixo=(22.5, 25.5)),
    **_linhas("defesas", total=(4.5, 5.5, 7.5), casa=(1.5, 2.5, 3.5),
              fora=(1.5, 2.5, 3.5), abaixo=(5.5, 6.5)),
}
_NOMES = {
    "cartoes": ("cartões amarelos", "amarelos"),
    "escanteios": ("escanteios", "escanteios"),
    "chutes": ("chutes", "chutes"),
    "chutes_no_gol": ("chutes no gol", "chutes no gol"),
    "faltas": ("faltas", "faltas"),
    "defesas": ("defesas dos goleiros", "defesas do goleiro"),
}


def _rotulo(chave):
    familia, quem, linha, mais = MERCADOS_DOS_EXTRAS[chave]
    do_jogo, do_time = _NOMES[familia]
    if not mais:
        return f"No máximo {int(linha)} {do_jogo}"
    quantos = int(linha) + 1
    if quem == "total":
        return f"{quantos} ou mais {do_jogo}"
    time = "{casa}" if quem == "casa" else "{fora}"
    if familia == "cartoes":
        return (f"{time} leva cartão amarelo" if quantos == 1
                else f"{time} leva {quantos} ou mais {do_time}")
    if familia == "faltas":
        return f"{time} faz {quantos} ou mais faltas"
    if familia == "defesas":
        return f"Goleiro do {time} faz {quantos} ou mais defesas"
    return f"{time} com {quantos} ou mais {do_time}"


# As familias que as casas so vendem por time: defesas se vendem por
# goleiro, e o total dos dois quase nao existe. Esse total nao entra em
# bilhete nem nos mercados do card (MERCADOS_OFERECIDOS); continua no modelo
# e na conferencia, porque o que ja foi gravado precisa ser conferido ate o
# fim (27/09/2026).
SO_POR_TIME = frozenset({"defesas"})
MERCADOS_OFERECIDOS = {
    chave: linha for chave, linha in MERCADOS_DOS_EXTRAS.items()
    if not (linha[0] in SO_POR_TIME and linha[1] == "total")
}

ROTULOS_DOS_EXTRAS = {chave: _rotulo(chave) for chave in MERCADOS_DOS_EXTRAS}


def chances_dos_extras(extras):
    """chave -> chance, das medias de cartoes e escanteios de um jogo (extras)."""
    saida = {}
    for chave, (familia, quem, linha, mais) in MERCADOS_DOS_EXTRAS.items():
        extra = (extras or {}).get(familia)
        if not extra:
            continue
        dispersao = (extra.get("dispersao") or {}).get(
            "total" if quem == "total" else "time", 1.0)
        passa = poisson.chance_de_passar_dispersa(extra[quem], linha, dispersao)
        saida[chave] = passa if mais else 1 - passa
    return saida


def extra_bateu(chave, contagens):
    """
    True/False, ou None sem a contagem da familia. `contagens`:
    {"cartoes": (casa, fora), "escanteios": (casa, fora)}.
    """
    familia, quem, linha, mais = MERCADOS_DOS_EXTRAS[chave]
    par = contagens.get(familia)
    if par is None or None in par:
        return None
    if par is None:
        return None
    contagem = {"total": par[0] + par[1], "casa": par[0], "fora": par[1]}[quem]
    return contagem > linha if mais else contagem < linha
