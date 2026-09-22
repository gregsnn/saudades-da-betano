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
    for linha in sorted(linhas_do_mercado, key=lambda x: x["data"]):
        if linha.get(coluna_casa) is None or linha.get(coluna_fora) is None:
            continue
        historico.avancar_ate(linha["data"])
        historico.registrar(
            linha["liga"], linha["casa"], linha["fora"],
            linha[coluna_casa], linha[coluna_fora],
        )
    return historico


def prever_jogo(historicos, liga, casa, fora):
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
    return saida
