"""A media das odds de cada jogo previsto, pelo id dele na BSD."""

import logging

from fontes import fonte_bsd as bsd
from fontes import pares_bsd

log = logging.getLogger(__name__)


def _ids_na_bsd(previsoes):
    """{fixture_id: id na BSD}: o proprio, ou o par (ligas das outras fontes)."""
    ids: dict = {}
    por_liga: dict = {}
    for p in previsoes:
        if bsd.e_da_bsd(p["fixture_id"]):
            ids[p["fixture_id"]] = p["fixture_id"] - bsd.BASE_ID
        else:
            por_liga.setdefault(p["league"], []).append(p)
    for liga, jogos in por_liga.items():
        try:
            ids |= pares_bsd.ids_dos_jogos(
                [{"fixture_id": p["fixture_id"], "date": p["utc_date"],
                  "home": p["home"], "away": p["away"]} for p in jogos], liga)
        except bsd.ErroDaBsd as erro:
            log.warning(f"  [AVISO] sem par na BSD para as odds de {liga}: {erro}")
    return ids


def odds_dos_jogos(previsoes):
    """
    (as medias por id da BSD, {fixture_id: id da BSD}). Vazias sem a BSD: a
    previsao segue, com a ultima leitura guardada ou o calculo do app.
    """
    if not bsd.ligada():
        return {}, {}
    try:
        medias = bsd.medias_das_casas()
    except bsd.ErroDaBsd as erro:
        log.warning(f"  [AVISO] sem a média das odds desta vez: {erro}")
        return {}, {}
    return medias, _ids_na_bsd(previsoes)
