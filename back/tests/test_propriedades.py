"""
Propriedades que valem para qualquer entrada (hypothesis), em vez de casos
escolhidos a mao: a conferencia dos mercados e a banca dos bilhetes.
"""

import re

from hypothesis import given, settings
from hypothesis import strategies as st

from modelo.bilhetes.banca import BANCA_INICIAL, aplicar_banca
from modelo.gols.conferencia import VERIFICADORES, conferir_no_fim
from modelo.modelo_de_gols import probabilities

PLACAR = st.integers(min_value=0, max_value=12)
CHAVES = sorted(VERIFICADORES)


@given(gc=PLACAR, gf=PLACAR)
def test_mercados_opostos_nunca_batem_juntos_nem_falham_juntos(gc, gf):
    par = {
        ("btts", "btts_nao"),
        ("over_1_5", "under_1_5"),
        ("over_2_5", "under_2_5"),
        ("over_3_5", "under_3_5"),
        ("over_4_5", "under_4_5"),
    }
    for a, b in par:
        assert conferir_no_fim(a, gc, gf) != conferir_no_fim(b, gc, gf), (a, b, gc, gf)
    resultado = [conferir_no_fim(k, gc, gf) for k in ("home_win", "draw", "away_win")]
    assert sum(resultado) == 1


@given(gc=PLACAR, gf=PLACAR)
def test_dupla_chance_e_a_soma_dos_resultados(gc, gf):
    c = lambda k: conferir_no_fim(k, gc, gf)  # noqa: E731
    assert c("home_or_draw") == (c("home_win") or c("draw"))
    assert c("draw_or_away") == (c("draw") or c("away_win"))
    assert c("no_draw") == (not c("draw"))


@given(gc=PLACAR, gf=PLACAR, chave=st.sampled_from(CHAVES), dados=st.data())
@settings(max_examples=400)
def test_sem_o_intervalo_so_decide_o_que_nao_depende_dele(gc, gf, chave, dados):
    """
    Sem o placar do intervalo, se a conferencia diz sim ou nao, qualquer
    divisao dos gols entre os tempos tem de dar a mesma resposta.
    """
    sem = conferir_no_fim(chave, gc, gf)
    if sem is None:
        return
    gc_ht = dados.draw(st.integers(0, gc))
    gf_ht = dados.draw(st.integers(0, gf))
    assert conferir_no_fim(chave, gc, gf, gc_ht, gf_ht) == sem


@given(gc=PLACAR, gf=PLACAR)
def test_over_cresce_com_a_linha(gc, gf):
    linhas = [conferir_no_fim(f"over_{n}_5", gc, gf) for n in range(5)]
    # se bateu a linha mais alta, bateu todas as de baixo
    assert linhas == sorted(linhas, reverse=True)


def _bilhete(dia, hora, situacao, chance):
    return {"dia": dia, "criado_em": f"{dia}T{hora:02d}:00:00Z", "situacao": situacao,
            "chance": chance}


BILHETE = st.builds(
    _bilhete,
    dia=st.sampled_from(["2026-10-01", "2026-10-02", "2026-10-03", "2026-10-04"]),
    hora=st.integers(0, 23),
    situacao=st.sampled_from(["bateu", "nao_bateu", "anulado", "aguardando"]),
    chance=st.floats(min_value=0.01, max_value=0.99),
)


@given(bilhetes=st.lists(BILHETE, min_size=0, max_size=40))
def test_banca_conserva_o_dinheiro(bilhetes):
    """O que sobra mais o que esta em jogo e a banca inicial mais os lucros."""
    banca = aplicar_banca(bilhetes)
    lucros = sum(b["movimento"] or 0.0 for b in bilhetes)
    # A banca sai com 2 casas: ate 1 centavo de diferenca.
    assert abs(banca["atual"] + banca["em_jogo"] - (BANCA_INICIAL + lucros)) < 0.011
    assert banca["em_jogo"] >= 0
    assert banca["menor"] <= banca["atual"] + 1e-9
    assert banca["maior"] >= banca["atual"] - 1e-9
    for b in bilhetes:
        assert b["aposta"] > 0
        if b["situacao"] == "anulado":
            assert b["movimento"] == 0.0
        if b["situacao"] == "nao_bateu":
            assert b["movimento"] == -b["aposta"]
        if b["situacao"] == "bateu":
            assert b["movimento"] > 0 or b["chance"] >= 1


@given(bilhetes=st.lists(BILHETE, min_size=1, max_size=30), semente=st.randoms())
def test_banca_nao_depende_da_ordem_da_lista(bilhetes, semente):
    antes = aplicar_banca([dict(b) for b in bilhetes])
    embaralhado = [dict(b) for b in bilhetes]
    semente.shuffle(embaralhado)
    depois = aplicar_banca(embaralhado)
    assert abs(antes["atual"] - depois["atual"]) < 0.011
    assert antes["historico"] == depois["historico"]


def test_toda_chave_de_mercado_tem_verificador_com_nome_conhecido():
    estranhas = [k for k in CHAVES if not re.fullmatch(r"[a-z0-9_]+|.* .*|\{.*", k)]
    assert estranhas == []


# --------------------------------------------------------------------------
# O modelo de gols: relacoes que valem para quaisquer gols esperados
# --------------------------------------------------------------------------

LAMBDA = st.floats(min_value=0.05, max_value=5.0)


@given(lc=LAMBDA, lf=LAMBDA)
def test_trocar_mandante_e_visitante_espelha_as_chances(lc, lf):
    a, b = probabilities(lc, lf), probabilities(lf, lc)
    assert abs(a["home_win"] - b["away_win"]) < 1e-9
    assert abs(a["away_win"] - b["home_win"]) < 1e-9
    assert abs(a["draw"] - b["draw"]) < 1e-9
    for chave in ("over_1_5", "over_2_5", "over_3_5", "btts"):
        assert abs(a[chave] - b[chave]) < 1e-9
    assert abs(a["home_scores"] - b["away_scores"]) < 1e-9


@given(lc=LAMBDA, lf=LAMBDA, mais=st.floats(min_value=0.05, max_value=1.5))
def test_mais_gols_esperados_do_mandante_so_ajuda_o_mandante(lc, lf, mais):
    antes, depois = probabilities(lc, lf), probabilities(lc + mais, lf)
    assert depois["home_win"] >= antes["home_win"] - 1e-9
    assert depois["away_win"] <= antes["away_win"] + 1e-9
    assert depois["over_2_5"] >= antes["over_2_5"] - 1e-9
    assert depois["home_scores"] >= antes["home_scores"] - 1e-9
    # O visitante nao muda.
    assert abs(depois["away_scores"] - antes["away_scores"]) < 1e-9
