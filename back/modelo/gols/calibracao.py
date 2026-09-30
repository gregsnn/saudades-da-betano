"""
Calibracao: o encolhimento de cada mercado para a taxa do campeonato.

Parte de modelo/modelo_de_gols.py (ver modelo/gols/__init__.py).
"""

# --------------------------------------------------------------------------
# Calibracao: o modelo tem mais conviccao do que merece em alguns mercados
# --------------------------------------------------------------------------

# Medido em backtest.py sobre 5.493 jogos do historico, prevendo cada um com
# o que se sabia antes dele. O k e quanto da conviccao do modelo sobrevive:
#
#     p_final = media_da_liga + k * (p_modelo - media_da_liga)
#
# Nos mercados de gols o k ideal ficou perto de 0,4 - ou seja, quase dois
# tercos da diferenca que o modelo apontava era exagero. Ja nos mercados de
# resultado o k ficou em 1, sinal de que ali a conviccao e legitima.
#
# Faz sentido: a DIFERENCA entre os dois ataques (que decide quem ganha) e
# mais estavel do que a SOMA deles (que decide o total de gols).
CALIBRACAO = {
    "over_0_5": 0.45,
    "over_1_5": 0.40,
    "over_2_5": 0.45,
    "over_3_5": 0.45,
    "over_4_5": 0.45,
    "under_1_5": 0.40,
    "under_2_5": 0.45,
    "under_3_5": 0.45,
    "under_4_5": 0.45,
    "btts": 0.35,
    "btts_nao": 0.35,
    "home_scores": 0.95,
    "away_scores": 0.80,
    # Nao levar gol e o adversario nao marcar: herda o k do adversario.
    "home_clean_sheet": 0.80,
    "away_clean_sheet": 0.95,
    # Os tres do 1X2 tem que ficar juntos em k=1 (o comentario acima ja
    # dizia isso, e o README documenta a mesma medicao) - com "draw" num k
    # diferente dos outros dois, a calibracao desloca so o empate e para de
    # devolver uma distribuicao que soma 1. Achado ao vivo: Barca x Getafe
    # saindo 80% + 17% + 5% = 102%, porque o empate cru (baixo, times muito
    # desiguais) era puxado para cima na direcao da media da liga (mais
    # alta) sem tirar nada de home_win/away_win para compensar.
    "home_win": 1.0,
    "draw": 1.0,
    "away_win": 1.0,
    "home_or_draw": 1.0,
    "no_draw": 0.75,
    "draw_or_away": 1.0,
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


def aplicar_calibracao(probs, base, fatores=None):
    """Versao calibrada de cada mercado que tenha referencia da liga."""
    if not base:
        return probs
    fatores = fatores or {}
    return {
        chave: (
            calibrar(chave, valor, base.get(chave), fatores.get(chave, 1.0))
            if chave in CALIBRACAO and isinstance(valor, float)
            else valor
        )
        for chave, valor in probs.items()
    }
