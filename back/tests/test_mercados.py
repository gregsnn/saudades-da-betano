"""
Todos os mercados, em todas as faixas de chance - não só as entradas de 70%.

O que mais importa testar aqui:

  * mercado de chance baixa também é guardado e conferido
  * depois do placar, o mercado congela (a previsão não se reescreve)
  * mercado de 1º/2º tempo sem placar do intervalo fica esperando, e não
    é conferido como errado - a não ser que o placar final já decida
  * o acerto por faixa de chance separa "dentro do esperado" de desvio
"""
import sqlite3

import pytest

import banco


def _previsao(fixture_id=1, **probs):
    base = {
        "fixture_id": fixture_id, "league": "Liga X",
        "utc_date": "2026-10-03T19:00:00Z", "versao": "teste",
        "home_win": 0.35, "draw": 0.30, "away_win": 0.35,
        "over_2_5": 0.45, "ht_over_0_5": 0.66,
        "combinadas": {"Mais de 2.5 gols e ambas equipes marcam": 0.28},
        "league_curto": "texto nao e mercado",
    }
    base.update(probs)
    return base


def _resultado(fixture_id, casa, fora, meio=(None, None)):
    return {"fixture_id": fixture_id, "home_goals": casa, "away_goals": fora,
            "home_goals_ht": meio[0], "away_goals_ht": meio[1]}


def _linhas(db):
    conn = sqlite3.connect(db)
    try:
        return dict(conn.execute("SELECT chave, bateu FROM mercados").fetchall())
    finally:
        conn.close()


def test_guarda_todo_mercado_com_qualquer_chance(tmp_path):
    db = tmp_path / "h.db"
    banco.guardar_mercados(db, [_previsao()])
    linhas = _linhas(db)
    assert {"home_win", "draw", "away_win", "over_2_5", "ht_over_0_5",
            "Mais de 2.5 gols e ambas equipes marcam"} <= set(linhas)
    assert "league_curto" not in linhas


def test_confere_inclusive_o_que_nao_era_entrada(tmp_path):
    db = tmp_path / "h.db"
    banco.guardar_mercados(db, [_previsao()])
    banco.conferir_mercados(db, [_resultado(1, 2, 1, meio=(1, 0))])
    linhas = _linhas(db)
    assert linhas["home_win"] == 1       # 35% e bateu
    assert linhas["draw"] == 0
    assert linhas["over_2_5"] == 1       # 45% e bateu
    assert linhas["ht_over_0_5"] == 1
    assert linhas["Mais de 2.5 gols e ambas equipes marcam"] == 1


def test_sem_placar_do_intervalo_o_mercado_do_tempo_espera(tmp_path):
    db = tmp_path / "h.db"
    banco.guardar_mercados(db, [_previsao()])
    banco.conferir_mercados(db, [_resultado(1, 2, 1)])
    linhas = _linhas(db)
    assert linhas["home_win"] == 1
    assert linhas["ht_over_0_5"] is None  # 2x1: o gol pode ter sido em qualquer tempo
    assert banco.acerto_dos_mercados(db)["pendentes"] == 1


def test_sem_placar_do_intervalo_o_final_que_decide_confere(tmp_path):
    # 03/10/2026, Suriname x Guatemala: 0x0 sem os numeros do intervalo, e o
    # "gol antes do intervalo" esperava para sempre.
    db = tmp_path / "h.db"
    banco.guardar_mercados(db, [_previsao()])
    banco.conferir_mercados(db, [_resultado(1, 0, 0)])
    assert _linhas(db)["ht_over_0_5"] == 0
    from modelo.modelo_de_gols import conferir_no_fim
    assert conferir_no_fim("ht_under_0_5", 0, 0) is True
    assert conferir_no_fim("sh_over_1_5", 1, 0) is False
    assert conferir_no_fim("gol_nos_dois_tempos", 1, 0) is False
    assert conferir_no_fim("ht_over_0_5", 1, 0) is None
    assert conferir_no_fim("ht_over_0_5", 1, 0, 1, 0) is True
    # Quem vence o 1o tempo: sem gol no jogo, o mandante nao venceu nele.
    assert conferir_no_fim("ht_home_win", 0, 2) is False
    assert conferir_no_fim("ht_home_win", 2, 1) is None
    assert conferir_no_fim("ht_home_win", 1, 2, 1, 0) is True
    assert conferir_no_fim("ht_under_1_5", 1, 0) is True


def test_acerto_so_dos_mercados_do_app(tmp_path):
    db = tmp_path / "h.db"
    banco.guardar_mercados(db, [_previsao(btts=0.5, ht_home_win=0.3)])
    banco.conferir_mercados(db, [_resultado(1, 2, 1, meio=(1, 0))])
    assert _linhas(db)["btts"] == 1     # segue conferido no banco
    chaves = {m["chave"] for m in banco.acerto_dos_mercados(db)["mercados"]}
    assert "btts" not in chaves and {"home_win", "ht_home_win"} <= chaves


def test_mercado_conferido_congela(tmp_path):
    db = tmp_path / "h.db"
    banco.guardar_mercados(db, [_previsao()])
    banco.conferir_mercados(db, [_resultado(1, 2, 1, meio=(1, 0))])
    banco.guardar_mercados(db, [_previsao(home_win=0.99)])
    conn = sqlite3.connect(db)
    prob = conn.execute(
        "SELECT prob FROM mercados WHERE chave = 'home_win'"
    ).fetchone()[0]
    conn.close()
    assert prob == pytest.approx(0.35)


def test_acerto_por_faixa_e_por_mercado(tmp_path):
    db = tmp_path / "h.db"
    # 100 jogos em que o mandante tinha 35% e venceu exatamente 35 vezes.
    previsoes = [_previsao(i) for i in range(100)]
    banco.guardar_mercados(db, previsoes)
    banco.conferir_mercados(db, [
        _resultado(i, 1, 0, meio=(0, 0)) if i < 35 else _resultado(i, 0, 1, meio=(0, 0))
        for i in range(100)
    ])
    acerto = banco.acerto_dos_mercados(db)
    mandante = next(m for m in acerto["mercados"] if m["chave"] == "home_win")
    assert mandante["jogos"] == 100
    assert mandante["aconteceu"] == pytest.approx(0.35)
    assert mandante["veredito"] == "dentro do esperado"
    # Empate: o modelo dizia 30% e nunca aconteceu - abaixo do previsto.
    empate = next(m for m in acerto["mercados"] if m["chave"] == "draw")
    assert empate["veredito"] == "abaixo do previsto"
    assert any(f["faixa"] == "30% a 40%" for f in acerto["faixas"])


def test_banco_vazio(tmp_path):
    acerto = banco.acerto_dos_mercados(tmp_path / "h.db")
    assert acerto == {"conferidos": 0, "pendentes": 0, "mercados": [], "faixas": []}


def test_banco_antigo_de_mercados_passa_para_o_formato_novo(tmp_path):
    import sqlite3

    db = tmp_path / "h.db"
    conn = sqlite3.connect(db)
    conn.execute("""CREATE TABLE mercados (
        fixture_id INTEGER NOT NULL, chave TEXT NOT NULL, liga TEXT, data_jogo TEXT,
        prob REAL, versao TEXT, criado_em TEXT NOT NULL, bateu INTEGER,
        PRIMARY KEY (fixture_id, chave))""")
    conn.execute("INSERT INTO mercados VALUES (1, 'btts', 'L', 'x', 0.5, 'v', 'x', 1)")
    conn.commit()
    conn.close()
    conn = banco._abrir(db)
    colunas = [c[1] for c in conn.execute("PRAGMA table_info(mercados)")]
    assert colunas == ["fixture_id", "chave", "prob", "bateu"]
    assert conn.execute("SELECT * FROM mercados").fetchall() == [(1, "btts", 0.5, 1)]
    conn.close()


def test_compactar_guarda_as_somas_e_poupa_os_bilhetes(tmp_path):
    from datetime import UTC, datetime

    from casos import bilhetes

    db = tmp_path / "h.db"
    conn = banco._abrir(db)
    for fid in (1, 2):
        conn.execute(
            "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo,"
            " gols_casa, gols_fora) VALUES (?, 'x', 'x', '2026-01-01T18:00:00Z', 2, 1)",
            (fid,))
    conn.commit()
    conn.close()
    banco.guardar_mercados(db, [{"fixture_id": f, "over_2_5": 0.6, "btts": 0.4}
                                for f in (1, 2)])
    banco.conferir_mercados(db, [{"fixture_id": f, "home_goals": 2, "away_goals": 1}
                                 for f in (1, 2)])
    antes = banco.acerto_dos_mercados(db)
    familias = bilhetes.calibracao(db)
    agora = datetime(2026, 9, 27, tzinfo=UTC)
    assert banco.compactar_mercados(db, protegidos={2}, agora=agora) == 2
    conn = banco._abrir(db)
    assert {f for (f,) in conn.execute("SELECT fixture_id FROM mercados")} == {2}
    conn.close()
    assert banco.acerto_dos_mercados(db) == antes
    assert bilhetes.calibracao(db) == familias


def test_intervalo_pelos_minutos_dos_gols_quando_a_fonte_nao_traz(tmp_path):
    db = tmp_path / "h.db"
    banco.guardar_mercados(db, [_previsao(7, ht_over_1_5=0.3)])
    conn = sqlite3.connect(db)
    with conn:
        for ordem, (minuto, casa, fora) in enumerate(
                [("25'", 0, 1), ("54'", 1, 1), ("90+2'", 2, 1)]):
            conn.execute("INSERT INTO lances (fixture_id, ordem, tipo, lado, minuto,"
                         " jogador, placar_casa, placar_fora) "
                         "VALUES (7, ?, 'gol', 'casa', ?, 'x', ?, ?)",
                         (ordem, minuto, casa, fora))
    conn.close()
    # 2x1 no fim e 1 gol antes do intervalo: nao teve 2 gols no 1o tempo.
    banco.conferir_mercados(db, [_resultado(7, 2, 1)])
    assert _linhas(db)["ht_over_1_5"] == 0
