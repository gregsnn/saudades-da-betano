"""
Os bilhetes: a conferencia pelo banco, a selecao anulada e os pontos.

O que mais importa: bilhete que bate vale 1/chance, entao a media dos
pontos e 1 quando as chances estao certas - e o que faz os pontos medirem
o modelo.
"""

import json
import math

import pytest

from modelo import banco, bilhetes


def _selecao(fixture_id, chave, prob, inicio="2026-09-27T16:00:00Z"):
    return {"fixture_id": fixture_id, "chave": chave, "jogo": "A x B", "liga": "L",
            "inicio": inicio, "mercado": chave, "prob": prob}


@pytest.fixture
def db(tmp_path):
    caminho = tmp_path / "h.db"
    banco.guardar_mercados(caminho, [
        {"fixture_id": 1, "over_1_5": 0.8}, {"fixture_id": 2, "btts": 0.5},
        {"fixture_id": 3, "home_win": 0.6},
    ])
    conn = banco._abrir(caminho)
    conn.execute("UPDATE mercados SET bateu = 1 WHERE fixture_id IN (1, 2)")
    conn.execute("UPDATE mercados SET bateu = 0 WHERE fixture_id = 3")
    conn.commit()
    conn.close()
    return caminho


def _bilhete(*selecoes, criado_em="2026-09-27T10:00:00Z"):
    return {"nome": "M", "dia": "2026-09-27", "criado_em": criado_em,
            "selecoes": list(selecoes)}


def test_multipla_que_bate_vale_um_sobre_a_chance(db):
    [b] = bilhetes.conferir([_bilhete(_selecao(1, "over_1_5", 0.8),
                                      _selecao(2, "btts", 0.5))], db)
    assert b["situacao"] == "bateu"
    assert b["chance"] == pytest.approx(0.4)
    assert b["pontos"] == pytest.approx(2.5)


def test_uma_selecao_errada_zera_o_bilhete(db):
    [b] = bilhetes.conferir([_bilhete(_selecao(1, "over_1_5", 0.8),
                                      _selecao(3, "home_win", 0.6))], db)
    assert b["situacao"] == "nao_bateu" and b["pontos"] == 0


def test_selecao_sem_resultado_espera(db):
    [b] = bilhetes.conferir([_bilhete(_selecao(1, "over_1_5", 0.8),
                                      _selecao(9, "btts", 0.5))], db)
    assert b["situacao"] == "aguardando" and b["pontos"] is None


def test_selecao_montada_depois_do_inicio_e_anulada(db):
    [b] = bilhetes.conferir([_bilhete(
        _selecao(1, "over_1_5", 0.8),
        _selecao(2, "btts", 0.5, inicio="2026-09-27T09:00:00.000Z"),
    )], db)
    assert [s["situacao"] for s in b["selecoes"]] == ["bateu", "anulada"]
    assert b["chance"] == pytest.approx(0.8)
    assert b["pontos"] == pytest.approx(1.25)


def test_resumo_espera_um_ponto_por_bilhete(db):
    conferidos = bilhetes.conferir([
        _bilhete(_selecao(1, "over_1_5", 0.8)),
        _bilhete(_selecao(3, "home_win", 0.6)),
    ], db)
    r = bilhetes.resumo(conferidos)
    assert r["conferidos"] == 2 and r["bateram"] == 1
    assert r["pontos"] == pytest.approx(1.25)
    assert r["pontos_esperados"] == 2
    assert r["bateram_esperado"] == pytest.approx(1.4)
    assert r["desvio"] == pytest.approx(math.sqrt(0.2 / 0.8 + 0.4 / 0.6))


def test_valor_multiplica_o_retorno_e_o_esperado(db):
    b = {**_bilhete(_selecao(1, "over_1_5", 0.8), _selecao(2, "btts", 0.5)),
         "valor": 10}
    conferidos = bilhetes.conferir([b], db)
    assert conferidos[0]["pontos"] == pytest.approx(25)
    r = bilhetes.resumo(conferidos)
    assert r["pontos_esperados"] == 10
    assert r["desvio"] == pytest.approx(10 * math.sqrt(0.6 / 0.4))


def test_le_os_arquivos_de_cada_dia(tmp_path):
    (tmp_path / "2026-09-27.json").write_text(json.dumps([
        {"nome": "Simples", "criado_em": "x", "selecoes": []},
    ]), encoding="utf-8")
    assert bilhetes.ler(tmp_path)[0]["dia"] == "2026-09-27"
