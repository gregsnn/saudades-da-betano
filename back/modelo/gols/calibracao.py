"""
Calibracao: o encolhimento de cada mercado para a taxa do campeonato.

Parte de modelo/modelo_de_gols.py (ver modelo/gols/__init__.py).
"""

import math

# --------------------------------------------------------------------------
# Calibracao: o modelo tem mais conviccao do que merece em alguns mercados
# --------------------------------------------------------------------------

# O k e quanto da conviccao do modelo sobrevive:
#
#     p_final = media_da_liga + k * (p_modelo - media_da_liga)
#
# Ate a v9 os mercados de gols ficavam com k perto de 0,4: a SOMA dos dois
# ataques exagerava. Desde a v10 o proprio modelo encolhe a soma
# (modelo_de_gols.na_liga), e encolher de novo aqui so piora: com k = 1 o log
# loss e melhor que com os k antigos em todas as linhas de gols e em quem
# marca (ferramentas/backtest_na_liga.py, escolhido ate 06/2025, conferido
# nos 8.633 jogos seguintes; nas copas europeias tambem, em 511 jogos).
# Ambas marcam segue exagerado. Os k = 1 ficam na lista porque e dela que a
# recalibracao automatica parte (modelo.recalibracao). O 1X2 nao se encolhe:
# mexer num dos tres sozinho faz a soma passar de 100%.
CALIBRACAO = {
    **dict.fromkeys((
        "over_0_5", "over_1_5", "over_2_5", "over_3_5", "over_4_5",
        "under_1_5", "under_2_5", "under_3_5", "under_4_5",
        "home_scores", "away_scores", "home_clean_sheet", "away_clean_sheet",
        "home_win", "draw", "away_win",
        "home_or_draw", "no_draw", "draw_or_away",
    ), 1.0),
    "btts": 0.35,
    "btts_nao": 0.35,
}


def calibrar(chave, prob, base, fator=1.0):
    """
    Encolhe a conviccao do modelo na direcao da media da liga. `fator`
    multiplica o k medido no backtest - e o que a recalibracao automatica
    (modelo.recalibracao) muda quando as previsoes conferidas pedem.
    """
    k = CALIBRACAO.get(chave)
    if k is None or base is None or prob is None:
        return prob
    return min(max(base + k * fator * (prob - base), 0.0), 1.0)


def deslocar(prob, quanto):
    """
    A chance com `quanto` somado ao logit: o erro de nivel que a recalibracao
    automatica (modelo.recalibracao) achou. 0 e 1 ficam como estao.
    """
    if not quanto or not 0 < prob < 1:
        return prob
    chances = prob / (1 - prob) * math.exp(quanto)
    return chances / (1 + chances)


def aplicar_calibracao(probs, base, ajuste=None):
    """
    Versao calibrada de cada mercado: encolhido para a referencia da liga,
    quando ha, e com o nivel corrigido. `ajuste`: {"fatores", "deslocamentos"}
    da recalibracao automatica.
    """
    base = base or {}
    fatores = (ajuste or {}).get("fatores") or {}
    deslocamentos = (ajuste or {}).get("deslocamentos") or {}
    return {
        chave: (
            deslocar(calibrar(chave, valor, base.get(chave), fatores.get(chave, 1.0)),
                     deslocamentos.get(chave))
            if chave in CALIBRACAO and isinstance(valor, float)
            else valor
        )
        for chave, valor in probs.items()
    }
