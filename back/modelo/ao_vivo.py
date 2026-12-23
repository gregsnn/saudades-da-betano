"""
Com o jogo rolando: o que ainda pode acontecer, dado o minuto e o placar.

A previsao de antes do jogo da os gols esperados de cada lado nos 90
minutos. Com a bola rolando, o que importa e quanto desse total ainda falta
- e o placar de agora, que ja esta garantido. Os gols que faltam seguem o
mesmo Poisson de sempre, com a media encolhida pelo tempo restante; o placar
final e o de agora mais o que sair.

Tres escolhas, cada uma medida nos 5.492 jogos do cache com placar de
intervalo (prevendo o segundo tempo aos 45', com os gols esperados de antes
do jogo calculados so com o que se sabia na vespera):

  * O tempo nao vale igual: 44,5% dos gols sairam no primeiro tempo. Por
    isso o tempo restante e contado em "fatia de gols", nao em minutos -
    o SHARE_HT_PADRAO que o modelo ja usa para os dois tempos.
  * O total de gols esperado e encolhido para a media da liga (k = 0,45),
    como na calibracao dos mercados de gols antes do jogo. Sem encolher, o
    mais de 2.5 ao vivo perdia 0,5% de log loss; encolher tudo (k = 0) perdia
    tambem. 0,45 foi o melhor e bate com o k que a calibracao ja usa. So para
    os gols do calculo do app: os das odds nao encolhem (5.694 jogos no
    intervalo, 23/12/2026: o mais de 2.5 melhora 0,4% sem encolher, nas duas
    metades do periodo).
  * Quem esta vencendo NAO desacelera, no modelo. Testado: o efeito existe,
    mas mudou o 1X2 em 0,2% e nao mexeu nos totais - pouco para o que
    custaria de explicacao.

Os acrescimos contam dentro de cada tempo: o primeiro vale 47 minutos e o
segundo 50, a media dos acrescimos no futebol de hoje.
"""

import math

from modelo import mercado
from modelo import modelo_de_gols as previsao
from modelo.mercados_do_app import DO_1T, DO_JOGO
from nucleo import poisson

FATIA_DO_PRIMEIRO_TEMPO = previsao.SHARE_HT_PADRAO

# Quanto da distancia entre o total do modelo e a media da liga sobrevive.
# Medido no intervalo, ver o comentario do modulo.
ENCOLHIMENTO_DO_TOTAL = 0.45

DURACAO_DO_PRIMEIRO_TEMPO = 47.0
DURACAO_DO_SEGUNDO_TEMPO = 50.0


def ler_minuto(texto):
    """
    O minuto como aparece na tela, em (tempo, minutos jogados nele).

    "45+2" e acrescimo do primeiro tempo, "90+3" do segundo. Um numero
    solto acima de 45 ja e segundo tempo.
    """
    texto = str(texto).strip().replace("'", "")
    base, _, extra = texto.partition("+")
    minuto = float(base)
    acrescimo = float(extra) if extra else 0.0
    if minuto <= 45:
        return 1, minuto + acrescimo
    return 2, minuto - 45 + acrescimo


def fatia_restante(minuto, fatia_do_primeiro=FATIA_DO_PRIMEIRO_TEMPO):
    """
    Que fracao dos gols esperados do jogo ainda falta sair.

    Aos 0', 1. No intervalo, a fatia do segundo tempo (0,56). Depois do
    ultimo acrescimo previsto, sobra um resto minimo - o jogo pode ainda
    nao ter acabado, e zero seria afirmar que acabou.
    """
    tempo, jogados = ler_minuto(minuto)
    fatia_do_segundo = 1 - fatia_do_primeiro
    if tempo == 1:
        falta_no_primeiro = max(
            DURACAO_DO_PRIMEIRO_TEMPO - jogados, 0
        ) / DURACAO_DO_PRIMEIRO_TEMPO
        return fatia_do_primeiro * falta_no_primeiro + fatia_do_segundo
    falta_no_segundo = max(
        DURACAO_DO_SEGUNDO_TEMPO - jogados, 0.5
    ) / DURACAO_DO_SEGUNDO_TEMPO
    return fatia_do_segundo * falta_no_segundo


def media_para_encolher(previsto, medias):
    """
    A media de gols da liga (`medias`: liga -> media), ou None quando a previsao
    saiu das odds, que nao encolhem.
    """
    if previsto.get("versao") == mercado.VERSAO:
        return None
    return medias.get(previsto["liga"])


def lambdas_restantes(lambda_casa, lambda_fora, minuto, media_da_liga=None):
    """
    Os gols que ainda devem sair de cada lado.

    Com a media de gols da liga (casa + fora), o total e encolhido na
    direcao dela antes de cortar pelo tempo; a divisao entre os dois lados
    fica a do modelo.
    """
    total = lambda_casa + lambda_fora
    if media_da_liga and total > 0:
        alvo = media_da_liga + ENCOLHIMENTO_DO_TOTAL * (total - media_da_liga)
        escala = alvo / total
        lambda_casa, lambda_fora = lambda_casa * escala, lambda_fora * escala
    falta = fatia_restante(minuto)
    return lambda_casa * falta, lambda_fora * falta


def probabilidades(lambda_casa, lambda_fora, minuto, gols_casa, gols_fora,
                   media_da_liga=None):
    """
    A chance de cada mercado de placar final, a partir de agora.

    Devolve tambem quantos gols ainda se esperam e quem deve fazer o
    proximo - as duas perguntas que mais se fazem com o jogo rolando.
    """
    resta_casa, resta_fora = lambdas_restantes(
        lambda_casa, lambda_fora, minuto, media_da_liga
    )
    grade = poisson.matriz_de_placares(resta_casa, resta_fora)
    n = len(grade)

    saida = {}
    for chave in DO_JOGO:
        verificar = previsao.VERIFICADORES[chave]
        saida[chave] = sum(
            grade[i][j]
            for i in range(n) for j in range(n)
            if verificar(gols_casa + i, gols_fora + j, None, None)
        )

    resta = resta_casa + resta_fora
    sai_gol = 1 - math.exp(-resta)
    saida["gols_restantes"] = resta
    saida["gols_restantes_casa"] = resta_casa
    saida["gols_restantes_fora"] = resta_fora
    saida["proximo_gol_casa"] = sai_gol * resta_casa / resta if resta else 0.0
    saida["proximo_gol_fora"] = sai_gol * resta_fora / resta if resta else 0.0
    saida["sem_mais_gols"] = 1 - sai_gol
    return saida


def chances_do_primeiro_tempo(lambda_casa, lambda_fora, minuto, gols_casa,
                              gols_fora, media_da_liga=None):
    """
    Com o 1o tempo rolando: a chance de cada mercado dele (DO_1T). O que falta
    sair ate o intervalo e a fatia do 1o tempo cortada pelos minutos que faltam
    nele - a mesma conta de fatia_restante, so que parando no intervalo. {} com
    o 2o tempo ja rolando.
    """
    tempo, jogados = ler_minuto(minuto)
    if tempo != 1:
        return {}
    # Os gols que faltam no jogo inteiro, so para encolher do mesmo jeito.
    casa, fora = lambdas_restantes(lambda_casa, lambda_fora, "0", media_da_liga)
    falta = max(DURACAO_DO_PRIMEIRO_TEMPO - jogados, 0.5) / DURACAO_DO_PRIMEIRO_TEMPO
    fatia = FATIA_DO_PRIMEIRO_TEMPO * falta
    grade = poisson.matriz_de_placares(casa * fatia, fora * fatia)
    saida = dict.fromkeys(DO_1T, 0.0)
    for i, linha in enumerate(grade):
        for j, chance in enumerate(linha):
            placar = (gols_casa + i, gols_fora + j)
            for chave in DO_1T:
                if previsao.VERIFICADORES[chave](*placar, *placar):
                    saida[chave] += chance
    return saida
