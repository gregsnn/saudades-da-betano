"""A regua: o modelo contra o fechamento, nos mesmos jogos."""

import math
from datetime import date

import pytest

from fontes import fonte_football_data_uk as planilhas
from modelo import regua


def test_tira_a_margem_da_casa():
    m = planilhas.chances_do_mercado({"odd_casa": 2.0, "odd_empate": 3.5,
                                      "odd_fora": 4.0, "odd_over_2_5": 1.8,
                                      "odd_under_2_5": 2.0})
    assert m["home_win"] + m["draw"] + m["away_win"] == pytest.approx(1)
    assert m["home_win"] > m["draw"] > m["away_win"]
    assert m["over_2_5"] == pytest.approx((1 / 1.8) / (1 / 1.8 + 1 / 2.0))


def test_sem_odd_do_1x2_nao_ha_chance():
    assert planilhas.chances_do_mercado({"odd_casa": 2.0}) is None


def test_compara_o_modelo_com_o_fechamento_no_mesmo_jogo():
    conferidas = [{"fixture_id": 1, "liga": "Premier League",
                   "data_jogo": "2026-09-20T14:00:00Z", "casa": "Arsenal FC",
                   "fora": "Chelsea FC", "p_casa": 0.5, "p_empate": 0.25,
                   "p_fora": 0.25, "p_over_2_5": 0.5, "gols_casa": 2, "gols_fora": 1}]
    linhas = [{"liga": "Premier League", "data": date(2026, 9, 20), "casa": "Arsenal",
               "fora": "Chelsea", "fechamento": True, "odd_casa": 1.6,
               "odd_empate": 4.0, "odd_fora": 6.0}]
    r = regua.medir(conferidas, planilhas.fechamento_das_conferidas(conferidas, linhas))
    assert r["jogos"] == 1
    [linha] = r["linhas"]
    esperado = 1 / (1 + 1.6 / 4.0 + 1.6 / 6.0)
    assert linha["fechamento"] == pytest.approx(-math.log(esperado))
    assert linha["modelo"] == pytest.approx(-math.log(0.5))
    assert linha["lo"] is None


def test_nada_casa():
    assert regua.medir([], {}) is None
