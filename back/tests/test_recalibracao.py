"""
Recalibracao automatica - o modelo remedindo a propria conviccao.

O que mais importa testar aqui:

  * modelo confiante demais e detectado, e o k do mercado DESCE (junto com
    o do mercado contrario)
  * modelo honesto nao e mexido - senao o ajuste viraria ruido
  * sem 500 previsoes da versao atual, nada acontece
  * o 1X2 so avisa, nunca ajusta
  * o fator chega de fato na previsao, e a versao gravada muda
"""
import math
import random
from datetime import date

import pandas as pd
import pytest

from casos import recalibracao as ajuste_guardado
from modelo import modelo_de_gols as previsao
from modelo import recalibracao
from modelo.gols.calibracao import aplicar_calibracao, deslocar

VERSAO = "teste-v1"
HOJE = date(2026, 9, 29)


def _conferidas(n, exagero, semente=1):
    """
    Previsoes de mais de 2.5 em que a chance real e a prevista encolhida:
    exagero > 1 = modelo confiante demais; exagero = 1 = honesto.
    """
    rng = random.Random(semente)
    saida = []
    for _ in range(n):
        prevista = rng.uniform(0.2, 0.8)
        logit = math.log(prevista / (1 - prevista)) / exagero
        real = 1 / (1 + math.exp(-logit))
        saiu_over = rng.random() < real
        gols = (2, 1) if saiu_over else (1, 0)
        saida.append({
            "versao": VERSAO, "gols_casa": gols[0], "gols_fora": gols[1],
            "p_over_2_5": prevista, "p_casa": 0.45, "p_empate": 0.27,
            "p_fora": 0.28,
        })
    return saida


def _linha(medicao, mercado):
    return next(m for m in medicao if m["mercado"] == mercado)


def test_regressao_acha_a_inclinacao_de_um_modelo_confiante_demais():
    pares = [(r["p_over_2_5"], 1.0 if r["gols_casa"] + r["gols_fora"] >= 3 else 0.0)
             for r in _conferidas(4000, exagero=1.5)]
    _, inclinacao, erro = recalibracao.regressao_logistica(pares)
    assert inclinacao == pytest.approx(1 / 1.5, abs=3 * erro)


def test_modelo_confiante_demais_tem_o_k_reduzido():
    medicao = recalibracao.medir(_conferidas(1500, exagero=1.6), VERSAO)
    over = _linha(medicao, "Mais de 2.5 gols")
    assert over["veredito"] == "confiante demais"
    assert over["ajustar"] is True

    ajuste = recalibracao.aplicar_medicao(
        medicao, {"fatores": {}}, previsao.CALIBRACAO, HOJE
    )
    assert ajuste["fatores"]["over_2_5"] < 1
    # O contrario anda junto.
    assert ajuste["fatores"]["under_2_5"] == pytest.approx(
        ajuste["fatores"]["over_2_5"]
    )
    assert "Mais de 2.5 gols" in ajuste["mercados"]


def test_modelo_honesto_nao_e_mexido():
    medicao = recalibracao.medir(_conferidas(1500, exagero=1.0), VERSAO)
    assert _linha(medicao, "Mais de 2.5 gols")["veredito"] == "calibrado"
    assert recalibracao.aplicar_medicao(
        medicao, {"fatores": {}}, previsao.CALIBRACAO, HOJE
    ) is None


def test_sem_amostra_suficiente_nada_acontece():
    medicao = recalibracao.medir(_conferidas(300, exagero=2.0), VERSAO)
    over = _linha(medicao, "Mais de 2.5 gols")
    assert over["veredito"].startswith("aguardando amostra (300/")
    assert over["ajustar"] is False


def test_so_conta_previsoes_da_versao_atual():
    medicao = recalibracao.medir(_conferidas(1500, exagero=1.6), "outra-versao")
    assert _linha(medicao, "Mais de 2.5 gols")["jogos"] == 0


def test_1x2_nunca_e_ajustado_sozinho():
    linhas = [
        {**r, "p_casa": 0.9, "p_empate": 0.05, "p_fora": 0.05}
        for r in _conferidas(1500, exagero=1.0)
    ]
    medicao = recalibracao.medir(linhas, VERSAO)
    for mercado in ("Vitória do mandante", "Empate", "Vitória do visitante"):
        assert _linha(medicao, mercado)["ajustar"] is False


def test_k_ajustado_fica_preso_nos_limites():
    medicao = [{"mercado": "x", "ajustar": True, "inclinacao": 0.01,
                "deslocamento": 0.0, "chaves": ["over_2_5"]}]
    ajuste = recalibracao.aplicar_medicao(medicao, {"fatores": {}}, previsao.CALIBRACAO,
                                          HOJE)
    k = previsao.CALIBRACAO["over_2_5"] * ajuste["fatores"]["over_2_5"]
    assert k == pytest.approx(recalibracao.K_MINIMO)


def test_ajuste_vai_e_volta_do_disco(tmp_path):
    caminho = tmp_path / "calibracao.json"
    assert ajuste_guardado.ler_ajuste(caminho) == {
        "quando": None, "fatores": {}, "deslocamentos": {}}
    # O arquivo de antes do deslocamento continua valendo.
    ajuste = {"quando": "2026-11-02", "fatores": {"btts": 0.8}}
    ajuste_guardado.gravar_ajuste(caminho, ajuste)
    assert ajuste_guardado.ler_ajuste(caminho) == {**ajuste, "deslocamentos": {}}


def _de_menos(n, quanto):
    """O modelo certo na inclinacao, mas dizendo `quanto` (no logit) de menos."""
    linhas = _conferidas(n, exagero=1.0)
    return [{**r, "p_over_2_5": deslocar(r["p_over_2_5"], -quanto)} for r in linhas]


def test_erro_de_nivel_que_a_inclinacao_nao_ve_e_corrigido():
    medicao = recalibracao.medir(_de_menos(3000, 0.2), VERSAO)
    over = _linha(medicao, "Mais de 2.5 gols")
    assert over["veredito"] == "promete de menos"
    assert over["ajustar"] is False  # o k fica como esta
    assert over["deslocamento"] == pytest.approx(0.2, abs=0.08)

    ajuste = recalibracao.aplicar_medicao(medicao, {}, previsao.CALIBRACAO, HOJE)
    assert ajuste["fatores"] == {}
    assert ajuste["deslocamentos"]["over_2_5"] == pytest.approx(over["deslocamento"])
    assert ajuste["deslocamentos"]["under_2_5"] == -ajuste["deslocamentos"]["over_2_5"]
    assert ajuste["mercados"] == ["Mais de 2.5 gols"]


def test_nivel_com_pouca_amostra_ou_diferenca_pequena_nao_mexe():
    assert recalibracao.erro_de_nivel([(0.50, 1.0)] * 52 + [(0.50, 0.0)] * 48) == 0.0
    assert recalibracao.erro_de_nivel(
        [(0.50, 1.0)] * 51_000 + [(0.50, 0.0)] * 49_000) == 0.0


def test_deslocamento_para_no_limite_e_nao_repete_o_ajuste():
    medicao = [{"mercado": "x", "ajustar": False, "deslocamento": 0.2,
                "chaves": ["over_2_5", "under_2_5"]}]
    ajuste = {"deslocamentos": {"over_2_5": 0.25, "under_2_5": -0.25}}
    novo = recalibracao.aplicar_medicao(medicao, ajuste, previsao.CALIBRACAO, HOJE)
    assert novo["deslocamentos"] == {
        "over_2_5": recalibracao.DESLOCAMENTO_MAXIMO,
        "under_2_5": -recalibracao.DESLOCAMENTO_MAXIMO}
    assert recalibracao.aplicar_medicao(
        medicao, novo, previsao.CALIBRACAO, HOJE) is None


def test_mercado_e_contrario_deslocados_somam_cem_por_cento():
    probs = aplicar_calibracao(
        {"over_2_5": 0.5, "under_2_5": 0.5, "home_win": 0.4}, {},
        {"deslocamentos": {"over_2_5": 0.2, "under_2_5": -0.2}})
    assert probs["over_2_5"] == pytest.approx(0.5498, abs=1e-4)
    assert probs["over_2_5"] + probs["under_2_5"] == pytest.approx(1)
    assert probs["home_win"] == 0.4


def test_fator_chega_na_previsao_e_muda_a_versao():
    linha = {
        "team": "A", "league": "L", "games_eff": 40, "home_games_eff": 20,
        "away_games_eff": 20, "home_gf_per_game": 1.5, "away_gf_per_game": 1.1,
        "home_attack_strength": 1.6, "home_defense_strength": 0.8,
        "away_attack_strength": 1.6, "away_defense_strength": 0.8,
    }
    times = pd.DataFrame([linha, {**linha, "team": "B", "home_attack_strength": 0.7,
                                  "away_attack_strength": 0.7}])
    jogo = {"id": 1, "utcDate": "2026-10-01T19:00:00Z", "homeTeam": {"name": "A"},
            "awayTeam": {"name": "B"}, "competition": {"code": "XX", "name": "L"}}
    base = {"L": {"matches": 200, "btts": 0.5, "over_2_5": 0.5}}

    sem, _ = previsao.montar_previsoes(times, [jogo], base)
    com, _ = previsao.montar_previsoes(
        times, [jogo], base,
        ajuste_de_calibracao={"quando": "2026-11-02", "fatores": {"btts": 0.5}},
    )
    # Fator 0,5: a distancia ate a media da liga cai pela metade.
    assert abs(com[0]["btts"] - 0.5) == pytest.approx(abs(sem[0]["btts"] - 0.5) / 2)
    assert com[0]["over_2_5"] == pytest.approx(sem[0]["over_2_5"])
    assert sem[0]["versao"] == previsao.MODEL_VERSION
    assert com[0]["versao"] == f"{previsao.MODEL_VERSION}+recal-2026-11-02"
    assert com[0]["versao"] == recalibracao.versao(
        previsao.MODEL_VERSION, {"quando": "2026-11-02"}
    )


def test_o_banco_entrega_as_colunas_que_a_recalibracao_mede(tmp_path):
    """
    Regressao (29/09/2026): a consulta das conferidas nao trazia p_casa_marca
    e p_fora_marca, e "O mandante marca" e "O visitante marca" ficavam com 0
    jogos na aba Desempenho, embora toda previsao tivesse o numero.
    """
    import banco

    db = tmp_path / "h.db"
    banco.guardar_previsoes(db, [{
        "fixture_id": 1, "utc_date": "2026-09-01T18:00:00Z",
        "league": "Liga", "home": "A", "away": "B",
        "lambda_home": 1.5, "lambda_away": 1.2, "home_games": 10, "away_games": 10,
        "home_win": 0.5, "draw": 0.25, "away_win": 0.25,
        "over_1_5": 0.8, "over_2_5": 0.6, "over_3_5": 0.3,
        "btts": 0.5, "home_scores": 0.8, "away_scores": 0.6,
    }])
    banco.conferir_previsoes(db, [{"fixture_id": 1, "home_goals": 2, "away_goals": 0}])
    [conferida] = banco.previsoes_conferidas(db)
    faltando = {coluna for coluna, *_ in recalibracao.MERCADOS} - set(conferida)
    assert faltando == set()
    medicao = recalibracao.medir([conferida], conferida["versao"])
    jogos = {linha["mercado"]: linha["jogos"] for linha in medicao}
    assert jogos["O mandante marca"] == 1
    assert jogos["O visitante marca"] == 1
