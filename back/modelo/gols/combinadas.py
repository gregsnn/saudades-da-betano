"""
Combinadas: duas coisas ao mesmo tempo, somadas na matriz de placares.

Parte de modelo/modelo_de_gols.py (ver modelo/gols/__init__.py).
"""

# --------------------------------------------------------------------------
# Combinadas: a matriz de placares sabe o que a multiplicacao nao sabe
# --------------------------------------------------------------------------

# (rotulo, condicao sobre o placar). A mesma condicao serve para somar celulas
# da matriz e para contar jogos reais da liga, entao previsao e referencia
# falam exatamente da mesma coisa.
# Mesmo ajuste de vocabulario da lista ENTRADAS: "mais de X.5 gols", nao
# "saem X gols ou mais" - para bater com o que aparece na Betano.
COMBINADAS = [
    ("Mais de 1.5 gols e ambas equipes marcam",
     lambda i, j: i + j >= 2 and i >= 1 and j >= 1),
    ("Mais de 2.5 gols e ambas equipes marcam",
     lambda i, j: i + j >= 3 and i >= 1 and j >= 1),
    ("Menos de 3.5 gols e ambas equipes marcam",
     lambda i, j: i + j <= 3 and i >= 1 and j >= 1),
    ("{casa} vence e mais de 1.5 gols",
     lambda i, j: i > j and i + j >= 2),
    ("{casa} vence e mais de 2.5 gols",
     lambda i, j: i > j and i + j >= 3),
    ("{fora} vence e mais de 2.5 gols",
     lambda i, j: i < j and i + j >= 3),
    ("{casa} vence sem levar gol", lambda i, j: i > j and j == 0),
    ("{fora} vence sem levar gol", lambda i, j: i < j and i == 0),
    ("{casa} não perde e mais de 1.5 gols",
     lambda i, j: i >= j and i + j >= 2),
    ("{casa} não perde e menos de 3.5 gols",
     lambda i, j: i >= j and i + j <= 3),
]


def combined_probabilities(grid):
    """P(A e B) somando as celulas certas, em vez de multiplicar P(A)xP(B)."""
    n = len(grid)
    return {
        rotulo: sum(
            grid[i][j] for i in range(n) for j in range(n) if condicao(i, j)
        )
        for rotulo, condicao in COMBINADAS
    }


def combined_baselines(fixture_rows):
    """A mesma pergunta feita aos jogos que ja aconteceram, liga a liga."""
    por_liga: dict = {}
    for f in fixture_rows:
        gc, gf = f.get("home_goals"), f.get("away_goals")
        if gc is None or gf is None:
            continue
        por_liga.setdefault(f["league"], []).append((gc, gf, f.get("weight", 1.0)))

    saida = {}
    for liga, jogos in por_liga.items():
        total = sum(p for _, _, p in jogos) or 1.0
        saida[liga] = {
            rotulo: sum(p for gc, gf, p in jogos if condicao(gc, gf)) / total
            for rotulo, condicao in COMBINADAS
        }
    return saida
