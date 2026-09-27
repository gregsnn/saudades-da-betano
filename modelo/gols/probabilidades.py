"""
Do par de gols esperados para a chance de cada placar e de cada mercado.

Parte de modelo/modelo_de_gols.py (ver modelo/gols/__init__.py).
"""

import math

from modelo.gols import do_placar
from nucleo import poisson

# Ate quantos gols por time a matriz de placares vai.
MAX_GOALS = poisson.TETO_PADRAO


def _num(value, default=None):
    """None e NaN viram o padrao: a planilha tem buracos onde faltou jogo."""
    if value is None:
        return default
    try:
        if math.isnan(value):
            return default
    except TypeError:
        return default
    return value


def sample_size(time, prefixo):
    """
    Quantos jogos sustentam o numero, ja descontada a idade deles.

    Com varias temporadas na base, a contagem crua engana: 19 jogos do ano
    passado nao valem 19 jogos deste ano. games_eff e a soma dos pesos.
    """
    efetiva = _num(time.get(f"{prefixo}_games_eff"))
    if efetiva is not None:
        return efetiva
    return _num(time.get(f"{prefixo}_games"), 0) or 0


def probabilities(lambda_home, lambda_away, max_goals=MAX_GOALS):
    """Tudo o que se pode perguntar sobre o jogo, a partir dos dois lambdas."""
    grid = poisson.matriz_de_placares(lambda_home, lambda_away, max_goals)
    n = len(grid)

    home_win = sum(grid[i][j] for i in range(n) for j in range(n) if i > j)
    draw = sum(grid[i][i] for i in range(n))
    away_win = sum(grid[i][j] for i in range(n) for j in range(n) if i < j)

    def over(line):
        """P(total de gols acima da linha). over(2.5) = 3 gols ou mais."""
        limite = math.floor(line)
        under = sum(
            grid[i][j] for i in range(n) for j in range(n) if i + j <= limite
        )
        return 1 - under

    # Marcar pelo menos um gol e o complemento de nao marcar nenhum.
    home_scores = 1 - math.exp(-lambda_home)
    away_scores = 1 - math.exp(-lambda_away)

    placares = sorted(
        (
            (grid[i][j], i, j)
            for i in range(min(n, 6))
            for j in range(min(n, 6))
        ),
        reverse=True,
    )[:3]

    btts = home_scores * away_scores

    return {
        "lambda_home": lambda_home,
        "lambda_away": lambda_away,
        "expected_total": lambda_home + lambda_away,
        "home_win": home_win,
        "draw": draw,
        "away_win": away_win,
        # Dupla chance: onde moram as probabilidades altas do 1X2.
        "home_or_draw": home_win + draw,
        "no_draw": home_win + away_win,
        "draw_or_away": draw + away_win,
        "over_0_5": over(0.5),
        "over_1_5": over(1.5),
        "over_2_5": over(2.5),
        "over_3_5": over(3.5),
        "over_4_5": over(4.5),
        "under_1_5": 1 - over(1.5),
        "under_2_5": 1 - over(2.5),
        "under_3_5": 1 - over(3.5),
        "under_4_5": 1 - over(4.5),
        "btts": btts,
        "btts_nao": 1 - btts,
        "home_scores": home_scores,
        "away_scores": away_scores,
        # Nao sofrer gol e o adversario marcar zero.
        "home_clean_sheet": math.exp(-lambda_away),
        "away_clean_sheet": math.exp(-lambda_home),
        # Margem, handicap, gols de cada time (modelo/gols/do_placar.py).
        **do_placar.chances(grid),
        "top_scores": [
            {"home": i, "away": j, "p": p} for p, i, j in placares
        ],
    }
