"""Os contratos de entrada: o registro fora do formato para na porta da fonte."""

import logging
from datetime import date

from fontes import fonte_eloratings, fonte_fotmob
from fontes.contratos import JogoDeSelecao, Partida, validos


def _partida(**mudar):
    partida = {
        "id": 1, "utcDate": "2026-09-20T14:00:00Z", "status": "FINISHED",
        "matchday": 7, "competition": {"name": "Premier League", "code": "PL"},
        "homeTeam": {"id": 57, "name": "Arsenal FC"},
        "awayTeam": {"id": 61, "name": "Chelsea FC"},
        "score": {"fullTime": {"home": 2, "away": 1}},
    }
    partida.update(mudar)
    return partida


def test_partida_no_formato_passa_sem_mudar_nada():
    partida = _partida(lastUpdated="2026-09-20T16:00:00Z")
    [volta] = validos([partida], Partida, "teste")
    assert volta is partida


def test_partida_fora_do_formato_sai_com_um_aviso_so(caplog):
    boas = [_partida(id=i) for i in range(3)]
    ruins = [_partida(id="sem numero"), _partida(score={"fullTime": {"home": "dois"}})]
    with caplog.at_level(logging.WARNING):
        assert validos(boas + ruins, Partida, "fonte de teste") == boas
    [aviso] = caplog.records
    assert "fonte de teste: 2 de 5" in aviso.message
    assert "id" in aviso.message


def test_mata_mata_sem_time_decidido_segue_valendo():
    partida = _partida(status="TIMED", homeTeam={"id": None, "name": None},
                       score={"fullTime": {"home": None, "away": None}})
    assert validos([partida], Partida, "teste") == [partida]


def test_o_fotmob_traduzido_cumpre_o_contrato():
    bruta = {"id": 4506263, "round": "Clausura - Round 7",
             "home": {"id": 8455, "name": "Chelsea"},
             "away": {"id": 9825, "name": "Arsenal"},
             "status": {"utcTime": "2026-09-20T14:00:00Z", "finished": True,
                        "scoreStr": "2 - 1"}}
    partida = fonte_fotmob.como_partida(bruta, "PL", "Premier League", "ENG")
    assert partida is not None
    Partida.model_validate(partida)


def test_linha_do_eloratings_cumpre_o_contrato():
    linha = "2026\t9\t8\tBR\tAR\t2\t1\tWC\t\t12\t2050\t1990\t"
    jogo = fonte_eloratings.interpretar_linha(linha)
    assert jogo["data"] == date(2026, 9, 8)
    JogoDeSelecao.model_validate(jogo)
