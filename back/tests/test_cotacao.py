"""A cotacao da casa contra a chance do bilhete (modelo/bilhetes/cotacao.py)."""

from datetime import UTC, datetime

import pytest

from modelo.bilhetes import comparar_cotacao as comparar

AGORA = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)
MERCADO = {"casas": 35, "visto_em": "2026-12-24T11:05:00+00:00", "home_win": 0.5,
           "draw": 0.3, "away_win": 0.2, "over_2_5": 0.55}


def _jogo(mercado=MERCADO, **mudar):
    # over_2_5 da tabela de placares, um ponto longe do preco: vale o preco.
    return {"lambda_home": 1.6, "lambda_away": 1.0, "home_win": 0.5, "over_2_5": 0.54,
            "over_1_5": 0.75, "escanteios_over_9_5": 0.45, "mercado": mercado, **mudar}


def _selecao(fixture_id=1, chave="home_win", prob=0.4, **mudar):
    return {"fixture_id": fixture_id, "chave": chave, "prob": prob,
            "situacao": "aguardando", "inicio": "2026-12-24T18:00:00Z", **mudar}


def _bilhete(*selecoes):
    return {"situacao": "aguardando", "selecoes": list(selecoes), "chance": 0.4}


def test_com_a_media_das_casas_afirma_e_usa_a_chance_de_agora():
    b = _bilhete(_selecao())
    mal = comparar(b, {1: _jogo()}, AGORA, 1.85)
    assert (mal["veredito"], mal["frase"], mal["retorno"]) == ("mal", "Paga mal", 92.5)
    assert mal["conferido"] and mal["aviso"] is None
    assert (mal["chance"], mal["minima"], mal["casas"]) == (0.5, 2.0, 35)
    bem = comparar(b, {1: _jogo()}, AGORA, 2.1)
    assert (bem["veredito"], bem["frase"], bem["retorno"]) == ("bem", "Paga bem", 105.0)
    # Um triz acima do apostado cabe na duvida da propria chance.
    for cotacao in (2.0, 2.03):
        assert comparar(b, {1: _jogo()}, AGORA, cotacao)["frase"] == "Paga o justo"


@pytest.mark.parametrize(("chave", "chance"), [
    ("home_or_draw", 0.8), ("no_draw", 0.7), ("draw_or_away", 0.5),
    ("over_2_5", 0.55), ("under_2_5", 0.45),
    ("over_1_5", 0.78), ("under_3_5", 0.66)])
def test_os_mercados_que_as_odds_dao_direto(chave, chance):
    com_linhas = {**MERCADO, "over_1_5": 0.78, "over_3_5": 0.34}
    lido = comparar(_bilhete(_selecao(chave=chave)), {1: _jogo(com_linhas)}, AGORA)
    assert lido["conferido"] and lido["chance"] == pytest.approx(chance)
    assert "veredito" not in lido


@pytest.mark.parametrize("chave", [
    "over_1_5", "under_3_5", "ht_home_win", "escanteios_over_9_5",
    "home_win+over_2_5"])
def test_sem_odd_do_mercado_avisa_e_nao_afirma(chave):
    lido = comparar(_bilhete(_selecao(chave=chave)), {1: _jogo()}, AGORA, 50)
    assert not lido["conferido"] and lido["casas"] is None
    assert lido["frase"] == "Pagaria bem, pela conta do app"
    assert "Sem odd de mercado" in lido["aviso"]


def test_na_multipla_basta_uma_sem_odd_para_nao_afirmar():
    jogos = {1: _jogo(), 2: _jogo()}
    toda = comparar(_bilhete(_selecao(1), _selecao(2, "over_2_5")), jogos, AGORA, 3)
    assert toda["conferido"] and toda["chance"] == pytest.approx(0.275)
    parte = comparar(_bilhete(_selecao(1), _selecao(2, "over_1_5")), jogos, AGORA, 2)
    assert parte["aviso"].startswith("Só 1 de 2 seleções tem")
    assert parte["frase"] == "Pagaria mal, pela conta do app"
    sem_odd = _bilhete(_selecao(1, "over_1_5"), _selecao(2, "over_1_5"))
    nada = comparar(sem_odd, jogos, AGORA)
    assert nada["aviso"].startswith("Nenhuma seleção tem")


def test_odds_velhas_jogo_sem_odds_ou_fora_da_lista_nao_conferem():
    velho = {**MERCADO, "visto_em": "2026-12-23T20:00:00+00:00"}
    for jogos in ({1: _jogo(velho)}, {1: _jogo(None)}):
        lido = comparar(_bilhete(_selecao()), jogos, AGORA)
        assert not lido["conferido"] and lido["chance"] == 0.5
    # Sem o jogo, ou sem o numero dele, fica a chance guardada.
    assert comparar(_bilhete(_selecao()), {}, AGORA)["chance"] == 0.4
    sem_escanteio = {1: _jogo(escanteios_over_9_5=None)}
    composta = _selecao(chave="home_win+escanteios_over_9_5", prob=0.2)
    assert comparar(_bilhete(composta), sem_escanteio, AGORA)["chance"] == 0.2


def test_selecao_anulada_sai_da_conta():
    b = _bilhete(_selecao(1), _selecao(2, situacao="anulada"))
    lido = comparar(b, {1: _jogo()}, AGORA)
    assert lido["conferido"] and lido["chance"] == 0.5


def test_jogo_rolando_ou_bilhete_decidido_nao_compara():
    rolando = _bilhete(_selecao(inicio="2026-12-24T11:30:00Z"))
    lido = comparar(rolando, {1: _jogo()}, AGORA, 2)
    assert not lido["comparavel"] and "rolando" in lido["aviso"]
    bateu = {**_bilhete(_selecao()), "situacao": "bateu"}
    assert not comparar(bateu, {}, AGORA)["comparavel"]


def test_a_minima_arredonda_para_cima():
    """Na cotacao mostrada como minima, volta pelo menos o apostado."""
    for p in (0.3, 0.37, 0.61, 0.7, 0.87):
        jogo = {1: _jogo({**MERCADO, "home_win": p})}
        minima = comparar(_bilhete(_selecao()), jogo, AGORA)["minima"]
        assert comparar(_bilhete(_selecao()), jogo, AGORA, minima)["retorno"] >= 100
        assert minima - 1 / p < 0.01
