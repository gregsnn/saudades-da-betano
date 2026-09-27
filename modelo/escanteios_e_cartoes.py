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
"""

from nucleo import opcoes, poisson
from nucleo.forca_dos_times import HistoricoComPeso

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
}

# Onde cada estatistica mora nas linhas da segunda fonte.
COLUNAS = {
    "escanteios": ("escanteios_casa", "escanteios_fora"),
    "cartoes": ("amarelos_casa", "amarelos_fora"),
}


def construir(linhas_do_mercado, estatistica):
    """
    Percorre o historico em ordem e devolve o acumulado ate o ultimo jogo.

    A ordem importa: o decaimento so funciona com o tempo andando para
    frente, e linha fora de ordem seria envelhecida de menos.
    """
    coluna_casa, coluna_fora = COLUNAS[estatistica]
    historico = HistoricoComPeso(
        encolhimento=opcoes.ENCOLHIMENTO_DOS_EXTRAS,
        separar_mando=False,
        jogos_minimos_do_time=JOGOS_MINIMOS_DO_TIME,
        jogos_minimos_da_liga=JOGOS_MINIMOS_DA_LIGA,
    )
    # Nos cartoes, a ficha de cada arbitro: [saiu, previsto, jogos], so dos
    # jogos em que os times ja tinham historico para prever.
    historico.arbitros = {}
    for linha in sorted(linhas_do_mercado, key=lambda x: x["data"]):
        if linha.get(coluna_casa) is None or linha.get(coluna_fora) is None:
            continue
        historico.avancar_ate(linha["data"])
        juiz = linha.get("arbitro")
        if estatistica == "cartoes" and juiz:
            previsto = historico.prever(linha["liga"], linha["casa"], linha["fora"])
            if previsto:
                ficha = historico.arbitros.setdefault(juiz, [0.0, 0.0, 0])
                ficha[0] += linha[coluna_casa] + linha[coluna_fora]
                ficha[1] += sum(previsto)
                ficha[2] += 1
        historico.registrar(
            linha["liga"], linha["casa"], linha["fora"],
            linha[coluna_casa], linha[coluna_fora],
        )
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
        saida[estatistica] = {
            "casa": media_casa,
            "fora": media_fora,
            "total": total,
            "linhas": {
                linha: poisson.chance_de_passar(total, linha)
                for linha in LINHAS[estatistica]
            },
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
}
_NOMES = {
    "cartoes": ("cartões amarelos", "amarelos"),
    "escanteios": ("escanteios", "escanteios"),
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
    return f"{time} com {quantos} ou mais escanteios"


ROTULOS_DOS_EXTRAS = {chave: _rotulo(chave) for chave in MERCADOS_DOS_EXTRAS}
ROTULOS_DE_CARTOES = ROTULOS_DOS_EXTRAS  # nome antigo


def chances_dos_extras(extras):
    """chave -> chance, das medias de cartoes e escanteios de um jogo (extras)."""
    saida = {}
    for chave, (familia, quem, linha, mais) in MERCADOS_DOS_EXTRAS.items():
        extra = (extras or {}).get(familia)
        if not extra:
            continue
        passa = poisson.chance_de_passar(extra[quem], linha)
        saida[chave] = passa if mais else 1 - passa
    return saida


def extra_bateu(chave, contagens):
    """
    True/False, ou None sem a contagem da familia. `contagens`:
    {"cartoes": (casa, fora), "escanteios": (casa, fora)}.
    """
    familia, quem, linha, mais = MERCADOS_DOS_EXTRAS[chave]
    par = contagens.get(familia)
    if par is None:
        return None
    contagem = {"total": par[0] + par[1], "casa": par[0], "fora": par[1]}[quem]
    return contagem > linha if mais else contagem < linha
