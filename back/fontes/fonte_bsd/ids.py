"""
Os ids: o da BSD vira id do projeto somando BASE_ID (nunca bate com os das
outras fontes), e o escudo de cada time.
"""

# Os ids da BSD viram ids do projeto somando isto: nao colidem com os da
# football-data.org (centenas de milhares), com os sinteticos da planilha (a
# partir de 900 milhoes) nem com os do FotMob, a fonte daqui ate 12/2026 (3
# bilhoes e o id de la, que ja passou de 1 bilhao).
BASE_ID = 8_000_000_000

URL_DO_ESCUDO = "https://sports.bzzoiro.com/img/team/{}/"


def escudo(id_do_time):
    """O escudo de um time ou selecao, pelo id dele na BSD."""
    return URL_DO_ESCUDO.format(int(id_do_time))


def id_do_projeto(id_bsd):
    return BASE_ID + int(id_bsd)


def e_da_bsd(fixture_id):
    return int(fixture_id) >= BASE_ID


def codigo(liga, de_selecoes=False):
    """O codigo da liga dentro do projeto, no lugar do PL/BSA das outras."""
    return f"BSDS{liga}" if de_selecoes else f"BSD{liga}"
