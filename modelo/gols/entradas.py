"""
Os mercados de cada jogo numa lista so: nome, familia e chance.

Parte de modelo/modelo_de_gols.py (ver modelo/gols/__init__.py).
"""

from nucleo import opcoes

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
    ("Quem marca", "Pelo menos um time fica sem marcar", "btts_nao"),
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
    ("Total de Gols - 2º Tempo", "Mais de 0.5 gols no 2º tempo",
     "sh_over_0_5"),
    ("Total de Gols - 2º Tempo", "Mais de 1.5 gols no 2º tempo",
     "sh_over_1_5"),
    # Sem equivalente direto confirmado na Betano - fica em Combinadas por
    # ser, de fato, duas condicoes ao mesmo tempo (gol no 1º E no 2º tempo).
    ("Combinadas", "Sai gol nos dois tempos", "gol_nos_dois_tempos"),
]

# Abaixo disso a entrada nao interessa para quem procura o que costuma bater.
ENTRY_MIN_PROB = opcoes.CHANCE_MINIMA_DA_ENTRADA


def entries(previsoes, minimo=ENTRY_MIN_PROB):
    """
    Achata as previsoes numa lista de entradas acima do corte.

    Uma linha por mercado por jogo. A probabilidade manda na ordem, mas a
    diferenca para a media da liga vai junto: um over 0.5 de 93% aparece em
    todo jogo e nao e achado nenhum, enquanto um de 93% numa liga de 85% e.
    """
    base_vazia = {}
    linhas = []

    for p in previsoes:
        base = p.get("base_completa") or base_vazia
        casa = p["home_short"]
        fora = p["away_short"]

        faixas = p.get("intervals") or {}

        def entrada(familia, rotulo, prob, referencia, faixa, chave, p=p,
                    casa=casa, fora=fora):
            return {
                "fixture_id": p["fixture_id"],
                # A chave e o que permite conferir a entrada depois do jogo;
                # o rotulo tem nome de time dentro e nao serve para isso.
                "chave": chave,
                "utc_date": p["utc_date"],
                "league_code": p["league_code"] or p["league"],
                "league_curto": p.get("league_curto") or p["league"],
                "league_nome": p.get("league_nome") or p["league"],
                "league": p["league"],
                "jogo": f"{casa} x {fora}",
                "familia": familia,
                "mercado": rotulo.format(casa=casa, fora=fora),
                "prob": prob,
                "base": referencia,
                "delta": None if referencia is None else prob - referencia,
                "lo": (faixa or {}).get("lo"),
                "hi": (faixa or {}).get("hi"),
                "confidence": p.get("confidence", "baixa"),
                "confidence_text": p.get("confidence_text", ""),
                "expected_total": p["expected_total"],
            }

        for familia, modelo, chave in ENTRADAS:
            prob = p.get(chave)
            if prob is None or prob < minimo:
                continue
            linhas.append(entrada(
                familia, modelo, prob, base.get(chave), faixas.get(chave),
                chave,
            ))

        # As combinadas vem com o rotulo como chave, porque a condicao sobre
        # o placar e que as define - nao ha nome curto util para elas.
        for rotulo, prob in (p.get("combinadas") or {}).items():
            if prob < minimo:
                continue
            linhas.append(entrada(
                "Combinadas", rotulo, prob, base.get(rotulo), None, rotulo,
            ))

    # Mais provavel primeiro; empate na probabilidade, decide quem foge mais
    # do padrao da liga.
    linhas.sort(key=lambda linha: (-linha["prob"], -(linha["delta"] or 0)))
    return linhas
