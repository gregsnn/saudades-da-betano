"""
A distribuicao de Poisson e o que se pergunta a ela.

Dois numeros descrevem um jogo neste projeto: quantos gols cada lado deve
fazer. Poisson transforma esses dois numeros na chance de cada placar, e da
matriz de placares sai todo o resto - quem ganha, quantos gols saem, se os
dois marcam.

Vale para escanteio e cartao do mesmo jeito que vale para gol: e contagem de
evento raro que acontece ao longo do jogo. Por isso este modulo nao fala em
"gol" em lugar nenhum.

Antes de existir, esta conta estava escrita duas vezes, em dois arquivos,
com teto diferente e uma delas sem normalizar.
"""

import math

# Ate quanto vai a matriz de placares. Doze e folgado: a chance de um time
# fazer treze e da ordem de 10^-9, e o teto so precisa ser alto o bastante
# para a sobra descartada nao distorcer a normalizacao.
TETO_PADRAO = 12


def probabilidade_de(media, quantidade):
    """Chance de sair exatamente essa quantidade, dada a media esperada."""
    return math.exp(-media) * media**quantidade / math.factorial(quantidade)


def distribuicao(media, teto=TETO_PADRAO):
    """A chance de 0, 1, 2 ... ate o teto, em lista."""
    saida, termo = [], math.exp(-media)
    for k in range(teto + 1):
        saida.append(termo)
        # Cada termo sai do anterior: evita calcular fatorial de novo a cada
        # passo, o que importa quando isto roda milhares de vezes no backtest.
        termo *= media / (k + 1)
    return saida


def matriz_de_placares(media_casa, media_fora, teto=TETO_PADRAO):
    """
    A chance de cada placar possivel, ja normalizada.

    Normalizar e obrigatorio porque a matriz e truncada. Sem isso, as
    probabilidades fecham em 99,9% e o 1x2 nao soma 1 - o que parece
    arredondamento e vira erro visivel nas combinadas.
    """
    casa = distribuicao(media_casa, teto)
    fora = distribuicao(media_fora, teto)
    grade = [[c * f for f in fora] for c in casa]

    total = sum(sum(linha) for linha in grade)
    return [[celula / total for celula in linha] for linha in grade]


def chance_de_passar(media_total, linha):
    """
    Chance do total ficar acima da linha - o "mais de 2,5" das casas.

    A linha vem quebrada (2,5, 9,5) justamente para nao haver empate: o
    total e inteiro, entao ou passa ou nao passa.
    """
    acumulado = 0.0
    for quantidade, chance in enumerate(distribuicao(media_total, teto=40)):
        if quantidade > linha:
            break
        acumulado += chance
    return 1 - acumulado


def chance_de_pelo_menos_um(media):
    """Chance de acontecer ao menos uma vez. O complemento de nenhuma."""
    return 1 - math.exp(-media)


def chance_de_passar_dispersa(media, linha, dispersao=1.0):
    """
    Chance do total ficar acima da linha quando ele varia MAIS que um
    Poisson: variancia = media x `dispersao`. Chutes e faltas sao assim - a
    variancia dos chutes e 1,6 vez a media -, e a conta de Poisson daria
    linhas confiantes demais. Com dispersao ate 1,05 fica o Poisson
    (chance_de_passar); acima, a binomial negativa com essa variancia.
    """
    if dispersao <= 1.05 or media <= 0:
        return chance_de_passar(media, linha)
    r = media / (dispersao - 1)
    p = 1 / dispersao
    termo = p ** r  # P(0)
    acumulado = 0.0
    quantidade = 0
    while quantidade <= linha:
        acumulado += termo
        termo *= (quantidade + r) / (quantidade + 1) * (1 - p)
        quantidade += 1
    return max(0.0, 1 - acumulado)
