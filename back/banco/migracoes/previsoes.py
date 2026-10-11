"""Passos 2 e 3: as previsoes na mesma forma em todo banco, e os indices delas."""


# A previsoes de um banco nascido antes de 22/09/2026 tem versao e arbitro
# no fim e jogos_casa/fora INTEGER; a de um banco novo, no meio e REAL.
# Ninguem le por posicao, mas o mesmo banco tem de ter a mesma forma em
# todo lugar: refeita na ordem de um banco novo, copiando pelo nome.
COLUNAS_DAS_PREVISOES = """
    fixture_id, criado_em, atualizado_em, data_jogo, liga, casa, fora,
    lambda_casa, lambda_fora, jogos_casa, jogos_fora, versao, arbitro,
    p_casa, p_empate, p_fora, p_over_1_5, p_over_2_5, p_over_3_5, p_btts,
    p_casa_marca, p_fora_marca, gols_casa, gols_fora, extras, escudo_casa,
    escudo_fora
"""


PREVISOES_NUMA_FORMA_SO = f"""
CREATE TABLE previsoes_nova (
    fixture_id    INTEGER PRIMARY KEY,
    criado_em     TEXT NOT NULL,
    atualizado_em TEXT NOT NULL,
    data_jogo     TEXT NOT NULL,
    liga          TEXT,
    casa          TEXT,
    fora          TEXT,
    lambda_casa   REAL,
    lambda_fora   REAL,
    jogos_casa    REAL,
    jogos_fora    REAL,
    versao        TEXT,
    arbitro       TEXT,
    p_casa        REAL,
    p_empate      REAL,
    p_fora        REAL,
    p_over_1_5    REAL,
    p_over_2_5    REAL,
    p_over_3_5    REAL,
    p_btts        REAL,
    p_casa_marca  REAL,
    p_fora_marca  REAL,
    gols_casa     INTEGER,
    gols_fora     INTEGER,
    extras        TEXT,
    escudo_casa   TEXT,
    escudo_fora   TEXT
);
INSERT INTO previsoes_nova ({COLUNAS_DAS_PREVISOES})
    SELECT {COLUNAS_DAS_PREVISOES} FROM previsoes;
DROP TABLE previsoes;
ALTER TABLE previsoes_nova RENAME TO previsoes;
"""


# As previsoes que faltam conferir (gols_casa NULL) sao poucas perto das
# conferidas: indice parcial, so delas. A data com substr(.., 1, 19), igual
# as consultas (o SQLite so usa indice de expressao com a mesma expressao).
# Mercados fica sem: 9 em 10 estao por conferir (os jogos futuros entram
# antes), o indice copiava a tabela (+2,5 MB no arquivo que sobe a cada 2
# horas) para poupar uma varredura de 36 ms (30/09/2026, 92 mil linhas).
INDICES = """
CREATE INDEX previsoes_a_conferir ON previsoes (fixture_id)
    WHERE gols_casa IS NULL;
CREATE INDEX previsoes_por_liga ON previsoes (liga);
CREATE INDEX previsoes_por_data ON previsoes (substr(data_jogo, 1, 19));
"""
