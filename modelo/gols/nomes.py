"""
O nome de cada campeonato na tela.

Parte de modelo/modelo_de_gols.py (ver modelo/gols/__init__.py).
"""

# --------------------------------------------------------------------------
# Nomes de campeonato
# --------------------------------------------------------------------------

# A API devolve "Primera Division" e "Campeonato Brasileiro Serie A"; o codigo
# devolve "PD" e "BSA". Nenhum dos dois e como as pessoas chamam a competicao.
NOMES_LIGA = {
    "PL": ("Premier League", "Premier League (Inglaterra)"),
    "ELC": ("Championship", "Championship (Inglaterra)"),
    "PD": ("La Liga", "La Liga (Espanha)"),
    "SA": ("Serie A", "Serie A (Itália)"),
    "BL1": ("Bundesliga", "Bundesliga (Alemanha)"),
    "FL1": ("Ligue 1", "Ligue 1 (França)"),
    "DED": ("Eredivisie", "Eredivisie (Holanda)"),
    "PPL": ("Primeira Liga", "Primeira Liga (Portugal)"),
    "BSA": ("Brasileirão", "Brasileirão Série A"),
    "CL": ("Champions", "Champions League"),
    "CLI": ("Libertadores", "Copa Libertadores"),
    "EC": ("Eurocopa", "Eurocopa"),
    "WC": ("Copa do Mundo", "Copa do Mundo"),
}


def nome_da_liga(codigo, padrao=""):
    """Nome curto (para filtro) e completo (para leitura) da competicao."""
    curto, completo = NOMES_LIGA.get(codigo, (None, None))
    return curto or padrao or codigo, completo or padrao or codigo
