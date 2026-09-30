"""
Os ids: o do FotMob vira id do projeto somando BASE_ID (nunca bate com os
da football-data.org), e o escudo de cada time.
"""




# Os ids do FotMob viram ids do projeto somando isto: nao colidem com os da
# football-data.org (centenas de milhares) nem com os sinteticos da
# segunda fonte (a partir de 900 milhoes).
BASE_ID = 3_000_000_000


URL_DO_ESCUDO = "https://images.fotmob.com/image_resources/logo/teamlogo/{}.png"


def escudo(id_do_time_no_fotmob):
    """O escudo de um time ou selecao do FotMob, pelo id dele la."""
    return URL_DO_ESCUDO.format(int(id_do_time_no_fotmob))


def id_do_projeto(id_fotmob):
    return BASE_ID + int(id_fotmob)


def e_do_fotmob(fixture_id):
    return int(fixture_id) >= BASE_ID


def codigo(liga, de_selecoes=False):
    """O codigo da liga dentro do projeto, no lugar do PL/BSA das outras."""
    return f"FMS{liga}" if de_selecoes else f"FM{liga}"
