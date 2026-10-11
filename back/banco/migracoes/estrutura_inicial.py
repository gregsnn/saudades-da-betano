"""Passo 1: o banco como estava em 30/09/2026, antes das migracoes."""

import sqlite3

from .base import colunas, rodar

ESTRUTURA_DE_30_09_2026 = """
CREATE TABLE IF NOT EXISTS previsoes (
    fixture_id   INTEGER PRIMARY KEY,
    criado_em    TEXT NOT NULL,
    atualizado_em TEXT NOT NULL,
    data_jogo    TEXT NOT NULL,
    liga         TEXT,
    casa         TEXT,
    fora         TEXT,
    lambda_casa  REAL,
    lambda_fora  REAL,
    jogos_casa   REAL,
    jogos_fora   REAL,
    versao       TEXT,
    arbitro      TEXT,
    p_casa       REAL,
    p_empate     REAL,
    p_fora       REAL,
    p_over_1_5   REAL,
    p_over_2_5   REAL,
    p_over_3_5   REAL,
    p_btts       REAL,
    p_casa_marca REAL,
    p_fora_marca REAL,
    gols_casa    INTEGER,
    gols_fora    INTEGER
);

-- Liga, data e versao moram na previsao; repetir em cada mercado
-- triplicava o banco. WITHOUT ROWID guarda a linha dentro da chave.
CREATE TABLE IF NOT EXISTS mercados (
    fixture_id INTEGER NOT NULL,
    chave      TEXT NOT NULL,
    prob       REAL,
    bateu      INTEGER,
    PRIMARY KEY (fixture_id, chave)
) WITHOUT ROWID;

-- Os mercados conferidos ha mais de DIAS_DE_MERCADO_VIVO, compactados em
-- somas (compactar_mercados).
CREATE TABLE IF NOT EXISTS mercados_antigos (
    chave      TEXT NOT NULL,
    faixa      INTEGER NOT NULL,
    n          INTEGER NOT NULL,
    soma_prob  REAL NOT NULL,
    soma_bateu REAL NOT NULL,
    soma_brier REAL NOT NULL,
    soma_var   REAL NOT NULL,
    PRIMARY KEY (chave, faixa)
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS familias_antigas (
    familia        TEXT PRIMARY KEY,
    n              INTEGER NOT NULL,
    soma_prob      REAL NOT NULL,
    soma_bateu     REAL NOT NULL,
    soma_quadrados REAL NOT NULL
) WITHOUT ROWID;

-- Desfalques e escalacao como estavam antes do jogo: o FotMob so mostra
-- quem esta fora ANTES do apito.
CREATE TABLE IF NOT EXISTS antes_do_jogo (
    fixture_id INTEGER PRIMARY KEY,
    liga       TEXT,
    data_jogo  TEXT,
    visto_em   TEXT NOT NULL,
    desfalques TEXT,
    escalacao  TEXT
);

-- O jogo depois do apito, para rever na tela (o modal).
CREATE TABLE IF NOT EXISTS depois_do_jogo (
    fixture_id   INTEGER PRIMARY KEY,
    guardado_em  TEXT NOT NULL,
    lances       TEXT,
    estatisticas TEXT,
    escalacao    TEXT
);

CREATE TABLE IF NOT EXISTS bilhetes_automaticos (
    dia     TEXT NOT NULL,
    ordem   INTEGER NOT NULL,
    bilhete TEXT NOT NULL,
    PRIMARY KEY (dia, ordem)
);
"""


def estrutura_de_30_09_2026(conn: sqlite3.Connection) -> None:
    # Mercados no formato de antes de 27/09/2026 (8 colunas, com liga e data).
    if "liga" in colunas(conn, "mercados"):
        conn.execute("ALTER TABLE mercados RENAME TO mercados_velhos")
    rodar(conn, ESTRUTURA_DE_30_09_2026)
    if "mercados_velhos" in {n for (n,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'")}:
        conn.execute("INSERT INTO mercados SELECT fixture_id, chave, prob, bateu "
                     "FROM mercados_velhos")
        conn.execute("DROP TABLE mercados_velhos")
    # As colunas que entraram depois da tabela previsoes.
    existentes = colunas(conn, "previsoes")
    for coluna in ("versao", "arbitro", "extras", "escudo_casa", "escudo_fora"):
        if coluna not in existentes:
            conn.execute(f"ALTER TABLE previsoes ADD COLUMN {coluna} TEXT")
    # A aba Destaques, ate 27/09/2026: a tabela mercados confere tudo.
    conn.execute("DROP TABLE IF EXISTS entradas")
    conn.execute("DROP TABLE IF EXISTS entradas_velhas")
