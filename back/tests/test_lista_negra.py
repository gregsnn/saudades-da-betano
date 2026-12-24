"""Time da lista negra nao entra em bilhete novo: do dia, ao vivo ou a mao."""

from datetime import UTC, datetime

import pytest

from modelo import bilhetes_automaticos as automaticos
from modelo.bilhetes import a_mao
from nucleo.lista_negra import na_lista_negra

AGORA = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)
DIA = AGORA.date()


@pytest.mark.parametrize("nome", ["Göztepe", "Goztepe", "Goztep", "GÖZTEPE"])
def test_reconhece_o_time_como_cada_fonte_escreve(nome):
    assert na_lista_negra("Besiktas", nome) == nome


def test_nome_so_parecido_nao_e_barrado():
    assert na_lista_negra("Göztepe U19", "Eyupspor") is None


def _jogos(barrado):
    """Tres jogos, o minimo de um bilhete; o ultimo com `barrado` fora."""
    return [{"fixture_id": i, "utc_date": "2026-12-26T18:00:00Z", "league": "L",
             "home": f"Casa{i}", "away": barrado if i == 3 else f"Fora{i}",
             "confidence": "alta", "home_win": 0.6, "over_1_5": 0.8,
             "under_3_5": 0.75, "lambda_home": 1.6, "lambda_away": 1.0}
            for i in (1, 2, 3)]


def test_os_do_dia_ficam_sem_o_jogo_dele():
    assert automaticos.montar(_jogos("Fora3"), AGORA, dia=DIA)
    # Sem ele sobram dois jogos: nao da um bilhete.
    assert automaticos.montar(_jogos("Goztep"), AGORA, dia=DIA) == []
    assert not automaticos.tem_jogo(_jogos("Goztep")[2:], DIA, AGORA)


def test_o_feito_a_mao_diz_por_que_nao_da():
    escolhas = [(i, "home_win") for i in (1, 2, 3)]
    livres = {j["fixture_id"]: j for j in _jogos("Fora3")}
    assert len(a_mao.montar(escolhas, livres, AGORA)[1]["selecoes"]) == 3
    com_ele = {j["fixture_id"]: j for j in _jogos("Göztepe")}
    with pytest.raises(a_mao.EscolhaInvalida, match="Göztepe está na sua lista negra"):
        a_mao.montar(escolhas, com_ele, AGORA)


def test_os_ao_vivo_ficam_sem_o_jogo_dele():
    janela = [{"id": i, "status": "IN_PLAY", "minute": 60,
               "score": {"fullTime": {"home": 1, "away": 0}}} for i in (1, 2, 3)]

    def montar(barrado):
        previstos = {j["fixture_id"]: {
            "casa": j["home"], "fora": j["away"], "liga": "L",
            "data": "2026-12-26T11:00:00Z", "lambda_casa": 1.6, "lambda_fora": 1.0}
            for j in _jogos(barrado)}
        return automaticos.montar_ao_vivo_do_dia([], janela, previstos, {}, AGORA)

    assert montar("Fora3")
    assert montar("Goztep") == []
