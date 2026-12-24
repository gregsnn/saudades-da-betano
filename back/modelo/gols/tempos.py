"""
Os dois tempos: quanto dos gols esperados cai em cada metade.

Parte de modelo/modelo_de_gols.py (ver modelo/gols/__init__.py).
"""

import math

from modelo.gols.probabilidades import _num, sample_size
from nucleo import poisson

# --------------------------------------------------------------------------
# Os dois tempos
# --------------------------------------------------------------------------

# Fatia dos gols que costuma sair antes do intervalo. E notavelmente estavel
# entre ligas e temporadas: por volta de 43%, com o segundo tempo ficando com
# o resto. Serve de ancora quando o time tem poucos gols na amostra.
SHARE_HT_PADRAO = 0.44

# Quantos gols de "amostra ficticia" na media puxam a fatia de um time. Com 10
# gols marcados, a fatia propria do time ainda e quase ruido.
SHARE_K = 25.0


def _share(valor, gols, padrao=SHARE_HT_PADRAO, k=SHARE_K):
    """Fatia do time puxada para o padrao enquanto ele tem poucos gols."""
    valor = _num(valor)
    gols = _num(gols, 0) or 0
    if valor is None:
        return padrao
    return (gols * valor + k * padrao) / (gols + k)


def half_time_lambdas(lambda_home, lambda_away, home, away, prefixo=("home", "away")):
    """
    Divide os gols esperados entre primeiro e segundo tempo.

    Quem ataca tem um ritmo (marca cedo ou cresce depois) e quem defende
    tambem (segura o comeco ou cansa no fim). A fatia usada e a media das
    duas, cada uma ja puxada para o padrao da liga conforme a amostra.
    """
    casa, fora = prefixo
    # Gols observados = media por jogo x amostra. Quanto mais gols, mais a
    # fatia propria do time vale, e menos o padrao da liga puxa.
    gols_casa = (
        _num(home.get(f"{casa}_gf_per_game"), 0) or 0
    ) * sample_size(home, casa)
    gols_fora = (
        _num(away.get(f"{fora}_gf_per_game"), 0) or 0
    ) * sample_size(away, fora)

    ataque_casa = _share(home.get("gf_share_ht"), gols_casa)
    defesa_fora = _share(away.get("ga_share_ht"), gols_fora)
    ataque_fora = _share(away.get("gf_share_ht"), gols_fora)
    defesa_casa = _share(home.get("ga_share_ht"), gols_casa)

    fatia_casa = (ataque_casa + defesa_fora) / 2
    fatia_fora = (ataque_fora + defesa_casa) / 2

    return lambda_home * fatia_casa, lambda_away * fatia_fora


def half_time_probabilities(lambda_home, lambda_away, ht_home, ht_away):
    """
    Mercados de tempo, a partir dos gols esperados de cada metade.

    Quem vence o 1o tempo (desde 23/12/2026) sai da tabela de placares dele. A
    BSD nao da odd do 1o tempo, entao a medida foi com os gols das odds do jogo,
    em 4.500 jogos que nao escolheram nada: log loss 1,044 contra 1,089 da taxa
    fixa; empate previsto 40,0% e saiu 39,0%, mandante 33,7% e 34,4%. Mudar a
    fatia ou empurrar o empate nao melhorou mais que o erro da medida.
    """
    primeiro = ht_home + ht_away
    segundo = max((lambda_home + lambda_away) - primeiro, 0.01)

    placares = poisson.matriz_de_placares(ht_home, ht_away)
    n = len(placares)
    sem_gol_1t = math.exp(-primeiro)
    sem_gol_2t = math.exp(-segundo)

    return {
        "ht_expected": primeiro,
        "sh_expected": segundo,
        "ht_over_0_5": 1 - sem_gol_1t,
        "ht_over_1_5": 1 - sem_gol_1t * (1 + primeiro),
        "ht_under_0_5": sem_gol_1t,
        "ht_under_1_5": sem_gol_1t * (1 + primeiro),
        "ht_home_win": sum(placares[i][j] for i in range(n) for j in range(i)),
        "ht_draw": sum(placares[i][i] for i in range(n)),
        "ht_away_win": sum(placares[i][j] for j in range(n) for i in range(j)),
        "sh_over_0_5": 1 - sem_gol_2t,
        "sh_over_1_5": 1 - sem_gol_2t * (1 + segundo),
        # Os dois tempos sao tratados como independentes. Ha uma correlacao
        # pequena na vida real (jogo aberto costuma seguir aberto), entao
        # este numero tende a ficar um tico abaixo do verdadeiro.
        "gol_nos_dois_tempos": (1 - sem_gol_1t) * (1 - sem_gol_2t),
    }


# Ate quantos gols de cada time em cada tempo a conta junta olha: passar disso
# e coisa de 1 jogo em 100 mil.
TETO_POR_TEMPO = 8


def _gols_do_primeiro_tempo(jogo):
    """
    (casa, visitante): os gols esperados de cada um no 1o tempo. O jogo
    previsto guarda o total deles e a chance de cada um vencer o 1o tempo; a
    divisao sai dai, por aproximacao (quanto mais do total e da casa, mais ela
    vence).
    """
    total = jogo["ht_expected"]
    menos, mais = 0.0, total
    for _ in range(20):
        casa = (menos + mais) / 2
        placares = poisson.matriz_de_placares(casa, total - casa, TETO_POR_TEMPO)
        vence = sum(p for c, linha in enumerate(placares) for p in linha[:c])
        if vence < jogo["ht_home_win"]:
            menos = casa
        else:
            mais = casa
    return casa, total - casa


def chance_com_os_dois_tempos(jogo, condicoes):
    """
    A chance de todas as `condicoes` (gc, gf, gc_1t, gf_1t) baterem juntas:
    soma todo placar do intervalo com todo placar do 2o tempo. E o que deixa
    juntar um palpite do 1o tempo com um do jogo todo, que andam juntos (quem
    sai na frente no intervalo quase sempre vence).
    """
    casa_1t, fora_1t = _gols_do_primeiro_tempo(jogo)
    primeiro = poisson.matriz_de_placares(casa_1t, fora_1t, TETO_POR_TEMPO)
    segundo = poisson.matriz_de_placares(max(jogo["lambda_home"] - casa_1t, 0.01),
                                         max(jogo["lambda_away"] - fora_1t, 0.01),
                                         TETO_POR_TEMPO)
    return sum(
        p1 * p2
        for c1, linha1 in enumerate(primeiro) for f1, p1 in enumerate(linha1)
        for c2, linha2 in enumerate(segundo) for f2, p2 in enumerate(linha2)
        if all(bate(c1 + c2, f1 + f2, c1, f1) for bate in condicoes)
    )
