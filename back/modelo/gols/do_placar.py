"""
Mais mercados de gol, todos decididos pelo placar final: margem, handicap,
gols de cada time, faixa de total. Saem da mesma tabela de placares do
resto (probabilidades.probabilities), entao nao pedem dado novo nenhum - e
sao conferidos pelo mesmo placar (conferencia.VERIFICADORES).

Existem para os bilhetes nao ficarem presos a "vence / ambas marcam / mais
de 1.5": cada um e uma pergunta diferente sobre o mesmo jogo.

Parte de modelo/modelo_de_gols.py (ver modelo/gols/__init__.py).
"""

# chave -> (nome na tela, condicao sobre o placar final)
MERCADOS_DO_PLACAR = {
    "home_win_by_2": ("{casa} vence por 2 ou mais", lambda gc, gf: gc - gf >= 2),
    "away_win_by_2": ("{fora} vence por 2 ou mais", lambda gc, gf: gf - gc >= 2),
    "home_win_by_1": ("{casa} vence por 1 gol", lambda gc, gf: gc - gf == 1),
    "away_win_by_1": ("{fora} vence por 1 gol", lambda gc, gf: gf - gc == 1),
    "home_not_lose_by_2": ("{casa} não perde por 2 ou mais",
                           lambda gc, gf: gf - gc <= 1),
    "away_not_lose_by_2": ("{fora} não perde por 2 ou mais",
                           lambda gc, gf: gc - gf <= 1),
    # Fora das escolhas (quase nao existe nas casas: elas vendem a margem de
    # um lado); fica para conferir o que ja foi gravado.
    "decided_by_1": ("Qualquer time vence por 1 gol", lambda gc, gf: abs(gc - gf) == 1),
    "home_over_1_5": ("{casa} marca 2 ou mais", lambda gc, _gf: gc >= 2),
    "away_over_1_5": ("{fora} marca 2 ou mais", lambda _gc, gf: gf >= 2),
    "home_over_2_5": ("{casa} marca 3 ou mais", lambda gc, _gf: gc >= 3),
    "away_over_2_5": ("{fora} marca 3 ou mais", lambda _gc, gf: gf >= 3),
    "home_under_1_5": ("{casa} marca no máximo 1", lambda gc, _gf: gc <= 1),
    "away_under_1_5": ("{fora} marca no máximo 1", lambda _gc, gf: gf <= 1),
    "total_2_or_3": ("2 ou 3 gols no jogo", lambda gc, gf: 2 <= gc + gf <= 3),
    "draw_with_goals": ("Empate com gols", lambda gc, gf: gc == gf >= 1),
}

ROTULOS_DO_PLACAR = {chave: nome for chave, (nome, _) in MERCADOS_DO_PLACAR.items()}


def chances(grid):
    """chave -> chance, somando as celulas da tabela de placares."""
    return {
        chave: sum(
            celula
            for gc, linha in enumerate(grid)
            for gf, celula in enumerate(linha)
            if condicao(gc, gf)
        )
        for chave, (_, condicao) in MERCADOS_DO_PLACAR.items()
    }
