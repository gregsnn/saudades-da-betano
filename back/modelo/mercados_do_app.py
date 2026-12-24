"""
Os quatro mercados do app (decisao do dono, 23/12/2026: nos outros a casa dele
paga mal): total de gols e vitoria, no jogo e no 1o tempo. E o que os bilhetes
apostam e o que as telas mostram.

Os outros seguem calculados, guardados e conferidos no banco: os bilhetes ja
montados precisam deles, e a medida nao se refaz depois.
"""

TOTAL_DE_GOLS = (
    "over_0_5", "over_1_5", "over_2_5", "over_3_5", "over_4_5",
    "under_1_5", "under_2_5", "under_3_5", "under_4_5",
)
VITORIA = ("home_win", "away_win")
GOLS_NO_1T = ("ht_over_0_5", "ht_over_1_5", "ht_under_0_5", "ht_under_1_5")
VITORIA_NO_1T = ("ht_home_win", "ht_away_win")

# Os bilhetes apostam em vitoria, nunca no empate; a tela mostra o empate junto
# das vitorias, porque sem ele as chances nao fecham 100%.
DE_BILHETE = TOTAL_DE_GOLS + VITORIA + GOLS_NO_1T + VITORIA_NO_1T
DO_JOGO = (*TOTAL_DE_GOLS, "home_win", "draw", "away_win")
DO_1T = (*GOLS_NO_1T, "ht_home_win", "ht_draw", "ht_away_win")
DA_TELA = DO_JOGO + DO_1T

# Todo bilhete novo e uma multipla de pelo menos 3 jogos (decisao do dono em
# 23/12/2026: com menos que isso a casa paga pouco).
MINIMO_DE_JOGOS = 3
