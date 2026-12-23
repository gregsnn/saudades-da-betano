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
from nucleo import poisson

FATIA_DO_PRIMEIRO_TEMPO = previsao.SHARE_HT_PADRAO

# Quanto da distancia entre o total do modelo e a media da liga sobrevive.
# Medido no intervalo, ver o comentario do modulo.
ENCOLHIMENTO_DO_TOTAL = 0.45

DURACAO_DO_PRIMEIRO_TEMPO = 47.0
DURACAO_DO_SEGUNDO_TEMPO = 50.0

# O que ainda se pode perguntar com o jogo rolando: so mercados de placar
# final. Os de primeiro/segundo tempo dependem de um corte que o minuto
# sozinho nao da.
MERCADOS_AO_VIVO = [
    ("Total de Gols", "Mais de 0.5 gols", "over_0_5"),
    ("Total de Gols", "Mais de 1.5 gols", "over_1_5"),
    ("Total de Gols", "Mais de 2.5 gols", "over_2_5"),
    ("Total de Gols", "Mais de 3.5 gols", "over_3_5"),
    ("Total de Gols", "Mais de 4.5 gols", "over_4_5"),
    ("Total de Gols", "Menos de 1.5 gols", "under_1_5"),
    ("Total de Gols", "Menos de 2.5 gols", "under_2_5"),
    ("Total de Gols", "Menos de 3.5 gols", "under_3_5"),
    ("Quem marca", "Ambas equipes marcam", "btts"),
    ("Quem marca", "{casa} marca pelo menos 1 gol", "home_scores"),
    ("Quem marca", "{fora} marca pelo menos 1 gol", "away_scores"),
    ("Resultado Final", "{casa} vence", "home_win"),
    ("Resultado Final", "Empate", "draw"),
    ("Resultado Final", "{fora} vence", "away_win"),
    ("Chance Dupla", "{casa} ou Empate", "home_or_draw"),
    ("Chance Dupla", "{casa} ou {fora}", "no_draw"),
    ("Chance Dupla", "{fora} ou Empate", "draw_or_away"),
]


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
    for _, _, chave in MERCADOS_AO_VIVO:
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
    Com o 1o tempo rolando: a chance de cada mercado de gols do 1o tempo
    (ht_over_0_5, ht_over_1_5, ht_under_0_5). O que falta sair ate o
    intervalo e a fatia do 1o tempo cortada pelos minutos que faltam nele -
    a mesma conta de fatia_restante, so que parando no intervalo. {} com o
    2o tempo ja rolando.
    """
    tempo, jogados = ler_minuto(minuto)
    if tempo != 1:
        return {}
    total = lambda_casa + lambda_fora
    if media_da_liga and total > 0:
        total = media_da_liga + ENCOLHIMENTO_DO_TOTAL * (total - media_da_liga)
    falta = max(DURACAO_DO_PRIMEIRO_TEMPO - jogados, 0.5) / DURACAO_DO_PRIMEIRO_TEMPO
    resta = total * FATIA_DO_PRIMEIRO_TEMPO * falta
    nenhum = math.exp(-resta)
    um_ou_menos = nenhum * (1 + resta)
    ja = gols_casa + gols_fora
    return {
        "ht_over_0_5": 1.0 if ja >= 1 else 1 - nenhum,
        "ht_over_1_5": 1.0 if ja >= 2 else (1 - nenhum if ja == 1 else 1 - um_ou_menos),
        "ht_under_0_5": nenhum if ja == 0 else 0.0,
    }


# --------------------------------------------------------------------------
# Cartoes, escanteios, chutes, faltas e defesas com o jogo rolando
# --------------------------------------------------------------------------

# O jogo tem uns 95 minutos com os acrescimos; o que falta sai desta conta.
MINUTOS_DO_JOGO = 95


def chances_dos_extras(medias, minuto, contagens):
    """
    A chance de cada linha de escanteios_e_cartoes.MERCADOS_DOS_EXTRAS no fim
    do jogo, a partir de agora: o que ja saiu (`contagens`: familia -> (casa,
    fora)) mais o que ainda deve sair - a media de antes do jogo (`medias`:
    familia -> [casa, fora, dispersao]) cortada pelo tempo que falta, com a
    mesma dispersao medida (binomial negativa). "Mais de" que ja passou e
    certeza; "no maximo" que ja estourou, impossivel.
    """
    from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS

    falta = max(MINUTOS_DO_JOGO - minuto, 0) / MINUTOS_DO_JOGO
    saida = {}
    for chave, (familia, quem, linha, mais) in MERCADOS_DOS_EXTRAS.items():
        if familia not in medias or familia not in contagens:
            continue
        casa, fora, dispersao = medias[familia]
        ja = contagens[familia]
        media = {"total": casa + fora, "casa": casa, "fora": fora}[quem] * falta
        agora = {"total": ja[0] + ja[1], "casa": ja[0], "fora": ja[1]}[quem]
        if agora > linha:
            passa = 1.0
        else:
            passa = poisson.chance_de_passar_dispersa(media, linha - agora, dispersao)
        saida[chave] = passa if mais else 1 - passa
    return saida



def contagens(detalhe):
    """
    familia -> (casa, fora) do que ja saiu, do detalhe da BSD
    (fonte_bsd.ao_vivo). Amarelos pelos lances, como a conferencia.
    """
    numeros = detalhe.get("estatisticas") or {}
    contagens = {
        familia: tuple(numeros[familia])
        for familia in ("escanteios", "chutes", "chutes_no_gol", "faltas", "defesas")
        if numeros.get(familia)
    }
    lances = detalhe.get("lances")
    if lances is not None:
        contagens["cartoes"] = tuple(
            sum(x["tipo"] == "amarelo" and x["lado"] == lado for x in lances)
            for lado in ("casa", "fora")
        )
    return contagens
