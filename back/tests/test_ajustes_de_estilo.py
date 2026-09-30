"""
O empurrao de estilo no lambda: chute a gol e deep completions.

O que mais importa testar aqui e o que NAO deve acontecer - o jogo sem
traducao, sem os dois times mapeados, ou sem amostra minima tem que sair com
o lambda intacto. Um ajuste que muda o numero por engano, em silencio, e
pior do que nao ter ajuste nenhum.
"""
from datetime import date, timedelta

import pytest

from modelo import ajustes_de_estilo as ajustes


def _linha(liga, dia, casa, fora, valor_casa, valor_fora):
    return {"liga": liga, "data": dia, "casa": casa, "fora": fora,
            "estat_casa": valor_casa, "estat_fora": valor_fora}


def _historico_grande(liga="Liga", n=44):
    """N jogos alternando pares de times, valor de estatistica sobe com o
    indice do time - dá pra times distintos terem media clara e diferente."""
    times = [f"T{i}" for i in range(8)]
    linhas = []
    dia = date(2026, 1, 1)
    for i in range(n):
        casa, fora = times[i % 8], times[(i + 3) % 8]
        linhas.append(_linha(liga, dia, casa, fora, 4 + (i % 8), 4 + ((i + 3) % 8)))
        dia += timedelta(days=1)
    return linhas


@pytest.fixture
def ajuste_com_amostra_baixa(monkeypatch):
    """Baixa o minimo de jogos para o teste caber num historico pequeno."""
    monkeypatch.setattr(ajustes, "JOGOS_MINIMOS_DO_TIME", 3)
    monkeypatch.setattr(ajustes, "JOGOS_MINIMOS_DA_LIGA", 6)
    return ajustes.AjusteDeEstilo(inclinacao=1.0, intercepto=0.0, peso=1.0)


def test_sem_traducao_o_lambda_fica_intacto():
    ajuste = ajustes.AjusteDeEstilo(inclinacao=1.0, intercepto=0.0, peso=1.0)
    ajuste.alimentar(_historico_grande(), "estat_casa", "estat_fora")
    # casar_nomes nunca foi chamado - nao ha traducao para nenhuma liga.
    lh, la = ajuste.aplicar("Liga", "Casa FC", "Fora FC", 1.5, 1.2)
    assert (lh, la) == (1.5, 1.2)


def test_time_sem_par_na_traducao_o_lambda_fica_intacto():
    ajuste = ajustes.AjusteDeEstilo(inclinacao=1.0, intercepto=0.0, peso=1.0)
    ajuste.alimentar(_historico_grande(), "estat_casa", "estat_fora")
    ajuste.casar_nomes({"Liga": {"Casa FC", "T3"}})  # "Fora FC" nao existe
    lh, la = ajuste.aplicar("Liga", "Casa FC", "Fora FC", 1.5, 1.2)
    assert (lh, la) == (1.5, 1.2)


def test_amostra_insuficiente_o_lambda_fica_intacto():
    # So 2 jogos - bem abaixo do minimo padrao (10 por time, 40 pela liga).
    ajuste = ajustes.AjusteDeEstilo(inclinacao=1.0, intercepto=0.0, peso=1.0)
    ajuste.alimentar(
        [_linha("Liga", date(2026, 1, 1), "T0", "T1", 5, 4),
         _linha("Liga", date(2026, 1, 2), "T1", "T0", 4, 5)],
        "estat_casa", "estat_fora",
    )
    ajuste.casar_nomes({"Liga": {"T0", "T1"}})
    lh, la = ajuste.aplicar("Liga", "T0", "T1", 1.5, 1.2)
    assert (lh, la) == (1.5, 1.2)


def test_com_amostra_o_lambda_muda_mas_a_soma_nao(ajuste_com_amostra_baixa):
    ajuste = ajuste_com_amostra_baixa
    ajuste.alimentar(_historico_grande(), "estat_casa", "estat_fora")
    ajuste.casar_nomes({"Liga": {"T0", "T3"}})

    lh, la = ajuste.aplicar("Liga", "T0", "T3", 1.5, 1.2)
    assert (lh, la) != (1.5, 1.2)
    assert lh + la == pytest.approx(1.5 + 1.2)


def test_peso_zero_nunca_muda_o_lambda(monkeypatch):
    monkeypatch.setattr(ajustes, "JOGOS_MINIMOS_DO_TIME", 3)
    monkeypatch.setattr(ajustes, "JOGOS_MINIMOS_DA_LIGA", 6)
    ajuste = ajustes.AjusteDeEstilo(inclinacao=5.0, intercepto=2.0, peso=0.0)
    ajuste.alimentar(_historico_grande(), "estat_casa", "estat_fora")
    ajuste.casar_nomes({"Liga": {"T0", "T3"}})

    lh, la = ajuste.aplicar("Liga", "T0", "T3", 1.5, 1.2)
    assert (lh, la) == pytest.approx((1.5, 1.2))


def test_traducao_usa_o_nome_da_fonte_nao_o_nosso(ajuste_com_amostra_baixa):
    """
    O historico foi alimentado com os nomes "T0".."T7" (a fonte); casar_nomes
    liga o nosso nome ("T0 Futebol Clube", que contem "T0") a eles. aplicar()
    recebe e devolve o nosso nome - a traducao e invisivel para quem chama.
    """
    ajuste = ajuste_com_amostra_baixa
    ajuste.alimentar(_historico_grande(), "estat_casa", "estat_fora")
    ajuste.casar_nomes({"Liga": {"T0 Futebol Clube", "T3 Futebol Clube"}})

    assert ajuste.traducao["Liga"].get("T0 Futebol Clube") == "T0"
    lh, la = ajuste.aplicar("Liga", "T0 Futebol Clube", "T3 Futebol Clube", 1.5, 1.2)
    assert (lh, la) != (1.5, 1.2)


def test_aplicar_todos_encadeia_os_ajustes(ajuste_com_amostra_baixa):
    a = ajuste_com_amostra_baixa
    a.alimentar(_historico_grande(), "estat_casa", "estat_fora")
    a.casar_nomes({"Liga": {"T0", "T3"}})

    b = ajustes.AjusteDeEstilo(inclinacao=1.0, intercepto=0.0, peso=1.0)
    # Sem traducao: e um no-op, so para confirmar que a cadeia nao quebra.
    lh, la = ajustes.aplicar_todos([a, b], "Liga", "T0", "T3", 1.5, 1.2)
    esperado = a.aplicar("Liga", "T0", "T3", 1.5, 1.2)
    assert (lh, la) == esperado


def test_construir_chutes_alimenta_e_casa_de_uma_vez():
    linhas = [
        {"liga": "Liga", "data": date(2026, 1, i + 1), "casa": f"T{i % 4}",
         "fora": f"T{(i + 1) % 4}", "chutes_gol_casa": 5, "chutes_gol_fora": 3}
        for i in range(8)
    ]
    ajuste = ajustes.construir_chutes({"Liga": {"T0", "T1", "T2", "T3"}}, linhas)
    assert isinstance(ajuste, ajustes.AjusteDeEstilo)
    assert ajuste.traducao.get("Liga") == {"T0": "T0", "T1": "T1",
                                            "T2": "T2", "T3": "T3"}


def test_construir_deep_usa_as_colunas_certas():
    linhas = [
        {"liga": "Liga", "data": date(2026, 1, i + 1), "casa": f"T{i % 4}",
         "fora": f"T{(i + 1) % 4}", "deep_casa": 9, "deep_fora": 6}
        for i in range(8)
    ]
    ajuste = ajustes.construir_deep({"Liga": {"T0", "T1", "T2", "T3"}}, linhas)
    # Amostra curta de proposito - so confirma que "deep_casa"/"deep_fora"
    # foram as colunas lidas, sem precisar montar 40+ jogos aqui tambem.
    assert ajuste.historico.prever("Liga", "T0", "T1") is None
