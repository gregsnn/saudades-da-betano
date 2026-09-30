"""
Como conferir cada mercado com o placar final (e o do intervalo).

Parte de modelo/modelo_de_gols.py (ver modelo/gols/__init__.py).
"""

from modelo.gols.combinadas import COMBINADAS
from modelo.gols.do_placar import MERCADOS_DO_PLACAR

# --------------------------------------------------------------------------
# Conferencia das entradas
# --------------------------------------------------------------------------

# Como saber se cada entrada bateu, dado o placar final e o do intervalo.
# A assinatura e sempre a mesma para o dicionario poder ser percorrido sem
# excecao; quem nao usa o primeiro tempo ignora os dois ultimos argumentos.
def _sem_ht(condicao):
    """Adapta uma condicao de placar final para a assinatura completa."""
    return lambda gc, gf, _gc_ht, _gf_ht: condicao(gc, gf)


def _com_ht(condicao):
    """Condicao que depende do primeiro tempo: sem ele, nao da para dizer."""
    def avaliar(gc, gf, gc_ht, gf_ht):
        if gc_ht is None or gf_ht is None:
            return None
        return condicao(gc_ht + gf_ht, (gc - gc_ht) + (gf - gf_ht))
    return avaliar


VERIFICADORES = {
    "over_0_5": _sem_ht(lambda gc, gf: gc + gf >= 1),
    "over_1_5": _sem_ht(lambda gc, gf: gc + gf >= 2),
    "over_2_5": _sem_ht(lambda gc, gf: gc + gf >= 3),
    "over_3_5": _sem_ht(lambda gc, gf: gc + gf >= 4),
    "over_4_5": _sem_ht(lambda gc, gf: gc + gf >= 5),
    "under_1_5": _sem_ht(lambda gc, gf: gc + gf <= 1),
    "under_2_5": _sem_ht(lambda gc, gf: gc + gf <= 2),
    "under_3_5": _sem_ht(lambda gc, gf: gc + gf <= 3),
    "under_4_5": _sem_ht(lambda gc, gf: gc + gf <= 4),
    "btts": _sem_ht(lambda gc, gf: gc >= 1 and gf >= 1),
    "btts_nao": _sem_ht(lambda gc, gf: gc == 0 or gf == 0),
    "home_scores": _sem_ht(lambda gc, _gf: gc >= 1),
    "away_scores": _sem_ht(lambda _gc, gf: gf >= 1),
    "home_clean_sheet": _sem_ht(lambda _gc, gf: gf == 0),
    "away_clean_sheet": _sem_ht(lambda gc, _gf: gc == 0),
    "home_win": _sem_ht(lambda gc, gf: gc > gf),
    "draw": _sem_ht(lambda gc, gf: gc == gf),
    "away_win": _sem_ht(lambda gc, gf: gc < gf),
    "home_or_draw": _sem_ht(lambda gc, gf: gc >= gf),
    "no_draw": _sem_ht(lambda gc, gf: gc != gf),
    "draw_or_away": _sem_ht(lambda gc, gf: gc <= gf),
    "ht_over_0_5": _com_ht(lambda primeiro, _segundo: primeiro >= 1),
    "ht_over_1_5": _com_ht(lambda primeiro, _segundo: primeiro >= 2),
    "ht_under_0_5": _com_ht(lambda primeiro, _segundo: primeiro == 0),
    "sh_over_0_5": _com_ht(lambda _primeiro, segundo: segundo >= 1),
    "sh_over_1_5": _com_ht(lambda _primeiro, segundo: segundo >= 2),
    "gol_nos_dois_tempos": _com_ht(
        lambda primeiro, segundo: primeiro >= 1 and segundo >= 1
    ),
}

# Margem, handicap e gols de cada time: todos pelo placar final.
VERIFICADORES.update({
    chave: _sem_ht(condicao) for chave, (_, condicao) in MERCADOS_DO_PLACAR.items()
})

# As combinadas se conferem pela mesma condicao que as gerou.
for _rotulo, _condicao in COMBINADAS:
    VERIFICADORES[_rotulo] = _sem_ht(_condicao)
