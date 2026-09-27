"""
Os dois tempos: quanto dos gols esperados cai em cada metade.

Parte de modelo/modelo_de_gols.py (ver modelo/gols/__init__.py).
"""

import math

from modelo.gols.probabilidades import _num, sample_size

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
    """Mercados de tempo, a partir dos gols esperados de cada metade."""
    primeiro = ht_home + ht_away
    segundo = max((lambda_home + lambda_away) - primeiro, 0.01)

    sem_gol_1t = math.exp(-primeiro)
    sem_gol_2t = math.exp(-segundo)

    return {
        "ht_expected": primeiro,
        "sh_expected": segundo,
        "ht_over_0_5": 1 - sem_gol_1t,
        "ht_over_1_5": 1 - sem_gol_1t * (1 + primeiro),
        "ht_under_0_5": sem_gol_1t,
        "sh_over_0_5": 1 - sem_gol_2t,
        "sh_over_1_5": 1 - sem_gol_2t * (1 + segundo),
        # Os dois tempos sao tratados como independentes. Ha uma correlacao
        # pequena na vida real (jogo aberto costuma seguir aberto), entao
        # este numero tende a ficar um tico abaixo do verdadeiro.
        "gol_nos_dois_tempos": (1 - sem_gol_1t) * (1 - sem_gol_2t),
    }
