"""A chance prometida contra a da odd final (modelo/bilhetes/odd_final.py)."""

from datetime import UTC, datetime, timedelta

import pytest

import banco
from casos import bilhetes as guardados
from ferramentas.vigia_regras import AVISO
from ferramentas.vigia_regras.jogos import odds_finais_faltando
from modelo.bilhetes import marcar_odd_final
from modelo.bilhetes.odd_final import resumo
from nucleo import poisson

PRECOS = {"casas": 20, "visto_em": "2026-12-24T09:00:00+00:00",
          "casa": 1.9, "empate": 3.8, "fora": 3.8, "mais_2_5": 1.9, "menos_2_5": 1.9}


def _selecao(fixture_id=1, chave="home_win", prob=0.45, **mudar):
    return {"fixture_id": fixture_id, "chave": chave, "prob": prob,
            "situacao": "aguardando", **mudar}


def _marcado(*selecoes, finais=None):
    b = {"selecoes": list(selecoes)}
    marcar_odd_final([b], {1: PRECOS} if finais is None else finais)
    return b


def test_a_vitoria_sai_direto_das_odds_e_o_bilhete_soma_o_que_tem():
    b = _marcado(_selecao(), _selecao(2, prob=0.5), _selecao(3, prob=0.5))
    assert b["selecoes"][0]["odd_final"] == pytest.approx(0.5)
    assert "odd_final" not in b["selecoes"][1]
    # Os sem odd final seguem com o prometido: so o que se sabe mexe na conta.
    final = b["odd_final"]
    assert (final["com_odd"], final["total"], final["sentido"]) == (1, 3, "a favor")
    assert final["prometida"] == pytest.approx(0.1125)
    assert final["chance"] == pytest.approx(0.125)


def test_gols_pela_tabela_como_na_previsao_e_a_combinada_junta():
    b = _marcado(_selecao(chave="over_1_5"), _selecao(chave="home_win+over_2_5"))
    um, junta = (s["odd_final"] for s in b["selecoes"])
    assert 0.70 < um < 0.80
    assert 0.25 < junta < 0.5  # mais que a multiplicacao, menos que cada parte
    assert poisson.chance_de_passar(2.8, 1.5) == pytest.approx(um, abs=0.05)


@pytest.mark.parametrize("selecao", [
    _selecao(chave="ht_home_win"), _selecao(chave="home_win+ht_over_0_5"),
    _selecao(chave="escanteios_over_9_5"), _selecao(situacao="anulada"),
    _selecao(ao_vivo={"minuto": 30, "placar": [0, 0]}), _selecao(9)])
def test_o_que_nao_se_compara_fica_sem(selecao):
    b = _marcado(selecao)
    assert "odd_final" not in b and "odd_final" not in b["selecoes"][0]


def test_odd_final_que_nao_presta_nao_conta():
    assert "odd_final" not in _marcado(_selecao(), finais={1: {**PRECOS, "casa": 1.0}})


def _conferidos(diferencas):
    return [{"selecoes": [_selecao(i, prob=0.5, odd_final=0.5 + d)]}
            for i, d in enumerate(diferencas)]


def test_o_veredito_espera_30_jogos_e_sair_da_sorte():
    assert resumo(_conferidos([0.02, 0.03] * 14))["veredito"] == "aprendendo"
    assert resumo(_conferidos([0.02, 0.03] * 15))["veredito"] == "a favor"
    assert resumo(_conferidos([-0.02, -0.03] * 15))["veredito"] == "contra"
    assert resumo(_conferidos([0.02, -0.02] * 15))["veredito"] == "sem sinal"
    vazio = resumo([])
    assert (vazio["media"], vazio["veredito"]) == (None, "aprendendo")


def test_palpite_repetido_conta_uma_vez_e_o_jogo_tambem():
    b = _conferidos([0.04])[0]
    outro = {"selecoes": [_selecao(0, "over_2_5", 0.5, odd_final=0.5)]}
    r = resumo([b, b, outro])
    assert (r["palpites"], r["jogos"], r["a_favor"], r["contra"]) == (2, 1, 1, 0)
    assert r["media"] == pytest.approx(0.02)


def _iso(delta):
    return (datetime.now(UTC) + delta).strftime("%Y-%m-%dT%H:%M:%SZ")


def _guardar(db, fechamento):
    precos = {c: v for c, v in PRECOS.items() if c not in ("casas", "visto_em")}
    media = {"casas": 20, "atual": precos, "abertura": {}, "fechamento": fechamento}
    banco.guardar_odds(db, [{"fixture_id": 1, "utc_date": _iso(timedelta(hours=5))}],
                       {10: media}, {1: 10})
    return precos


def test_do_banco_ao_arquivo_da_tela(tmp_path):
    db = tmp_path / "h.db"
    precos = _guardar(db, {})
    guardados.gravar_no_banco(db, "2026-12-24", [{
        "nome": "Um", "criado_em": _iso(timedelta(hours=-20)), "valor": 10.0,
        "origem": "automatico",
        "selecoes": [{"fixture_id": 1, "chave": "home_win", "jogo": "A x B",
                      "liga": "L", "inicio": _iso(timedelta(hours=5)),
                      "mercado": "A vence", "prob": 0.45}]}])
    assert "odd_final" not in guardados.montar_arquivo(db, tmp_path)["bilhetes"][0]
    assert banco.odds_finais(db) == {}
    _guardar(db, precos)
    arquivo = guardados.montar_arquivo(db, tmp_path)
    assert arquivo["bilhetes"][0]["odd_final"]["chance"] == pytest.approx(0.5)
    assert arquivo["odd_final"]["a_favor"] == 1


def test_o_vigia_avisa_do_jogo_sem_a_odd_final(tmp_path):
    db = tmp_path / "h.db"
    _guardar(db, {})
    conn = banco._abrir(db)
    agora = datetime.now(UTC)
    with conn:
        conn.execute("INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, "
                     "data_jogo, casa, fora) VALUES (1, 'x', 'x', 'x', 'A', 'B')")
        assert odds_finais_faltando(conn, agora) == []
        conn.execute("UPDATE odds_do_mercado SET data_jogo = ?",
                     (_iso(timedelta(hours=-7)),))
    (achado,) = odds_finais_faltando(conn, agora)
    assert achado.nivel == AVISO and "A x B" in achado.detalhes[0]
    conn.close()
