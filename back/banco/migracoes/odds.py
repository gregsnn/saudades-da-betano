"""Passo 9: a media das odds das casas de cada jogo previsto."""

# Uma linha por jogo (23/12/2026), em tres momentos: a abertura, a ultima
# leitura antes do apito e o fechamento. As chances e os placares nao ficam
# aqui: saem destas odds (modelo/mercado.py). O id da BSD fica porque o
# fechamento chega depois do jogo, quando ele ja saiu dos proximos.
ODDS_DO_MERCADO = """
CREATE TABLE odds_do_mercado (
    fixture_id INTEGER PRIMARY KEY,
    id_bsd     INTEGER NOT NULL,
    data_jogo  TEXT NOT NULL,
    visto_em   TEXT NOT NULL,
    casas      INTEGER,
    casa       REAL, empate       REAL, fora       REAL,
    mais_2_5   REAL, menos_2_5    REAL,
    casa_abertura     REAL, empate_abertura    REAL, fora_abertura REAL,
    mais_2_5_abertura REAL, menos_2_5_abertura REAL,
    casa_fechamento     REAL, empate_fechamento    REAL, fora_fechamento REAL,
    mais_2_5_fechamento REAL, menos_2_5_fechamento REAL
) WITHOUT ROWID;
CREATE INDEX odds_por_id_bsd ON odds_do_mercado (id_bsd);
"""
