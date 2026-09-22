"""
Testes das partes puras do script: nenhuma chamada de rede.
Rodar: .venv\\Scripts\\python.exe -m pytest -q
"""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fontes import fonte_football_data_org as api  # noqa: E402
from modelo import tabela_de_times  # noqa: E402
from nucleo import opcoes  # noqa: E402
from saida import planilha  # noqa: E402


def make_fixture(fid, hg, ag, home="A", away="B", date="2026-08-01T00:00:00Z"):
    return {
        "id": fid,
        "utcDate": date,
        "score": {"fullTime": {"home": hg, "away": ag}},
        "homeTeam": {"id": hash(home) % 1000, "name": home},
        "awayTeam": {"id": hash(away) % 1000, "name": away},
    }


def test_fixtures_to_games_gera_duas_linhas_por_jogo():
    games = tabela_de_times.uma_linha_por_time([make_fixture(1, 2, 1)])
    assert len(games) == 2

    home, away = games
    assert (home["venue"], home["gf"], home["ga"]) == ("Home", 2, 1)
    assert (away["venue"], away["gf"], away["ga"]) == ("Away", 1, 2)
    assert home["total"] == away["total"] == 3


def test_fixtures_to_games_ignora_placar_ausente():
    assert tabela_de_times.uma_linha_por_time([make_fixture(1, None, None)]) == []
    assert tabela_de_times.uma_linha_por_time([make_fixture(1, 1, None)]) == []


def test_metrics_calcula_percentuais_como_fracao():
    df = pd.DataFrame({
        "gf": [2, 0, 1, 3],
        "ga": [1, 0, 1, 0],
        "total": [3, 0, 2, 3],
    })
    m = tabela_de_times.metricas(df)

    assert m["games"] == 4
    assert m["gf_per_game"] == pytest.approx(1.5)
    assert m["ga_per_game"] == pytest.approx(0.5)
    assert m["scored_pct"] == pytest.approx(0.75)      # 3 de 4 jogos
    assert m["conceded_pct"] == pytest.approx(0.5)
    assert m["over_1_5_pct"] == pytest.approx(0.75)    # total >= 2
    assert m["over_2_5_pct"] == pytest.approx(0.5)     # total >= 3, 2 de 4
    assert m["over_3_5_pct"] == pytest.approx(0.0)
    assert m["btts_pct"] == pytest.approx(0.5)


def test_metrics_vazio_devolve_zero_jogos_e_nan():
    m = tabela_de_times.metricas(pd.DataFrame({"gf": [], "ga": [], "total": []}))
    assert m["games"] == 0
    assert pd.isna(m["gf_per_game"])


def league_frame(league_id, gf_values):
    """Um time por valor de gf, todos com o mesmo numero de jogos."""
    rows = []
    for i, gf in enumerate(gf_values):
        rows.append({
            "league_id": league_id,
            "gf_per_game": gf,
            "last5_gf": gf,
            "scored_pct": min(gf / 3, 1.0),
            "ga_per_game": 1.0,
            "last5_ga": 1.0,
            "conceded_pct": 0.5,
            "total_goals_per_game": gf + 1,
            "over_1_5_pct": 0.5,
            "over_2_5_pct": 0.5,
            "over_3_5_pct": 0.2,
            "btts_pct": 0.5,
            "team": f"{league_id}{i}",
        })
    return pd.DataFrame(rows)


def test_scores_sao_normalizados_dentro_de_cada_liga():
    # Liga fraca e liga forte, escalas de gols bem diferentes.
    df = pd.concat(
        [league_frame("FRACA", [0.5, 1.0, 1.5]),
         league_frame("FORTE", [2.0, 3.0, 4.0])],
        ignore_index=True,
    )
    out = tabela_de_times.acrescentar_notas(df)

    for league in ("FRACA", "FORTE"):
        sub = out[out["league_id"] == league]
        # O pior e o melhor de cada liga ancoram a escala da propria liga.
        assert sub["attack_score"].min() == pytest.approx(0.0)
        assert sub["attack_score"].max() == pytest.approx(100.0)


def test_minmax_com_valores_iguais_devolve_50():
    s = pd.Series([2.0, 2.0, 2.0])
    assert tabela_de_times.normalizar(s).tolist() == [50.0, 50.0, 50.0]


def test_strength_gira_em_torno_de_um():
    games = pd.DataFrame({
        "league_id": ["PL"] * 4,
        "venue": ["Home", "Away", "Home", "Away"],
        "gf": [2, 1, 1, 0],   # media da liga = 1.0 gol por time por jogo
        "ga": [1, 2, 0, 1],
    })
    teams = pd.DataFrame({
        "league_id": ["PL", "PL"],
        "gf_per_game": [1.5, 0.5],
        "ga_per_game": [0.5, 1.5],
        "home_gf_per_game": [2.0, 1.0],
        "home_ga_per_game": [1.0, 0.0],
        "away_gf_per_game": [1.0, 0.0],
        "away_ga_per_game": [2.0, 1.0],
    })
    out = tabela_de_times.acrescentar_forcas(teams, games)

    assert out["attack_strength"].tolist() == [1.5, 0.5]
    assert out["defense_strength"].tolist() == [0.5, 1.5]
    # Media da liga = 1 gol por time, logo 2 gols por partida.
    assert out["league_goals_per_game"].tolist() == [2.0, 2.0]


def test_ordered_esconde_colunas_tecnicas():
    df = pd.DataFrame({
        "league_id": ["PL"],
        "team_id": [1],
        "team": ["A"],
        "league": ["Premier League"],
        "country": ["England"],
        "season": [2026],
        "games": [10],
        "gf_per_game": [1.5],
    })
    cols = planilha._com_identificacao_na_frente(df).columns.tolist()

    assert "league_id" not in cols
    assert "team_id" not in cols
    assert cols[:5] == ["league", "country", "season", "team", "games"]


def test_read_leagues_le_codigo_e_temporada(tmp_path, monkeypatch):
    f = tmp_path / "leagues.txt"
    f.write_text(
        "# comentario\n"
        "\n"
        "PL:2026\n"
        "bsa:2026   # minusculo e comentario na linha\n"
        "SA\n"
        "linha:invalida\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(opcoes, "ARQUIVO_DE_LIGAS", f)
    monkeypatch.setattr(opcoes, "TEMPORADA_ATUAL", 2025)

    assert api.ler_competicoes_escolhidas() == [
        ("PL", 2026), ("BSA", 2026), ("SA", 2025),
    ]


def test_read_leagues_sem_entrada_valida_aborta(tmp_path, monkeypatch):
    f = tmp_path / "leagues.txt"
    f.write_text("# so comentario\n", encoding="utf-8")
    monkeypatch.setattr(opcoes, "ARQUIVO_DE_LIGAS", f)

    with pytest.raises(SystemExit):
        api.ler_competicoes_escolhidas()


def test_build_team_table_separa_casa_e_fora(monkeypatch):
    monkeypatch.setattr(opcoes, "JOGOS_MINIMOS_POR_MANDO", 2)
    rows = []
    for i in range(4):
        rows.append({
            "league_id": "PL", "league": "Premier League", "country": "England",
            "season": 2026, "team_id": 1, "team": "A", "venue": "Home",
            "gf": 2, "ga": 0, "total": 2,
            "date": pd.Timestamp(f"2026-08-0{i + 1}", tz="UTC"),
        })
        rows.append({
            "league_id": "PL", "league": "Premier League", "country": "England",
            "season": 2026, "team_id": 1, "team": "A", "venue": "Away",
            "gf": 0, "ga": 2, "total": 2,
            "date": pd.Timestamp(f"2026-08-1{i + 1}", tz="UTC"),
        })

    out = tabela_de_times.montar(pd.DataFrame(rows))
    assert len(out) == 1

    team = out.iloc[0]
    assert team["games"] == 8
    assert team["home_gf_per_game"] == pytest.approx(2.0)
    assert team["away_gf_per_game"] == pytest.approx(0.0)
    assert team["season"] == 2026


def test_split_com_poucos_jogos_vira_nan(monkeypatch):
    monkeypatch.setattr(opcoes, "JOGOS_MINIMOS_POR_MANDO", 4)
    rows = [{
        "league_id": "PL", "league": "Premier League", "country": "England",
        "season": 2026, "team_id": 1, "team": "A", "venue": "Home",
        "gf": 2, "ga": 0, "total": 2,
        "date": pd.Timestamp("2026-08-01", tz="UTC"),
    }]

    team = tabela_de_times.montar(pd.DataFrame(rows)).iloc[0]
    # A contagem continua visivel; a media com 1 jogo, nao.
    assert team["home_games"] == 1
    assert pd.isna(team["home_gf_per_game"])


# --------------------------------------------------------------------------
# Peso por idade do jogo
# --------------------------------------------------------------------------


def test_metrics_sem_coluna_de_peso_trata_todos_igual():
    df = pd.DataFrame({"gf": [2, 0], "ga": [0, 0], "total": [2, 0]})
    m = tabela_de_times.metricas(df)

    assert m["gf_per_game"] == pytest.approx(1.0)
    assert m["games_eff"] == pytest.approx(2.0)


def test_metrics_pondera_pelo_peso_de_cada_jogo():
    # O 3-a-0 e recente (peso 1), o 0-a-0 e velho (peso 0.2).
    df = pd.DataFrame({
        "gf": [3, 0], "ga": [0, 0], "total": [3, 0], "w": [1.0, 0.2],
    })
    m = tabela_de_times.metricas(df)

    assert m["games"] == 2                                  # jogos de verdade
    assert m["games_eff"] == pytest.approx(1.2)             # peso somado
    assert m["gf_per_game"] == pytest.approx(3 / 1.2)
    assert m["over_2_5_pct"] == pytest.approx(1 / 1.2)
    assert m["scored_pct"] == pytest.approx(1 / 1.2)


def test_wmean_sem_peso_nenhum_devolve_nan():
    valores = pd.Series([1.0, 2.0])
    assert pd.isna(tabela_de_times.media_ponderada(valores, pd.Series([0.0, 0.0])))


def test_time_com_varias_temporadas_vira_uma_linha_so():
    linhas = []
    for temporada, peso in ((2026, 1.0), (2025, 0.5)):
        linhas.append({
            "league_id": "PL", "league": "Premier League", "country": "England",
            "season": temporada, "team_id": 1, "team": "A", "venue": "Home",
            "gf": 2, "ga": 1, "total": 3, "w": peso,
            "date": pd.Timestamp(f"{temporada}-08-01", tz="UTC"),
        })

    out = tabela_de_times.montar(pd.DataFrame(linhas))

    assert len(out) == 1
    time = out.iloc[0]
    assert time["games"] == 2
    assert time["games_eff"] == pytest.approx(1.5)
    # A temporada exibida e a mais recente da base.
    assert time["season"] == 2026


# --------------------------------------------------------------------------
# Gols por tempo
# --------------------------------------------------------------------------


def fixture_com_tempo(fid, hg, ag, hg_ht, ag_ht):
    f = make_fixture(fid, hg, ag)
    f["score"]["halfTime"] = {"home": hg_ht, "away": ag_ht}
    return f


def test_coleta_separa_o_placar_do_intervalo():
    casa, fora = tabela_de_times.uma_linha_por_time([fixture_com_tempo(1, 3, 1, 1, 0)])

    assert (casa["gf"], casa["gf_ht"], casa["ga_ht"]) == (3, 1, 0)
    assert (fora["gf"], fora["gf_ht"], fora["ga_ht"]) == (1, 0, 1)
    assert casa["total_ht"] == fora["total_ht"] == 1


def test_jogo_sem_placar_do_intervalo_fica_com_o_campo_vazio():
    casa, _ = tabela_de_times.uma_linha_por_time([make_fixture(1, 2, 0)])

    assert casa["gf_ht"] is None
    assert casa["total_ht"] is None


def test_metricas_de_tempo_ignoram_jogo_sem_intervalo():
    df = pd.DataFrame({
        "gf": [2, 4], "ga": [0, 0], "total": [2, 4],
        "gf_ht": [1, None], "ga_ht": [0, None], "total_ht": [1, None],
    })
    m = tabela_de_times.metricas_do_primeiro_tempo(df)

    # So o primeiro jogo tem placar do intervalo: as medias saem dele.
    assert m["ht_games"] == 1
    assert m["ht_gf_per_game"] == pytest.approx(1.0)
    assert m["gf_share_ht"] == pytest.approx(0.5)   # 1 de 2 gols


def test_share_de_tempo_mede_quando_o_time_faz_gol():
    # Seis gols no total, quatro deles antes do intervalo.
    df = pd.DataFrame({
        "gf": [3, 3], "ga": [1, 1], "total": [4, 4],
        "gf_ht": [2, 2], "ga_ht": [1, 0], "total_ht": [3, 2],
    })
    m = tabela_de_times.metricas_do_primeiro_tempo(df)

    assert m["gf_share_ht"] == pytest.approx(4 / 6)
    assert m["ga_share_ht"] == pytest.approx(0.5)
    assert m["over_0_5_ht_pct"] == pytest.approx(1.0)
    assert m["over_1_5_ht_pct"] == pytest.approx(1.0)


def test_sem_coluna_de_intervalo_as_metricas_de_tempo_ficam_vazias():
    df = pd.DataFrame({"gf": [1], "ga": [1], "total": [2]})
    m = tabela_de_times.metricas_do_primeiro_tempo(df)

    assert m["ht_games"] == 0
    assert pd.isna(m["ht_gf_per_game"])


# --------------------------------------------------------------------------
# misturar_xg_nos_jogos: aceita partidas ja buscadas
# --------------------------------------------------------------------------
#
# ajustes_de_estilo (deep completions) precisa das mesmas partidas da
# Understat que o xG usa. Sem o parametro `partidas`, cada um buscaria e
# casaria nome por conta propria - a mesma fonte, duas vezes por execucao.


def _games_de_um_jogo():
    return pd.DataFrame(tabela_de_times.uma_linha_por_time(
        [make_fixture(1, 2, 0, home="A", away="B", date="2026-08-01T00:00:00Z")]
    ))


def test_partidas_explicitas_nao_buscam_de_novo(monkeypatch):
    monkeypatch.setattr(
        tabela_de_times.fonte_de_xg, "carregar",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("buscou de novo")),
    )
    games, casados = tabela_de_times.misturar_xg_nos_jogos(
        _games_de_um_jogo(), partidas=[]
    )
    assert casados == 0
    assert "gf_modelo" in games.columns


def test_sem_partidas_busca_sozinho(monkeypatch):
    chamou = []
    monkeypatch.setattr(
        tabela_de_times.fonte_de_xg, "carregar",
        lambda *_a, **_k: chamou.append(1) or [],
    )
    tabela_de_times.misturar_xg_nos_jogos(_games_de_um_jogo())
    assert chamou == [1]
