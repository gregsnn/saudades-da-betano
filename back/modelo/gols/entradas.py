"""
Os mercados de cada jogo numa lista so: nome, familia e chance.

Parte de modelo/modelo_de_gols.py (ver modelo/gols/__init__.py).
"""

# --------------------------------------------------------------------------
# Entradas: todos os mercados de todos os jogos, em uma lista so
# --------------------------------------------------------------------------

# (grupo, frase, chave). {casa} e {fora} viram o nome do time.
#
# A frase usa o mesmo vocabulario da Betano - "Mais de 2.5 gols", "Criciuma
# ou Operario-PR" -, de proposito. Ate a versao anterior deste arquivo
# escrevia "saem 3 gols ou mais" achando isso mais natural; a pessoa que usa
# o projeto apontou o problema real: se o objetivo e montar a aposta aqui e
# replicar ela na casa, a frase precisa ser a MESMA que aparece na tela de
# la, nao uma traducao livre dela. Duas pessoas que conhecem apostas jogam
# fora tempo tentando decidir se "sai pelo menos 1 gol" e "mais de 0.5" sao
# a mesma coisa - e sao, mas a pessoa nao deveria precisar descobrir isso.
#
# Os nomes dos grupos tambem seguem a Betano onde ela separa: "Resultado
# Final" (1x2) e "Chance Dupla" (as combinacoes de dois) sao duas secoes
# distintas la, entao viram duas familias aqui - nao uma "Quem ganha" so.
ENTRADAS = [
    ("Total de Gols", "Mais de 0.5 gols", "over_0_5"),
    ("Total de Gols", "Mais de 1.5 gols", "over_1_5"),
    ("Total de Gols", "Mais de 2.5 gols", "over_2_5"),
    ("Total de Gols", "Mais de 3.5 gols", "over_3_5"),
    ("Total de Gols", "Mais de 4.5 gols", "over_4_5"),
    ("Total de Gols", "Menos de 1.5 gols", "under_1_5"),
    ("Total de Gols", "Menos de 2.5 gols", "under_2_5"),
    ("Total de Gols", "Menos de 3.5 gols", "under_3_5"),
    ("Total de Gols", "Menos de 4.5 gols", "under_4_5"),
    ("Quem marca", "Ambas equipes marcam", "btts"),
    ("Quem marca", "Ambas equipes marcam: não", "btts_nao"),
    ("Quem marca", "{casa} marca pelo menos 1 gol", "home_scores"),
    ("Quem marca", "{fora} marca pelo menos 1 gol", "away_scores"),
    ("Quem marca", "{casa} não leva gol", "home_clean_sheet"),
    ("Quem marca", "{fora} não leva gol", "away_clean_sheet"),
    ("Resultado Final", "{casa} vence", "home_win"),
    ("Resultado Final", "Empate", "draw"),
    ("Resultado Final", "{fora} vence", "away_win"),
    ("Chance Dupla", "{casa} ou Empate", "home_or_draw"),
    ("Chance Dupla", "{casa} ou {fora}", "no_draw"),
    ("Chance Dupla", "{fora} ou Empate", "draw_or_away"),
    ("Total de Gols - 1º Tempo", "Mais de 0.5 gols no 1º tempo",
     "ht_over_0_5"),
    ("Total de Gols - 1º Tempo", "Mais de 1.5 gols no 1º tempo",
     "ht_over_1_5"),
    ("Total de Gols - 1º Tempo", "Menos de 0.5 gols no 1º tempo",
     "ht_under_0_5"),
    ("Total de Gols - 1º Tempo", "Menos de 1.5 gols no 1º tempo",
     "ht_under_1_5"),
    ("Resultado Final - 1º Tempo", "{casa} vence o 1º tempo", "ht_home_win"),
    ("Resultado Final - 1º Tempo", "Empate no 1º tempo", "ht_draw"),
    ("Resultado Final - 1º Tempo", "{fora} vence o 1º tempo", "ht_away_win"),
    ("Total de Gols - 2º Tempo", "Mais de 0.5 gols no 2º tempo",
     "sh_over_0_5"),
    ("Total de Gols - 2º Tempo", "Mais de 1.5 gols no 2º tempo",
     "sh_over_1_5"),
    # Sem equivalente direto confirmado na Betano - fica em Combinadas por
    # ser, de fato, duas condicoes ao mesmo tempo (gol no 1º E no 2º tempo).
    ("Combinadas", "Sai gol nos dois tempos", "gol_nos_dois_tempos"),
]
