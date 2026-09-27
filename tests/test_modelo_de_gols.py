"""
Testes do modelo de probabilidade: tudo deterministico, nenhuma chamada de rede.
"""

import math
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modelo import banco
from modelo import modelo_de_gols as previsao  # noqa: E402
from nucleo import poisson  # noqa: E402


def test_expected_goals_com_times_medianos_devolve_a_media_da_liga():
    medio = {
        "home_attack_strength": 1.0, "home_defense_strength": 1.0,
        "away_attack_strength": 1.0, "away_defense_strength": 1.0,
        "home_games": 10, "away_games": 10,
    }
    lh, la = previsao.expected_goals(medio, medio, 1.60, 1.20)

    assert lh == pytest.approx(1.60)
    assert la == pytest.approx(1.20)


def test_expected_goals_cruza_ataque_de_um_com_defesa_do_outro():
    # Ataque em casa 50% acima da media contra defesa que sofre 20% a mais.
    casa = {
        "home_attack_strength": 1.5, "home_defense_strength": 1.0,
        "home_games": 1000, "away_games": 1000,
    }
    fora = {
        "away_attack_strength": 1.0, "away_defense_strength": 1.2,
        "home_games": 1000, "away_games": 1000,
    }
    lh, la = previsao.expected_goals(casa, fora, 1.0, 1.0)

    # Com amostra grande o encolhimento some: 1.5 * 1.2 = 1.8.
    assert lh == pytest.approx(1.8, abs=0.02)
    assert la == pytest.approx(1.0, abs=0.02)


def test_probabilidades_de_resultado_somam_um():
    p = previsao.probabilities(1.7, 1.1)
    total = p["home_win"] + p["draw"] + p["away_win"]

    assert total == pytest.approx(1.0, abs=1e-6)


def test_over_2_5_bate_com_a_poisson_do_total():
    # A soma de duas Poisson independentes e uma Poisson da soma, entao da
    # para conferir o over por fora do modelo.
    lh, la = 1.5, 1.5
    p = previsao.probabilities(lh, la)

    total = lh + la
    under = sum(
        math.exp(-total) * total**k / math.factorial(k) for k in range(3)
    )
    assert p["over_2_5"] == pytest.approx(1 - under, abs=1e-6)
    assert p["under_2_5"] == pytest.approx(under, abs=1e-6)


def test_over_cresce_com_a_linha_mais_baixa():
    p = previsao.probabilities(1.4, 1.2)
    assert p["over_1_5"] > p["over_2_5"] > p["over_3_5"]


def test_btts_e_o_produto_de_cada_um_marcar():
    p = previsao.probabilities(1.9, 0.8)

    assert p["home_scores"] == pytest.approx(1 - math.exp(-1.9))
    assert p["away_scores"] == pytest.approx(1 - math.exp(-0.8))
    assert p["btts"] == pytest.approx(p["home_scores"] * p["away_scores"])


def test_clean_sheet_e_o_adversario_nao_marcar():
    p = previsao.probabilities(2.0, 0.5)

    # A casa fica com a rede zerada quando o visitante nao marca.
    assert p["home_clean_sheet"] == pytest.approx(math.exp(-0.5))
    assert p["away_clean_sheet"] == pytest.approx(math.exp(-2.0))


def test_placar_mais_provavel_de_jogo_truncado():
    p = previsao.probabilities(0.4, 0.3)
    topo = p["top_scores"][0]

    assert (topo["home"], topo["away"]) == (0, 0)
    assert len(p["top_scores"]) == 3


def test_matriz_de_placares_soma_praticamente_um():
    grid = poisson.matriz_de_placares(2.2, 1.6)
    total = sum(sum(linha) for linha in grid)

    assert total == pytest.approx(1.0, abs=1e-9)


def times_de_teste():
    base = {
        "league": "Liga Teste",
        "home_gf_per_game": 1.5, "away_gf_per_game": 1.1,
        "home_attack_strength": 1.0, "home_defense_strength": 1.0,
        "away_attack_strength": 1.0, "away_defense_strength": 1.0,
        "home_games": 10, "away_games": 10,
    }
    return pd.DataFrame([
        {**base, "team": "Time A"},
        {**base, "team": "Time B"},
    ])


def jogo(id_, casa, fora):
    return {
        "id": id_,
        "utcDate": "2026-09-25T18:00:00Z",
        "status": "TIMED",
        "competition": {"code": "XX"},
        "homeTeam": {"name": casa, "shortName": casa},
        "awayTeam": {"name": fora, "shortName": fora},
    }


def test_build_predictions_ignora_time_fora_da_base():
    previsoes, ignorados = previsao.build_predictions(
        times_de_teste(),
        [jogo(1, "Time A", "Time B"), jogo(2, "Time A", "Time Desconhecido")],
    )

    assert len(previsoes) == 1
    assert previsoes[0]["fixture_id"] == 1
    assert ignorados == ["Time A x Time Desconhecido"]


def test_build_predictions_carrega_o_tamanho_da_amostra():
    previsoes, _ = previsao.build_predictions(
        times_de_teste(), [jogo(1, "Time A", "Time B")]
    )
    p = previsoes[0]

    assert p["home_games"] == 10 and p["away_games"] == 10
    assert p["league"] == "Liga Teste"
    assert p["expected_total"] == pytest.approx(
        p["lambda_home"] + p["lambda_away"]
    )


def test_previsao_e_resultado_se_encontram_no_banco(tmp_path):
    db = tmp_path / "historico.db"
    previsoes, _ = previsao.build_predictions(
        times_de_teste(), [jogo(77, "Time A", "Time B")]
    )
    banco.guardar_previsoes(db, previsoes)

    atualizados = banco.conferir_previsoes(
        db, [{"fixture_id": 77, "home_goals": 2, "away_goals": 1}]
    )
    assert atualizados == 1

    # O mesmo resultado nao conta duas vezes na proxima rodada.
    assert banco.conferir_previsoes(
        db, [{"fixture_id": 77, "home_goals": 2, "away_goals": 1}]
    ) == 0

    faixas = banco.calibracao_medida(db, faixas=5)
    assert sum(f["jogos"] for f in faixas) == 1


def test_previsao_congela_depois_do_resultado(tmp_path):
    db = tmp_path / "historico.db"
    previsoes, _ = previsao.build_predictions(
        times_de_teste(), [jogo(88, "Time A", "Time B")]
    )
    banco.guardar_previsoes(db, previsoes)
    banco.conferir_previsoes(
        db, [{"fixture_id": 88, "home_goals": 0, "away_goals": 0}]
    )

    # Uma execucao posterior nao pode reescrever a previsao ja conferida.
    adulterada = [{**previsoes[0], "over_2_5": 0.99, "lambda_home": 9.9}]
    banco.guardar_previsoes(db, adulterada)

    import sqlite3
    guardado = sqlite3.connect(db).execute(
        "SELECT lambda_casa FROM previsoes WHERE fixture_id = 88"
    ).fetchone()[0]
    assert guardado == pytest.approx(previsoes[0]["lambda_home"])


def test_calibracao_sem_jogo_encerrado_volta_vazia(tmp_path):
    db = tmp_path / "historico.db"
    previsoes, _ = previsao.build_predictions(
        times_de_teste(), [jogo(1, "Time A", "Time B")]
    )
    banco.guardar_previsoes(db, previsoes)

    assert banco.calibracao_medida(db) == []


# --------------------------------------------------------------------------
# Leitura: a probabilidade comparada com o que a liga entrega de fato
# --------------------------------------------------------------------------


def jogos_da_liga(placares, liga="Liga Teste"):
    return [
        {"league": liga, "home_goals": gc, "away_goals": gf}
        for gc, gf in placares
    ]


def test_baseline_conta_a_frequencia_real_da_liga():
    base = previsao.league_baselines(
        jogos_da_liga([(2, 1), (0, 0), (1, 1), (3, 0)])
    )["Liga Teste"]

    assert base["matches"] == 4
    assert base["avg_goals"] == pytest.approx(2.0)
    assert base["over_2_5"] == pytest.approx(0.5)      # 3 e 3 gols
    assert base["btts"] == pytest.approx(0.5)          # 2-1 e 1-1
    assert base["home_scores"] == pytest.approx(0.75)


def test_baseline_ignora_jogo_sem_placar():
    linhas = jogos_da_liga([(1, 1)])
    linhas.append({"league": "Liga Teste", "home_goals": None, "away_goals": None})

    assert previsao.league_baselines(linhas)["Liga Teste"]["matches"] == 1


def test_confianca_cai_com_a_amostra():
    assert previsao.confidence(14, 13, 200)[0] == "alta"
    assert previsao.confidence(7, 9, 200)[0] == "media"
    assert previsao.confidence(3, 9, 200)[0] == "baixa"
    # Liga recem-comecada nao sustenta confianca alta nem com time rodado.
    assert previsao.confidence(14, 13, 40)[0] == "media"


def avaliar(prob_over, base_over):
    # over_0_5 e over_4_5 entram iguais ao proprio base: delta zero, para
    # nao disputar o destaque com o over_2_5 que o teste esta variando.
    probs = {
        "over_0_5": 0.9, "over_1_5": 0.8, "over_2_5": prob_over,
        "over_3_5": 0.3, "over_4_5": 0.15,
        "btts": 0.55, "home_scores": 0.8, "away_scores": 0.6,
    }
    base = {
        "over_0_5": 0.9, "over_1_5": 0.8, "over_2_5": base_over,
        "over_3_5": 0.3, "over_4_5": 0.15,
        "btts": 0.55, "home_scores": 0.8, "away_scores": 0.6,
        "matches": 200,
    }
    time = {"home_games": 12, "away_games": 12}
    return previsao.assess(probs, base, time, time, (1.4, 1.1), "A", "B")


def test_tag_sai_do_desvio_e_nao_do_numero_absoluto():
    # 58% de over e muito numa liga de 45% e rotina numa de 56%.
    assert avaliar(0.58, 0.45)["tag"] == "gols"
    assert avaliar(0.58, 0.56)["tag"] == "neutro"
    assert avaliar(0.38, 0.55)["tag"] == "poucos"


def test_destaque_escolhe_o_mercado_mais_fora_da_curva():
    leitura = avaliar(0.75, 0.50)

    assert leitura["highlight"]["market"] == "Mais de 2.5 gols"
    assert leitura["highlight"]["delta"] == pytest.approx(0.25)
    assert leitura["highlight"]["base"] == pytest.approx(0.50)


def test_explicacao_so_cita_quem_destoa_da_liga():
    casa = {
        "home_gf_per_game": 2.5, "home_ga_per_game": 1.1,   # 79% acima / na media
        "home_games": 12, "away_games": 12,
    }
    fora = {
        "away_gf_per_game": 1.1, "away_ga_per_game": 1.2,   # ambos na media
        "home_games": 12, "away_games": 12,
    }
    porques = previsao._drivers(casa, fora, 1.4, 1.1, "Casa FC", "Fora FC")

    assert len(porques) == 1
    assert porques[0].startswith("Casa FC marca 2.5 por jogo em casa")
    assert "acima da liga" in porques[0]


# --------------------------------------------------------------------------
# Peso por idade e metricas de acerto
# --------------------------------------------------------------------------


def test_sample_size_prefere_a_amostra_com_peso():
    time = {"home_games": 40, "home_games_eff": 12.5}
    assert previsao.sample_size(time, "home") == pytest.approx(12.5)

    # Sem a coluna ponderada, sobra a contagem crua.
    assert previsao.sample_size({"home_games": 40}, "home") == 40
    assert previsao.sample_size({}, "home") == 0


def test_confianca_olha_o_peso_e_nao_a_contagem():
    # 40 jogos antigos que pesam 4 nao sustentam confianca alta.
    assert previsao.confidence(4.0, 4.0, 300)[0] == "baixa"
    assert previsao.confidence(12.0, 11.0, 300)[0] == "alta"


def test_baseline_pesa_jogo_recente_mais_que_antigo():
    jogos = [
        {"league": "L", "home_goals": 3, "away_goals": 3, "weight": 1.0},
        {"league": "L", "home_goals": 0, "away_goals": 0, "weight": 0.1},
    ]
    base = previsao.league_baselines(jogos)["L"]

    # A contagem crua diria 50% de over; com peso, o 6-gols domina.
    assert base["matches"] == 2
    assert base["matches_eff"] == pytest.approx(1.1)
    assert base["over_2_5"] == pytest.approx(1 / 1.1, abs=1e-6)


def banco_com_resultados(tmp_path, casos):
    """casos = [(prob_over, gols_casa, gols_fora), ...]"""
    db = tmp_path / "historico.db"
    for i, (p_over, gc, gf) in enumerate(casos, start=1):
        banco.guardar_previsoes(db, [{
            "fixture_id": i, "utc_date": "2026-09-01T18:00:00Z",
            "league": "L", "home": "A", "away": "B",
            "lambda_home": 1.5, "lambda_away": 1.2,
            "home_games": 10, "away_games": 10,
            "home_win": 0.5, "draw": 0.25, "away_win": 0.25,
            "over_1_5": 0.8, "over_2_5": p_over, "over_3_5": 0.3,
            "btts": 0.5, "home_scores": 0.8, "away_scores": 0.6,
        }])
        banco.conferir_previsoes(
            db, [{"fixture_id": i, "home_goals": gc, "away_goals": gf}]
        )
    return db


def over(mercados):
    return next(m for m in mercados if m["mercado"] == "Mais de 2.5 gols")


def test_modelo_que_crava_certo_tem_brier_zero(tmp_path):
    db = banco_com_resultados(tmp_path, [
        (1.0, 2, 2),   # disse 100% de over e saiu over
        (0.0, 0, 0),   # disse 0% e nao saiu
    ])
    m = over(banco.acerto_do_modelo(db))

    assert m["jogos"] == 2
    assert m["brier"] == pytest.approx(0.0)
    assert m["ganho"] == pytest.approx(1.0)


def test_modelo_que_so_repete_a_media_tem_ganho_zero(tmp_path):
    # Metade dos jogos sai over, e o modelo diz 50% em todos: ele acerta a
    # media e nao agrega nada sobre o chute preguicoso.
    db = banco_com_resultados(tmp_path, [
        (0.5, 3, 0), (0.5, 0, 0), (0.5, 2, 2), (0.5, 1, 0),
    ])
    m = over(banco.acerto_do_modelo(db))

    assert m["taxa_real"] == pytest.approx(0.5)
    assert m["brier"] == pytest.approx(0.25)
    assert m["ganho"] == pytest.approx(0.0, abs=1e-9)


def test_modelo_pior_que_a_media_tem_ganho_negativo(tmp_path):
    db = banco_com_resultados(tmp_path, [
        (0.9, 0, 0), (0.9, 0, 0), (0.1, 3, 1), (0.1, 2, 2),
    ])
    m = over(banco.acerto_do_modelo(db))

    assert m["ganho"] < 0


def test_log_loss_nao_estoura_com_previsao_cravada(tmp_path):
    db = banco_com_resultados(tmp_path, [(1.0, 0, 0)])
    m = over(banco.acerto_do_modelo(db))

    # Cravar 100% e errar da uma punicao enorme, mas finita.
    assert math.isfinite(m["log_loss"])
    assert m["log_loss"] > 10


def test_scores_sem_jogo_encerrado_volta_vazio(tmp_path):
    db = tmp_path / "vazio.db"
    banco.guardar_previsoes(db, [])
    assert banco.acerto_do_modelo(db) == []


# --------------------------------------------------------------------------
# Tela de entradas
# --------------------------------------------------------------------------


def previsao_sintetica(**ajustes):
    p = {
        "fixture_id": 1,
        "utc_date": "2026-09-25T18:00:00Z",
        "league": "Liga Teste",
        "league_code": "XX",
        "home_short": "Casa FC",
        "away_short": "Fora FC",
        "expected_total": 2.6,
        "confidence": "alta",
        "confidence_text": "peso de 12 jogos no mando",
        "over_0_5": 0.93, "over_1_5": 0.78, "over_2_5": 0.55, "over_3_5": 0.30,
        "under_1_5": 0.22, "under_2_5": 0.45, "under_3_5": 0.70,
        "under_4_5": 0.88,
        "btts": 0.52, "btts_nao": 0.48,
        "home_scores": 0.82, "away_scores": 0.63,
        "home_clean_sheet": 0.37, "away_clean_sheet": 0.18,
        "home_win": 0.48, "draw": 0.26, "away_win": 0.26,
        "home_or_draw": 0.74, "no_draw": 0.74, "draw_or_away": 0.52,
        "base_completa": {"over_0_5": 0.90, "home_or_draw": 0.60},
    }
    p.update(ajustes)
    return p


def test_entries_corta_o_que_esta_abaixo_do_minimo():
    linhas = previsao.entries([previsao_sintetica()], minimo=0.80)
    chaves = {linha["mercado"] for linha in linhas}

    assert "Mais de 0.5 gols" in chaves                # 93%
    assert "Casa FC marca pelo menos 1 gol" in chaves  # 82%
    assert "Mais de 2.5 gols" not in chaves            # 55%
    assert all(linha["prob"] >= 0.80 for linha in linhas)


def test_entries_poe_o_nome_do_time_no_rotulo():
    linhas = previsao.entries([previsao_sintetica()], minimo=0.70)
    chaves = {linha["mercado"] for linha in linhas}

    assert "Casa FC ou Empate" in chaves
    assert "Fora FC marca pelo menos 1 gol" not in chaves  # 63%, cortado
    assert "{casa}" not in str(chaves)


def test_entries_compara_com_a_media_da_liga():
    linhas = previsao.entries([previsao_sintetica()], minimo=0.70)
    por_mercado = {linha["mercado"]: linha for linha in linhas}

    # Over 0.5 e quase certo em qualquer jogo: alta probabilidade, achado nenhum.
    assert por_mercado["Mais de 0.5 gols"]["delta"] == pytest.approx(0.03)
    # Dupla chance da casa e que foge do padrao.
    assert por_mercado["Casa FC ou Empate"]["delta"] == pytest.approx(0.14)


def test_entries_sem_baseline_deixa_a_comparacao_vazia():
    p = previsao_sintetica(base_completa={})
    linha = previsao.entries([p], minimo=0.90)[0]

    assert linha["base"] is None
    assert linha["delta"] is None


def test_entries_ordena_da_mais_provavel_para_a_menos():
    linhas = previsao.entries([previsao_sintetica()], minimo=0.70)
    probabilidades = [linha["prob"] for linha in linhas]

    assert probabilidades == sorted(probabilidades, reverse=True)


def test_entries_junta_varios_jogos():
    outro = previsao_sintetica(fixture_id=2, home_short="Time C",
                               away_short="Time D")
    linhas = previsao.entries([previsao_sintetica(), outro], minimo=0.90)

    assert {linha["fixture_id"] for linha in linhas} == {1, 2}


# --------------------------------------------------------------------------
# Os dois tempos
# --------------------------------------------------------------------------


def test_share_puxa_para_o_padrao_quando_faltam_gols():
    # Sem gol nenhum na amostra, so resta o padrao da liga.
    assert previsao._share(0.80, 0) == pytest.approx(previsao.SHARE_HT_PADRAO)
    # Com muitos gols, a fatia do proprio time domina.
    assert previsao._share(0.80, 500) == pytest.approx(0.80, abs=0.02)
    # Sem dado nenhum tambem cai no padrao.
    assert previsao._share(None, 100) == pytest.approx(previsao.SHARE_HT_PADRAO)


def test_half_time_lambdas_com_times_padrao():
    # Todo mundo no padrao: o primeiro tempo fica com a fatia da liga.
    time = {
        "home_gf_per_game": 1.5, "away_gf_per_game": 1.2,
        "home_games_eff": 20, "away_games_eff": 20,
    }
    ht_casa, ht_fora = previsao.half_time_lambdas(2.0, 1.0, time, time)

    assert ht_casa == pytest.approx(2.0 * previsao.SHARE_HT_PADRAO)
    assert ht_fora == pytest.approx(1.0 * previsao.SHARE_HT_PADRAO)


def test_time_que_marca_cedo_puxa_o_primeiro_tempo():
    cedo = {
        "home_gf_per_game": 2.0, "home_games_eff": 30,
        "gf_share_ht": 0.90, "ga_share_ht": 0.50,
    }
    normal = {
        "away_gf_per_game": 1.2, "away_games_eff": 30,
        "gf_share_ht": 0.44, "ga_share_ht": 0.44,
    }
    ht_cedo, _ = previsao.half_time_lambdas(2.0, 1.0, cedo, normal)
    ht_padrao, _ = previsao.half_time_lambdas(2.0, 1.0, normal, normal)

    assert ht_cedo > ht_padrao


def test_probabilidades_de_tempo_batem_com_a_poisson():
    p = previsao.half_time_probabilities(1.6, 1.2, 0.7, 0.5)

    assert p["ht_expected"] == pytest.approx(1.2)
    assert p["sh_expected"] == pytest.approx(1.6)      # 2.8 - 1.2
    assert p["ht_over_0_5"] == pytest.approx(1 - math.exp(-1.2))
    assert p["sh_over_0_5"] == pytest.approx(1 - math.exp(-1.6))
    assert p["ht_under_0_5"] == pytest.approx(math.exp(-1.2))
    assert p["gol_nos_dois_tempos"] == pytest.approx(
        p["ht_over_0_5"] * p["sh_over_0_5"]
    )


def test_segundo_tempo_nunca_fica_negativo():
    # Se a fatia do primeiro tempo engolir tudo, o segundo vai para um piso.
    p = previsao.half_time_probabilities(1.0, 1.0, 1.5, 1.5)
    assert p["sh_expected"] > 0


# --------------------------------------------------------------------------
# Combinadas
# --------------------------------------------------------------------------


def test_combinada_nao_e_a_multiplicacao_das_partes():
    lh, la = 1.83, 1.77
    grid = poisson.matriz_de_placares(lh, la)
    p = previsao.probabilities(lh, la)
    combos = previsao.combined_probabilities(grid)

    conjunta = combos["Mais de 2.5 gols e ambas equipes marcam"]
    produto = p["over_2_5"] * p["btts"]

    # Over e BTTS andam juntos: multiplicar subestima bastante.
    assert conjunta > produto + 0.05
    # E a conjunta nunca passa da menor das duas partes.
    assert conjunta <= min(p["over_2_5"], p["btts"]) + 1e-9


def test_combinada_soma_exatamente_as_celulas_certas():
    grid = poisson.matriz_de_placares(1.4, 1.1)
    n = len(grid)
    combos = previsao.combined_probabilities(grid)

    esperado = sum(
        grid[i][j] for i in range(n) for j in range(n)
        if i > j and j == 0
    )
    assert combos["{casa} vence sem levar gol"] == pytest.approx(esperado)


def test_baseline_das_combinadas_conta_jogos_reais():
    jogos = [
        {"league": "L", "home_goals": 2, "away_goals": 1},   # over 1.5 + btts
        {"league": "L", "home_goals": 3, "away_goals": 0},   # so over
        {"league": "L", "home_goals": 0, "away_goals": 0},   # nada
        {"league": "L", "home_goals": 1, "away_goals": 1},   # over 1.5 + btts
    ]
    base = previsao.combined_baselines(jogos)["L"]

    assert base["Mais de 1.5 gols e ambas equipes marcam"] == pytest.approx(0.5)
    assert base["{casa} vence sem levar gol"] == pytest.approx(0.25)


# --------------------------------------------------------------------------
# Incerteza
# --------------------------------------------------------------------------


def test_erro_relativo_cai_quando_ha_mais_gols_na_amostra():
    def time(jogos):
        return {
            "home_gf_per_game": 1.5, "home_ga_per_game": 1.2,
            "away_gf_per_game": 1.2, "away_ga_per_game": 1.5,
            "home_games_eff": jogos, "away_games_eff": jogos,
        }

    pouco = previsao.relative_error(time(3), time(3))[0]
    muito = previsao.relative_error(time(40), time(40))[0]

    assert pouco > muito
    # Quarenta jogos ainda tem incerteza, so que pequena.
    assert 0.05 < muito < 0.25


def test_faixa_contem_a_previsao_e_e_deterministica():
    iv1 = previsao.intervals(1.7, 1.2, 0.25, 0.30)
    iv2 = previsao.intervals(1.7, 1.2, 0.25, 0.30)
    p = previsao.probabilities(1.7, 1.2)

    assert iv1 == iv2, "rodar de novo tem que dar o mesmo intervalo"
    for chave in ("over_2_5", "btts", "home_win"):
        assert iv1[chave]["lo"] <= p[chave] <= iv1[chave]["hi"]


def test_amostra_maior_estreita_a_faixa():
    largo = previsao.intervals(1.7, 1.2, 0.60, 0.60)["over_2_5"]
    estreito = previsao.intervals(1.7, 1.2, 0.10, 0.10)["over_2_5"]

    assert largo["largura"] > estreito["largura"] * 2


# --------------------------------------------------------------------------
# Arbitros
# --------------------------------------------------------------------------


def jogos_de_arbitro(nome, placares, liga="Liga Teste"):
    return [
        {"league": liga, "home_goals": gc, "away_goals": gf, "referee": nome}
        for gc, gf in placares
    ]


def test_arbitro_com_poucos_jogos_fica_de_fora():
    linhas = jogos_de_arbitro("Fulano", [(1, 1)] * 9)
    assert previsao.referee_stats(linhas) == {}

    linhas = jogos_de_arbitro("Fulano", [(1, 1)] * 10)
    assert "Fulano" in previsao.referee_stats(linhas)


def test_arbitro_e_comparado_com_a_liga_dele_e_nao_com_as_outras():
    # Liga de muitos gols e liga de poucos, cada uma com o seu arbitro.
    linhas = (
        jogos_de_arbitro("Alemão", [(2, 2)] * 12, liga="Alta")
        + jogos_de_arbitro("Italiano", [(1, 1)] * 12, liga="Baixa")
    )
    fichas = previsao.referee_stats(linhas)

    # Na media bruta um apita 4 gols e o outro 2, mas cada um esta
    # exatamente na media da propria liga.
    assert fichas["Alemão"]["gols_por_jogo"] == pytest.approx(4.0)
    assert fichas["Italiano"]["gols_por_jogo"] == pytest.approx(2.0)
    assert fichas["Alemão"]["diferenca"] == pytest.approx(0.0)
    assert fichas["Italiano"]["diferenca"] == pytest.approx(0.0)
    assert not fichas["Alemão"]["fora_do_normal"]


def test_diferenca_pequena_nao_vira_destaque():
    # Liga com variacao real de gols e um arbitro so um pouco acima dela.
    liga = [(0, 0), (1, 0), (2, 1), (3, 2), (1, 1), (4, 0)] * 4
    linhas = jogos_de_arbitro("Comum", liga) + jogos_de_arbitro(
        "Outro", [(2, 1)] * 12
    )
    fichas = previsao.referee_stats(linhas)

    assert fichas["Comum"]["jogos"] == 24
    # O arbitro "Outro" apita sempre 3 gols; a liga inteira gira perto disso.
    assert abs(fichas["Outro"]["diferenca"]) < 1.0
    assert fichas["Outro"]["erro_padrao"] > 0


def test_arbitro_muito_fora_da_media_e_sinalizado():
    # A liga precisa ser grande, senao os proprios jogos do arbitro extremo
    # puxam a media contra a qual ele e comparado.
    liga = [
        {"league": "L", "home_goals": gc, "away_goals": gf}
        for gc, gf in [(1, 1), (2, 1), (1, 0)] * 100
    ]
    normais = jogos_de_arbitro("Normal", [(1, 1), (2, 1), (1, 0)] * 20, liga="L")
    extremo = jogos_de_arbitro("Extremo", [(5, 4)] * 11, liga="L")
    fichas = previsao.referee_stats(liga + normais + extremo)

    # Nove gols por jogo contra pouco mais de dois da liga: isso nao e acaso.
    assert fichas["Extremo"]["fora_do_normal"] is True
    assert fichas["Extremo"]["diferenca"] > 5
    # Quem apita na media da liga nao vira destaque.
    assert fichas["Normal"]["fora_do_normal"] is False


def test_jogo_sem_arbitro_ou_sem_placar_nao_entra():
    linhas = jogos_de_arbitro("Fulano", [(1, 1)] * 12)
    linhas.append({"league": "Liga Teste", "home_goals": 3, "away_goals": 3})
    linhas.append({
        "league": "Liga Teste", "home_goals": None, "away_goals": None,
        "referee": "Fulano",
    })

    fichas = previsao.referee_stats(linhas)
    assert fichas["Fulano"]["jogos"] == 12


def test_liga_do_arbitro_e_onde_ele_mais_apita():
    linhas = (
        jogos_de_arbitro("Viajante", [(1, 1)] * 11, liga="Casa")
        + jogos_de_arbitro("Viajante", [(2, 2)] * 2, liga="Visita")
    )
    fichas = previsao.referee_stats(linhas)

    assert fichas["Viajante"]["liga"] == "Casa"
    assert fichas["Viajante"]["jogos"] == 13


def test_arbitro_preenche_depois_sem_mexer_na_previsao(tmp_path):
    db = tmp_path / "historico.db"
    previsoes, _ = previsao.build_predictions(
        times_de_teste(), [jogo(99, "Time A", "Time B")]
    )
    banco.guardar_previsoes(db, previsoes)

    # Primeiro chega o resultado, ainda sem arbitro.
    banco.conferir_previsoes(
        db, [{"fixture_id": 99, "home_goals": 2, "away_goals": 0}]
    )
    # Depois a fonte informa quem apitou.
    banco.conferir_previsoes(
        db,
        [{
            "fixture_id": 99, "home_goals": 2, "away_goals": 0,
            "referee": "Fulano de Tal",
        }],
    )

    import sqlite3
    linha = sqlite3.connect(db).execute(
        "SELECT arbitro, gols_casa, lambda_casa FROM previsoes "
        "WHERE fixture_id = 99"
    ).fetchone()

    assert linha[0] == "Fulano de Tal"
    assert linha[1] == 2
    # A previsao em si continua intacta.
    assert linha[2] == pytest.approx(previsoes[0]["lambda_home"])


# --------------------------------------------------------------------------
# Torneios continentais: o mesmo time em mais de uma competicao
# --------------------------------------------------------------------------


def linha_de_time(nome, liga, jogos, ataque=1.0):
    return {
        "team": nome, "league": liga,
        "games_eff": jogos, "home_games_eff": jogos / 2,
        "away_games_eff": jogos / 2,
        "home_gf_per_game": 1.5, "away_gf_per_game": 1.1,
        "home_attack_strength": ataque, "home_defense_strength": 1.0,
        "away_attack_strength": ataque, "away_defense_strength": 1.0,
    }


def test_usa_a_linha_com_mais_jogos_quando_a_competicao_tem_pouca():
    nacional = linha_de_time("Flamengo", "Brasileirão", 30, ataque=1.4)
    continental = linha_de_time("Flamengo", "Libertadores", 4, ataque=0.6)

    escolhida = previsao.melhor_linha([continental, nacional], "Libertadores")
    assert escolhida["league"] == "Brasileirão"
    assert escolhida["home_attack_strength"] == 1.4


def test_usa_a_linha_da_propria_competicao_quando_ela_ja_tem_amostra():
    nacional = linha_de_time("Flamengo", "Brasileirão", 30)
    # 20 jogos de Libertadores = 10 em casa, acima do minimo.
    continental = linha_de_time("Flamengo", "Libertadores", 20, ataque=0.6)

    escolhida = previsao.melhor_linha([continental, nacional], "Libertadores")
    assert escolhida["league"] == "Libertadores"


def test_torneio_continental_usa_a_liga_nacional_mesmo_com_amostra():
    nacional = linha_de_time("Arsenal", "Premier League", 30, ataque=1.4)
    # 20 jogos de Champions = 10 em casa: numa liga comum, bastaria.
    continental = linha_de_time("Arsenal", "UEFA Champions League", 20, ataque=0.6)

    escolhida = previsao.melhor_linha(
        [continental, nacional], "UEFA Champions League"
    )
    assert escolhida["league"] == "Premier League"


def test_time_so_com_linha_continental_ainda_e_previsto():
    continental = linha_de_time("Sabah FK", "UEFA Champions League", 6)
    escolhida = previsao.melhor_linha([continental], "UEFA Champions League")
    assert escolhida["league"] == "UEFA Champions League"


def test_jogo_entre_campeonatos_diferentes_e_marcado_e_perde_confianca():
    times = pd.DataFrame([
        linha_de_time("Time A", "Liga Alfa", 40),
        linha_de_time("Time B", "Liga Beta", 40),
    ])
    partida = jogo(1, "Time A", "Time B")
    partida["competition"] = {"code": "CL", "name": "UEFA Champions League"}

    previsoes, _ = previsao.build_predictions(
        times, [partida], {"UEFA Champions League": {"matches": 200}}
    )
    p = previsoes[0]

    assert p["competicao_mista"] is True
    assert p["league"] == "UEFA Champions League"
    assert p["liga_da_casa"] == "Liga Alfa"
    assert p["liga_do_visitante"] == "Liga Beta"
    # Com amostra grande a confianca seria alta; cruzar ligas derruba.
    assert p["confidence"] == "media"
    assert "campeonatos diferentes" in p["confidence_text"]


def test_jogo_dentro_da_mesma_competicao_nao_e_marcado():
    times = pd.DataFrame([
        linha_de_time("Time A", "Liga Alfa", 40),
        linha_de_time("Time B", "Liga Alfa", 40),
    ])
    partida = jogo(1, "Time A", "Time B")
    partida["competition"] = {"code": "XX", "name": "Liga Alfa"}

    previsoes, _ = previsao.build_predictions(
        times, [partida], {"Liga Alfa": {"matches": 200}}
    )
    assert previsoes[0]["competicao_mista"] is False
    assert previsoes[0]["confidence"] == "alta"


# --------------------------------------------------------------------------
# Conferencia das entradas
# --------------------------------------------------------------------------


def test_todo_mercado_mostrado_sabe_se_conferir():
    chaves = {chave for _, _, chave in previsao.ENTRADAS}
    chaves |= {rotulo for rotulo, _ in previsao.COMBINADAS}

    faltando = chaves - set(previsao.VERIFICADORES)
    assert not faltando, f"mercados sem verificador: {faltando}"


def test_verificadores_leem_o_placar_certo():
    v = previsao.VERIFICADORES
    # 3 a 1, sendo 1 a 0 no primeiro tempo.
    placar = (3, 1, 1, 0)

    assert v["over_2_5"](*placar) is True
    assert v["under_2_5"](*placar) is False
    assert v["btts"](*placar) is True
    assert v["home_win"](*placar) is True
    assert v["away_clean_sheet"](*placar) is False
    assert v["ht_over_0_5"](*placar) is True
    assert v["ht_over_1_5"](*placar) is False
    # Segundo tempo: 2 a 1, entao saiu gol nos dois tempos.
    assert v["sh_over_1_5"](*placar) is True
    assert v["gol_nos_dois_tempos"](*placar) is True
    assert v["Mais de 2.5 gols e ambas equipes marcam"](*placar) is True


def test_mercado_de_tempo_sem_placar_do_intervalo_fica_indefinido():
    assert previsao.VERIFICADORES["ht_over_0_5"](2, 1, None, None) is None
    assert previsao.VERIFICADORES["over_2_5"](2, 1, None, None) is True


def entradas_de_teste(fixture_id=1):
    return [
        {
            "fixture_id": fixture_id, "chave": "over_2_5",
            "mercado": "Mais de 2.5 gols", "familia": "Total de Gols",
            "prob": 0.75, "base": 0.5, "delta": 0.25,
        },
        {
            "fixture_id": fixture_id, "chave": "btts",
            "mercado": "Ambas equipes marcam", "familia": "Quem marca",
            "prob": 0.65, "base": 0.55, "delta": 0.10,
        },
        {
            "fixture_id": fixture_id, "chave": "ht_over_0_5",
            "mercado": "Mais de 0.5 gols no 1º tempo",
            "familia": "Total de Gols - 1º Tempo",
            "prob": 0.80, "base": 0.60, "delta": 0.20,
        },
    ]


def test_entrada_e_conferida_contra_o_placar(tmp_path):
    db = tmp_path / "historico.db"
    banco.guardar_entradas(db, entradas_de_teste())

    conferidas = banco.conferir_entradas(db, [{
        "fixture_id": 1, "home_goals": 3, "away_goals": 1,
        "home_goals_ht": 1, "away_goals_ht": 0,
    }])
    assert conferidas == 3

    import sqlite3
    resultados = dict(sqlite3.connect(db).execute(
        "SELECT chave, bateu FROM entradas"
    ).fetchall())
    assert resultados == {"over_2_5": 1, "btts": 1, "ht_over_0_5": 1}


def test_entrada_que_nao_bateu_fica_marcada_como_zero(tmp_path):
    db = tmp_path / "historico.db"
    banco.guardar_entradas(db, entradas_de_teste())
    banco.conferir_entradas(db, [{
        "fixture_id": 1, "home_goals": 0, "away_goals": 0,
        "home_goals_ht": 0, "away_goals_ht": 0,
    }])

    import sqlite3
    resultados = dict(sqlite3.connect(db).execute(
        "SELECT chave, bateu FROM entradas"
    ).fetchall())
    assert resultados == {"over_2_5": 0, "btts": 0, "ht_over_0_5": 0}


def test_sem_placar_do_intervalo_a_entrada_de_tempo_fica_pendente(tmp_path):
    db = tmp_path / "historico.db"
    banco.guardar_entradas(db, entradas_de_teste())
    conferidas = banco.conferir_entradas(db, [{
        "fixture_id": 1, "home_goals": 3, "away_goals": 1,
    }])

    # As duas de placar final foram conferidas; a de primeiro tempo, nao.
    assert conferidas == 2
    import sqlite3
    pendente = sqlite3.connect(db).execute(
        "SELECT bateu FROM entradas WHERE chave = 'ht_over_0_5'"
    ).fetchone()[0]
    assert pendente is None


def test_entrada_conferida_nao_e_reescrita(tmp_path):
    db = tmp_path / "historico.db"
    banco.guardar_entradas(db, entradas_de_teste())
    banco.conferir_entradas(db, [{
        "fixture_id": 1, "home_goals": 3, "away_goals": 1,
        "home_goals_ht": 1, "away_goals_ht": 0,
    }])

    # Uma execucao posterior nao pode maquiar a probabilidade prometida.
    adulterada = [{**entradas_de_teste()[0], "prob": 0.99}]
    banco.guardar_entradas(db, adulterada)

    import sqlite3
    prob = sqlite3.connect(db).execute(
        "SELECT prob FROM entradas WHERE chave = 'over_2_5'"
    ).fetchone()[0]
    assert prob == pytest.approx(0.75)


def test_acerto_das_entradas_separa_por_faixa_e_por_tipo(tmp_path):
    db = tmp_path / "historico.db"
    # Duas entradas de 75% que batem e duas que nao.
    lote = []
    for i in range(4):
        lote.append({
            "fixture_id": i + 1, "chave": "over_2_5",
            "mercado": "Mais de 2.5 gols", "familia": "Total de Gols",
            "prob": 0.75, "base": 0.5, "delta": 0.25,
        })
    banco.guardar_entradas(db, lote)
    banco.conferir_entradas(db, [
        {"fixture_id": 1, "home_goals": 3, "away_goals": 1},
        {"fixture_id": 2, "home_goals": 2, "away_goals": 2},
        {"fixture_id": 3, "home_goals": 1, "away_goals": 0},
        {"fixture_id": 4, "home_goals": 0, "away_goals": 0},
    ])

    acerto = banco.acerto_das_entradas(db)
    assert acerto["total"] == 4
    faixa = next(f for f in acerto["faixas"] if f["faixa"] == "70% a 80%")
    assert faixa["entradas"] == 4
    assert faixa["previsto"] == pytest.approx(0.75)
    # Prometeu 75% e bateu metade: o painel estaria prometendo demais.
    assert faixa["bateu"] == pytest.approx(0.5)
    assert acerto["familias"][0]["familia"] == "Total de Gols"


def test_acerto_sem_entrada_conferida_volta_vazio(tmp_path):
    db = tmp_path / "historico.db"
    banco.guardar_entradas(db, entradas_de_teste())
    assert banco.acerto_das_entradas(db)["total"] == 0


# --------------------------------------------------------------------------
# Calibracao medida no backtest
# --------------------------------------------------------------------------


def test_calibracao_puxa_a_previsao_para_a_media_da_liga():
    # Mercado de gols: k baixo, entao a diferenca encolhe bastante.
    ajustado = previsao.calibrar("over_2_5", 0.70, 0.50)
    assert ajustado == pytest.approx(0.50 + 0.45 * 0.20)
    assert 0.50 < ajustado < 0.70

    # Mercado de resultado: a conviccao e legitima e sobrevive inteira.
    assert previsao.calibrar("home_win", 0.60, 0.44) == pytest.approx(0.60)


def test_calibracao_funciona_nos_dois_sentidos():
    # Abaixo da media tambem encolhe na direcao dela.
    assert previsao.calibrar("btts", 0.30, 0.55) == pytest.approx(
        0.55 + 0.35 * (0.30 - 0.55)
    )


def test_sem_referencia_da_liga_nada_e_ajustado():
    assert previsao.calibrar("over_2_5", 0.70, None) == 0.70
    # Mercado nao medido passa direto.
    assert previsao.calibrar("gol_nos_dois_tempos", 0.7, 0.5) == 0.7


def test_aplicar_calibracao_preserva_o_que_nao_e_probabilidade():
    probs = {
        "over_2_5": 0.70, "home_win": 0.60,
        "lambda_home": 1.8, "expected_total": 2.9,
        "top_scores": [{"home": 1, "away": 1, "p": 0.12}],
    }
    base = {"over_2_5": 0.50, "home_win": 0.44}
    saida = previsao.aplicar_calibracao(probs, base)

    assert saida["over_2_5"] < 0.70
    assert saida["home_win"] == pytest.approx(0.60)
    # Gols esperados e placares nao sao probabilidade e nao se mexem.
    assert saida["lambda_home"] == 1.8
    assert saida["top_scores"] == probs["top_scores"]


def test_sem_baseline_a_previsao_sai_intacta():
    probs = {"over_2_5": 0.70}
    assert previsao.aplicar_calibracao(probs, {}) == probs


def test_calibracao_do_1x2_continua_somando_um():
    """
    Regressao: achado ao vivo em Barca x Getafe. Time muito favorito tem
    empate cru baixo (times desiguais raramente empatam); a media da liga
    de empate e bem mais alta. Se "draw" calibrar com k diferente de
    home_win/away_win, o empate sobe sozinho e a soma dos tres estoura de 1
    - foi exatamente isso: 80% + 17% + 5% = 102%.
    """
    probs = previsao.probabilities(2.6, 0.5)  # jogo bem desigual
    base = {"home_win": 0.45, "draw": 0.27, "away_win": 0.28}  # media da liga

    calibrado = previsao.aplicar_calibracao(probs, base)

    soma = calibrado["home_win"] + calibrado["draw"] + calibrado["away_win"]
    assert soma == pytest.approx(1.0, abs=1e-6)


# --------------------------------------------------------------------------
# Backtest: a propriedade que nao pode falhar e nao olhar para o futuro
# --------------------------------------------------------------------------


def jogo_passado(dia, casa, fora, gc, gf, liga="Liga Teste"):
    from datetime import UTC, datetime, timedelta

    quando = datetime(2026, 1, 1, 18, tzinfo=UTC) + timedelta(days=dia)
    return {
        "league": liga,
        "date": quando.isoformat().replace("+00:00", "Z"),
        "home": casa, "away": fora,
        "home_goals": gc, "away_goals": gf,
        "home_goals_ht": 0, "away_goals_ht": 0,
        "fixture_id": dia * 100 + hash((casa, fora)) % 100,
    }


def test_o_jogo_previsto_nao_entra_na_propria_previsao():
    from ferramentas import backtest

    base = backtest.Base()
    # Historico morno: todo mundo fazendo um gol em casa.
    for i in range(backtest.MIN_JOGOS_LIGA + 10):
        base.registrar("L", f"Casa{i % 5}", f"Fora{i % 5}", 1, 1)

    antes = base.prever("L", "Casa0", "Fora0")
    assert antes is not None

    # O massacre so pode influenciar a previsao do PROXIMO jogo.
    base.registrar("L", "Casa0", "Fora0", 7, 0)
    depois = base.prever("L", "Casa0", "Fora0")

    assert depois[0] > antes[0], (
        "registrar o jogo muda a base para o proximo, nunca para o atual"
    )
    assert depois[1] < antes[1], "levar zero tambem tem que contar"


def test_base_sem_historico_nao_arrisca_previsao():
    from ferramentas import backtest

    base = backtest.Base()
    assert base.prever("L", "A", "B") is None

    for i in range(backtest.MIN_JOGOS_LIGA):
        base.registrar("L", f"C{i}", f"F{i}", 1, 1)
    # A liga ja tem jogos, mas estes dois times nao.
    assert base.prever("L", "Novo", "Outro") is None


def test_peso_dos_jogos_cai_com_o_tempo():
    from datetime import UTC, datetime

    from ferramentas import backtest

    base = backtest.Base(meia_vida=30)
    inicio = datetime(2026, 1, 1, tzinfo=UTC)
    base.avancar_ate(inicio)
    base.registrar("L", "A", "B", 3, 0)

    peso_inicial = base.times[("L", "A")]["casa_w"]
    base.avancar_ate(datetime(2026, 1, 31, tzinfo=UTC))
    peso_um_mes_depois = base.times[("L", "A")]["casa_w"]

    # Meia-vida de 30 dias: um mes depois o jogo vale metade.
    assert peso_um_mes_depois == pytest.approx(peso_inicial / 2, rel=0.02)


def test_backtest_avalia_o_que_tem_historico_e_ignora_o_resto():
    from ferramentas import backtest

    jogos = []
    dia = 0
    # Historico suficiente para a liga e para os dois times do ultimo jogo.
    for _rodada in range(12):
        for par in (("A", "B"), ("C", "D"), ("E", "F")):
            jogos.append(jogo_passado(dia, par[0], par[1], 2, 1))
            jogos.append(jogo_passado(dia + 1, par[1], par[0], 1, 1))
            dia += 2

    avaliados = backtest.rodar(jogos)

    # Os primeiros jogos nao tinham base; os ultimos tinham.
    assert 0 < len(avaliados) < len(jogos)
    assert all("probs" in a and "resultado" in a for a in avaliados)
    # A ordem cronologica e respeitada.
    datas = [a["data"] for a in avaliados]
    assert datas == sorted(datas)


# --------------------------------------------------------------------------
# Forca por maxima verossimilhanca, encaixada em build_predictions
# --------------------------------------------------------------------------
#
# O que mais importa: dois times com a mesma razao simples de gols (mesmo
# attack_strength na tabela) mas historico contra adversarios de forca
# diferente tem que receber lambda DIFERENTE quando `games` esta disponivel
# - e sem `games`, o comportamento de sempre (razao simples) continua.


def _quadro_com_forca_de_adversario():
    """
    M1..M4 jogam entre si com placar variado. F perde bastante deles; S
    ganha bastante. Estrela so joga contra F e Zebra so joga contra S, os
    dois fazendo a MESMA media de gols - o suficiente para o MLE ter amostra
    (>60 jogos, >6 times) e para o efeito de forca do adversario aparecer.
    """
    linhas = []
    fid = 0
    dia = pd.Timestamp("2026-01-01", tz="UTC")

    def _add(casa, fora, gc, gf):
        nonlocal fid, dia
        for time, venue, gf_, ga_ in (
            (casa, "Home", gc, gf), (fora, "Away", gf, gc)
        ):
            linhas.append({
                "fixture_id": fid, "league": "Liga Teste", "date": dia,
                "team": time, "venue": venue, "gf": gf_, "ga": ga_,
            })
        fid += 1
        dia += pd.Timedelta(days=1)

    medios = ["M1", "M2", "M3", "M4"]
    placares = [(1, 1), (2, 1), (0, 1), (1, 0), (2, 2), (1, 2)]
    i = 0
    for _ in range(3):
        for a in medios:
            for b in medios:
                if a != b:
                    gc, gf = placares[i % len(placares)]
                    _add(a, b, gc, gf)
                    i += 1

    placares_f = [(0, 2), (1, 3), (0, 3), (1, 2)]
    placares_s = [(3, 0), (2, 0), (3, 1), (2, 1)]
    for k, m in enumerate(medios * 3):
        gc, gf = placares_f[k % len(placares_f)]
        _add("F", m, gc, gf)
        _add(m, "F", gf, gc)
        gc, gf = placares_s[k % len(placares_s)]
        _add("S", m, gc, gf)
        _add(m, "S", gf, gc)

    placares_2_gols = [(2, 0), (2, 1), (3, 1), (2, 0), (1, 0), (3, 0)]
    for k in range(10):
        gc, gf = placares_2_gols[k % len(placares_2_gols)]
        _add("Estrela", "F", gc, gf)
        _add("Zebra", "S", gc, gf)

    return pd.DataFrame(linhas)


def _teams_com_forca_identica(*times):
    """Mesma razao simples para todos - qualquer diferenca na previsao com
    `games` tem que vir do MLE, nao da tabela."""
    base = {
        "league": "Liga Teste",
        "home_gf_per_game": 1.5, "away_gf_per_game": 1.1,
        "home_attack_strength": 1.0, "home_defense_strength": 1.0,
        "away_attack_strength": 1.0, "away_defense_strength": 1.0,
        "home_games": 20, "away_games": 20,
    }
    return pd.DataFrame([{**base, "team": t} for t in times])


def test_sem_games_a_previsao_e_a_razao_simples():
    previsoes, _ = previsao.build_predictions(
        _teams_com_forca_identica("Estrela", "Zebra"),
        [jogo(1, "Estrela", "Zebra")],
    )
    p = previsoes[0]
    # attack_strength identico dos dois lados -> lambda so difere pela
    # media casa/fora da liga, nao pela forca do adversario de cada um.
    assert p["lambda_home"] == pytest.approx(
        p["lambda_away"] * (1.5 / 1.1), rel=1e-6
    )


def test_com_games_o_mle_corrige_por_forca_do_adversario():
    """
    Estrela e Zebra tem a MESMA razao simples de gols na tabela (por
    construcao, em _teams_com_forca_identica) - sem `games`, a previsao
    entre eles seria simetrica. Com `games`, o MLE sabe que Zebra bateu
    adversario mais forte, e o lambda deixa de ser simetrico.
    """
    teams = _teams_com_forca_identica("Estrela", "Zebra", "F", "S",
                                       "M1", "M2", "M3", "M4")
    games = _quadro_com_forca_de_adversario()

    previsoes, _ = previsao.build_predictions(
        teams, [jogo(1, "Estrela", "Zebra")], games=games,
    )
    p = previsoes[0]

    sem_mle, _ = previsao.build_predictions(
        teams, [jogo(1, "Estrela", "Zebra")],
    )
    p_sem_mle = sem_mle[0]

    assert (p["lambda_home"], p["lambda_away"]) != (
        p_sem_mle["lambda_home"], p_sem_mle["lambda_away"]
    )
    # Zebra (fora) bateu adversario forte; Estrela (casa) bateu fraco. O
    # ataque da Zebra tem que ser avaliado como mais forte que o da Estrela.
    ajuste = previsao.ajustar_forcas_mle(
        games, previsao.league_bases(teams)
    )["Liga Teste"]
    ataque_estrela, _ = ajuste.forca("Estrela")
    ataque_zebra, _ = ajuste.forca("Zebra")
    assert ataque_zebra > ataque_estrela


def test_liga_sem_amostra_para_mle_cai_na_razao_simples():
    """Time B nao tem amostra nenhuma em `games` - o ajuste nao acontece
    para essa liga, e a previsao segue exatamente como sem `games`."""
    teams = times_de_teste()
    games = pd.DataFrame([{
        "fixture_id": 1, "league": "Liga Teste",
        "date": pd.Timestamp("2026-01-01", tz="UTC"),
        "team": "Time A", "venue": "Home", "gf": 1, "ga": 1,
    }, {
        "fixture_id": 1, "league": "Liga Teste",
        "date": pd.Timestamp("2026-01-01", tz="UTC"),
        "team": "Time B", "venue": "Away", "gf": 1, "ga": 1,
    }])

    com_games, _ = previsao.build_predictions(
        teams, [jogo(1, "Time A", "Time B")], games=games,
    )
    sem_games, _ = previsao.build_predictions(
        teams, [jogo(1, "Time A", "Time B")],
    )
    assert com_games[0]["lambda_home"] == pytest.approx(
        sem_games[0]["lambda_home"]
    )
    assert com_games[0]["lambda_away"] == pytest.approx(
        sem_games[0]["lambda_away"]
    )


@pytest.mark.parametrize("lc, lf, ec, ef", [
    (1.4, 1.1, 0.25, 0.30), (2.6, 0.5, 0.6, 0.4), (0.7, 0.8, 0.15, 0.9),
])
def test_faixa_em_lote_e_igual_a_laco_por_laco(lc, lf, ec, ef):
    em_lote = previsao.intervals(lc, lf, ec, ef)
    laco = previsao._intervals_em_python_puro(lc, lf, ec, ef)
    for chave, faixa in laco.items():
        assert em_lote[chave]["lo"] == pytest.approx(faixa["lo"], abs=1e-9)
        assert em_lote[chave]["hi"] == pytest.approx(faixa["hi"], abs=1e-9)


def test_regua_honesta_usa_a_taxa_historica_e_nao_a_da_rodada(tmp_path):
    # Rodada atipica: over em 3 de 4. O modelo disse a taxa de sempre (50%).
    db = banco_com_resultados(tmp_path, [
        (0.5, 3, 0), (0.5, 2, 1), (0.5, 2, 2), (0.5, 1, 0),
    ])
    injusta = over(banco.acerto_do_modelo(db))
    referencia = banco.taxas_de_referencia(
        [{"home_goals": 2, "away_goals": 1}, {"home_goals": 1, "away_goals": 0}]
    )
    honesta = over(banco.acerto_do_modelo(db, referencia=referencia))

    assert referencia["p_over_2_5"] == pytest.approx(0.5)
    assert injusta["ganho"] < 0          # o chute que ja sabia os 75%
    assert honesta["ganho"] == pytest.approx(0.0, abs=1e-9)
    assert honesta["chute"] == pytest.approx(0.5)


def test_taxas_de_referencia_ignora_jogo_sem_placar():
    assert banco.taxas_de_referencia([{"home_goals": None, "away_goals": None}]) == {}


def test_dias_a_conferir_pega_jogo_que_comecou_ha_horas(tmp_path):
    # O jogo comecou ha 6 horas, sem placar ainda no banco: o dia dele segue
    # na janela, para a proxima leitura do ao vivo ver o fim.
    from datetime import UTC, datetime, timedelta

    db = tmp_path / "h.db"
    agora = datetime(2026, 9, 27, 2, 30, tzinfo=UTC)
    comecou = (agora - timedelta(hours=6)).isoformat().replace("+00:00", "Z")
    conexao = banco._abrir(db)
    conexao.execute(
        "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo) "
        "VALUES (?, ?, ?, ?)", (3_000_000_001, comecou, comecou, comecou),
    )
    conexao.commit()
    conexao.close()
    assert banco.dias_com_jogo_a_conferir(db, 3_000_000_000, agora) == [
        datetime(2026, 9, 26).date()
    ]


def test_copa_do_brasil_divide_os_gols_pelo_mando_das_ligas():
    # A copa tem 2.0 gols por jogo, divididos 1.1 x 0.9 (mando fraco, do
    # chaveamento). As ligas dos dois dividem 1.5 x 1.0: o jogo fica com os
    # 2.0 gols da copa, na proporcao 1.5:1.0.
    bases = {
        "Copa do Brasil": (1.1, 0.9),
        "Campeonato Brasileiro Série A": (1.5, 1.0),
        "Brasileirão Série B": (1.2, 0.8),
    }
    casa, fora = previsao.bases_do_jogo(
        bases, "Copa do Brasil",
        "Campeonato Brasileiro Série A", "Brasileirão Série B",
    )
    assert casa + fora == pytest.approx(2.0)
    assert casa / fora == pytest.approx(1.5)


def test_continental_e_liga_seguem_com_o_mando_da_propria_competicao():
    bases = {"Copa Libertadores": (1.3, 0.9), "Campeonato Argentino": (1.2, 1.0)}
    assert previsao.bases_do_jogo(
        bases, "Copa Libertadores", "Campeonato Argentino", "Campeonato Argentino"
    ) == (1.3, 0.9)
    # Competicao sem amostra: a liga do mandante, como antes.
    assert previsao.bases_do_jogo(
        bases, "Copa do Brasil", "Copa do Brasil", None
    ) == (1.35, 1.15)


def test_antes_do_jogo_guarda_ate_o_inicio_e_congela(tmp_path):
    import json

    db = tmp_path / "h.db"
    previsao_ = {"fixture_id": 1, "league": "X", "utc_date": "2099-01-01T16:00:00Z",
                 "desfalques": {"casa": [], "fora": [{"jogador": "A"}]},
                 "escalacao": None}
    banco.guardar_antes_do_jogo(db, [previsao_, {"fixture_id": 2}])
    previsao_["desfalques"] = {"casa": [], "fora": [{"jogador": "B"}]}
    banco.guardar_antes_do_jogo(db, [previsao_])
    conexao = banco._abrir(db)
    linhas = conexao.execute(
        "SELECT fixture_id, desfalques FROM antes_do_jogo"
    ).fetchall()
    assert [(i, json.loads(d)["fora"][0]["jogador"]) for i, d in linhas] == [(1, "B")]
    # Jogo que ja comecou: a ultima leitura de antes fica.
    conexao.execute("UPDATE antes_do_jogo SET data_jogo = '2000-01-01T00:00:00Z'")
    conexao.commit()
    conexao.close()
    previsao_["desfalques"] = {"casa": [], "fora": [{"jogador": "C"}]}
    banco.guardar_antes_do_jogo(db, [previsao_])
    conexao = banco._abrir(db)
    assert "B" in conexao.execute("SELECT desfalques FROM antes_do_jogo").fetchone()[0]
    conexao.close()


def test_jogo_com_lance_sem_nome_volta_para_a_fila(tmp_path):
    from datetime import UTC, datetime, timedelta

    from fontes import fonte_fotmob as fotmob

    db = tmp_path / "h.db"
    ontem = (datetime.now(UTC) - timedelta(days=1)).isoformat()[:19] + "Z"
    conexao = banco._abrir(db)
    for fid in (1, 2):
        conexao.execute(
            "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo,"
            " gols_casa, gols_fora) VALUES (?, 'x', 'x', ?, 1, 0)", (fid, ontem))
    conexao.commit()
    conexao.close()
    lance = {"tipo": "gol", "lado": "casa", "minuto": "85'", "placar": [1, 0]}
    banco.guardar_depois_do_jogo(db, {
        1: {"lances": [{**lance, "jogador": ""}]},
        2: {"lances": [{**lance, "jogador": "Tony Kaltack"}],
            "estatisticas": {"versao": fotmob.VERSAO_DO_RESUMO}},
    })
    assert banco.encerrados_sem_detalhe(db) == [1]


def test_resumo_de_versao_velha_volta_para_a_fila(tmp_path):
    from datetime import UTC, datetime, timedelta

    from fontes import fonte_fotmob as fotmob

    db = tmp_path / "h.db"
    ontem = (datetime.now(UTC) - timedelta(days=1)).isoformat()[:19] + "Z"
    conexao = banco._abrir(db)
    for fid in (1, 2):
        conexao.execute(
            "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo,"
            " gols_casa, gols_fora) VALUES (?, 'x', 'x', ?, 0, 0)", (fid, ontem))
    conexao.commit()
    conexao.close()
    banco.guardar_depois_do_jogo(db, {
        1: {"lances": [], "estatisticas": {"versao": 1}},
        2: {"lances": [], "estatisticas": {"versao": fotmob.VERSAO_DO_RESUMO}},
    })
    assert banco.encerrados_sem_detalhe(db) == [1]
