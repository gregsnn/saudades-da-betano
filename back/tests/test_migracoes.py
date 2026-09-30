import sqlite3

import pytest

from banco import conexao, migracoes


def _estrutura(caminho):
    conn = sqlite3.connect(caminho)
    try:
        return sorted(conn.execute(
            "SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL"
        ).fetchall())
    finally:
        conn.close()


def test_banco_novo_sai_na_ultima_versao(tmp_path):
    conn = conexao._abrir(tmp_path / "h.db")
    assert migracoes.versao(conn) == migracoes.MIGRACOES[-1][0]
    conn.close()


def test_abrir_de_novo_nao_refaz_nada(tmp_path):
    caminho = tmp_path / "h.db"
    conexao._abrir(caminho).close()
    antes = _estrutura(caminho)
    conn = sqlite3.connect(caminho)
    assert migracoes.migrar(conn) == 0
    conn.close()
    assert _estrutura(caminho) == antes


def test_os_numeros_sobem_de_um_em_um():
    assert [n for n, _, _ in migracoes.MIGRACOES] == list(
        range(1, len(migracoes.MIGRACOES) + 1))


def test_banco_de_antes_das_migracoes_fica_igual_a_um_novo(tmp_path):
    # Como era o banco em 30/09/2026: tabelas criadas ao abrir, sem
    # user_version, com mercados ainda no formato velho de 8 colunas.
    velho = tmp_path / "velho.db"
    conn = sqlite3.connect(velho)
    conn.executescript("""
        CREATE TABLE previsoes (fixture_id INTEGER PRIMARY KEY,
            criado_em TEXT NOT NULL, atualizado_em TEXT NOT NULL,
            data_jogo TEXT NOT NULL, liga TEXT, casa TEXT, fora TEXT,
            lambda_casa REAL, lambda_fora REAL, jogos_casa REAL,
            jogos_fora REAL, versao TEXT, arbitro TEXT, p_casa REAL,
            p_empate REAL, p_fora REAL, p_over_1_5 REAL, p_over_2_5 REAL,
            p_over_3_5 REAL, p_btts REAL, p_casa_marca REAL,
            p_fora_marca REAL, gols_casa INTEGER, gols_fora INTEGER);
        CREATE TABLE mercados (fixture_id INTEGER, chave TEXT, prob REAL,
            bateu INTEGER, liga TEXT, data_jogo TEXT, versao TEXT, faixa INTEGER);
        CREATE TABLE entradas (x);
        INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo)
            VALUES (7, 'a', 'a', '2026-09-01T15:00:00Z');
        INSERT INTO mercados VALUES (7, 'over_2_5', 0.6, 1, 'PL', 'd', 'v', 6);
    """)
    conn.close()

    conexao._abrir(velho).close()
    novo = tmp_path / "novo.db"
    conexao._abrir(novo).close()

    assert _estrutura(velho) == _estrutura(novo)
    conn = sqlite3.connect(velho)
    assert conn.execute("SELECT * FROM mercados").fetchall() == [
        (7, "over_2_5", 0.6, 1)]
    conn.close()


def test_passo_que_falha_desfaz_tudo_e_nao_avanca(tmp_path, monkeypatch):
    caminho = tmp_path / "h.db"
    monkeypatch.setattr(migracoes, "MIGRACOES", migracoes.MIGRACOES[:1])
    conexao._abrir(caminho).close()

    monkeypatch.setattr(migracoes, "MIGRACOES", [
        *migracoes.MIGRACOES,
        (2, "quebra no meio",
         "CREATE TABLE nova (x); INSERT INTO nao_existe VALUES (1);"),
    ])
    conn = sqlite3.connect(caminho)
    with pytest.raises(sqlite3.OperationalError):
        migracoes.migrar(conn)
    assert migracoes.versao(conn) == 1
    assert not conn.execute(
        "SELECT 1 FROM sqlite_master WHERE name = 'nova'").fetchone()
    conn.close()
