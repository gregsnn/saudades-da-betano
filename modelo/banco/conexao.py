"""
Abrir o banco e a estrutura das tabelas: previsoes, mercados, o antes e o
depois de cada jogo. `_uma` e `_so_leitura` servem as consultas de quem so
le (a tela, os bilhetes).
"""

import sqlite3
from pathlib import Path

ESTRUTURA_DAS_PREVISOES = """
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
"""


def _abrir(db_path):
    conn = sqlite3.connect(db_path)
    conn.executescript(ESTRUTURA_DAS_PREVISOES)

    _migrar_mercados(conn)
    # A tabela das entradas destacadas (a aba Destaques, ate 27/09/2026): a
    # de mercados confere tudo, em todas as faixas.
    conn.executescript(
        "DROP TABLE IF EXISTS entradas; DROP TABLE IF EXISTS entradas_velhas;"
    )

    # Banco criado por uma versao anterior nao tem a coluna de versao.
    colunas = {linha[1] for linha in conn.execute("PRAGMA table_info(previsoes)")}
    for coluna, tipo in (("versao", "TEXT"), ("arbitro", "TEXT"), ("extras", "TEXT"),
                         ("escudo_casa", "TEXT"), ("escudo_fora", "TEXT")):
        if coluna not in colunas:
            conn.execute(f"ALTER TABLE previsoes ADD COLUMN {coluna} {tipo}")
    conn.commit()

    return conn


# --------------------------------------------------------------------------
# Todos os mercados, em todas as faixas de chance
# --------------------------------------------------------------------------
#
# Um modelo que acerta os 80% e erra os 40% continua errado, e so
# conferindo tudo da para ver. Aqui vai cada mercado de cada previsao, com
# qualquer chance, e cada um e conferido depois do jogo.

# So o que alguem le: liga, data e versao moram na previsao (tabela
# previsoes), e repetir em cada mercado triplicava o banco. WITHOUT ROWID
# guarda a linha dentro da chave primaria, sem um indice a mais.
ESTRUTURA_DOS_MERCADOS = """
CREATE TABLE IF NOT EXISTS mercados (
    fixture_id INTEGER NOT NULL,
    chave      TEXT NOT NULL,
    prob       REAL,
    bateu      INTEGER,
    PRIMARY KEY (fixture_id, chave)
) WITHOUT ROWID;

-- Os mercados conferidos ha mais de DIAS_DE_MERCADO_VIVO, compactados em
-- somas (compactar_mercados): o que a aba Desempenho e a calibracao por
-- familia precisam, sem uma linha por mercado.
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
"""


def _migrar_mercados(conn):
    """O banco com o formato antigo de mercados (8 colunas) passa para o novo."""
    colunas = {linha[1] for linha in conn.execute("PRAGMA table_info(mercados)")}
    if "liga" not in colunas:
        return
    conn.executescript("""
        ALTER TABLE mercados RENAME TO mercados_velhos;
        CREATE TABLE mercados (
            fixture_id INTEGER NOT NULL,
            chave      TEXT NOT NULL,
            prob       REAL,
            bateu      INTEGER,
            PRIMARY KEY (fixture_id, chave)
        ) WITHOUT ROWID;
        INSERT INTO mercados SELECT fixture_id, chave, prob, bateu FROM mercados_velhos;
        DROP TABLE mercados_velhos;
    """)


# --------------------------------------------------------------------------
# Desfalques e escalacao, como estavam antes do jogo
# --------------------------------------------------------------------------
#
# O FotMob so mostra quem esta fora ANTES do jogo: depois do apito a lista
# some da pagina. Sem guardar aqui, nunca vai dar para medir quanto um
# desfalque muda o placar - e so com essa medicao ele pode entrar no modelo.

ESTRUTURA_DO_ANTES_DO_JOGO = """
CREATE TABLE IF NOT EXISTS antes_do_jogo (
    fixture_id INTEGER PRIMARY KEY,
    liga       TEXT,
    data_jogo  TEXT,
    visto_em   TEXT NOT NULL,
    desfalques TEXT,
    escalacao  TEXT
);
"""


# --------------------------------------------------------------------------
# O jogo depois do apito: lances, estatisticas e escalacao
# --------------------------------------------------------------------------
#
# Para rever um jogo encerrado na tela (o modal), depois que ele sai da aba
# Ao vivo. Uma linha por jogo previsto, escrita uma vez.

ESTRUTURA_DO_DEPOIS_DO_JOGO = """
CREATE TABLE IF NOT EXISTS depois_do_jogo (
    fixture_id   INTEGER PRIMARY KEY,
    guardado_em  TEXT NOT NULL,
    lances       TEXT,
    estatisticas TEXT,
    escalacao    TEXT
);
"""


def enxugar_arquivo(db_path, fracao_vazia=0.2):
    """
    Devolve ao arquivo o espaco que as linhas apagadas deixaram. O SQLite
    guarda as paginas vazias para reusar, e o arquivo nao encolhe sozinho:
    em 27/09/2026, depois de converter mercados para o formato enxuto, eram
    1.891 de 2.621 paginas vazias - 10,7 MB que viravam 2,5 MB. E o tamanho
    do arquivo que sobe para o GitHub a cada execucao. Devolve True se enxugou.
    """
    conn = sqlite3.connect(db_path)
    try:
        paginas = conn.execute("PRAGMA page_count").fetchone()[0]
        vazias = conn.execute("PRAGMA freelist_count").fetchone()[0]
        if not paginas or vazias / paginas < fracao_vazia:
            return False
        conn.execute("VACUUM")
        return True
    finally:
        conn.close()


def _so_leitura(db_path):
    """O banco aberto so para ler (quem so le nunca trava quem grava)."""
    return sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)


def _uma(conn, sql, parametros):
    """Uma linha, ou None se nao ha ou a tabela ainda nao existe (banco velho)."""
    try:
        return conn.execute(sql, parametros).fetchone()
    except sqlite3.OperationalError:
        return None
