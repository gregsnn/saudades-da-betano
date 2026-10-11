"""Passo 4: os bilhetes automaticos em tabelas, nao em JSON."""

import re
import sqlite3

from .base import rodar

# Os bilhetes automaticos: de um JSON por linha para tabelas. Convertido
# pelo JSON do proprio SQLite, para o passo nao depender do Python de hoje.
BILHETES_EM_TABELAS = """
CREATE TABLE bilhetes (
    dia        TEXT NOT NULL,
    ordem      INTEGER NOT NULL,
    nome       TEXT,
    estrategia TEXT,
    tipo       TEXT,
    origem     TEXT,
    criado_em  TEXT,
    comentario TEXT,
    valor      REAL,
    PRIMARY KEY (dia, ordem)
) WITHOUT ROWID;

-- ao_vivo = 1: montada com o jogo rolando (minuto, placar e momento de
-- entao). aproximada nao nula: selecao combinada, com as partes na tabela
-- de baixo.
CREATE TABLE bilhete_selecoes (
    dia         TEXT NOT NULL,
    bilhete     INTEGER NOT NULL,
    ordem       INTEGER NOT NULL,
    fixture_id  INTEGER NOT NULL,
    chave       TEXT NOT NULL,
    jogo        TEXT,
    liga        TEXT,
    inicio      TEXT,
    mercado     TEXT,
    prob        REAL,
    escudo_casa TEXT,
    escudo_fora TEXT,
    ao_vivo     INTEGER NOT NULL DEFAULT 0,
    minuto      INTEGER,
    placar_casa INTEGER,
    placar_fora INTEGER,
    momento     TEXT,
    aproximada  INTEGER,
    PRIMARY KEY (dia, bilhete, ordem)
) WITHOUT ROWID;

CREATE TABLE bilhete_partes (
    dia     TEXT NOT NULL,
    bilhete INTEGER NOT NULL,
    selecao INTEGER NOT NULL,
    ordem   INTEGER NOT NULL,
    chave   TEXT NOT NULL,
    mercado TEXT,
    PRIMARY KEY (dia, bilhete, selecao, ordem)
) WITHOUT ROWID;

CREATE INDEX bilhete_selecoes_por_mercado ON bilhete_selecoes (fixture_id, chave);

INSERT INTO bilhetes
    SELECT dia, ordem, json_extract(bilhete, '$.nome'),
           json_extract(bilhete, '$.estrategia'), json_extract(bilhete, '$.tipo'),
           json_extract(bilhete, '$.origem'), json_extract(bilhete, '$.criado_em'),
           json_extract(bilhete, '$.comentario'), json_extract(bilhete, '$.valor')
    FROM bilhetes_automaticos;

INSERT INTO bilhete_selecoes
    SELECT b.dia, b.ordem, s.key,
           json_extract(s.value, '$.fixture_id'), json_extract(s.value, '$.chave'),
           json_extract(s.value, '$.jogo'), json_extract(s.value, '$.liga'),
           json_extract(s.value, '$.inicio'), json_extract(s.value, '$.mercado'),
           json_extract(s.value, '$.prob'),
           json_extract(s.value, '$.escudos[0]'), json_extract(s.value, '$.escudos[1]'),
           json_type(s.value, '$.ao_vivo') IS NOT NULL,
           json_extract(s.value, '$.ao_vivo.minuto'),
           json_extract(s.value, '$.ao_vivo.placar[0]'),
           json_extract(s.value, '$.ao_vivo.placar[1]'),
           json_extract(s.value, '$.ao_vivo.momento'),
           json_extract(s.value, '$.aproximada')
    FROM bilhetes_automaticos b, json_each(b.bilhete, '$.selecoes') s;

INSERT INTO bilhete_partes
    SELECT b.dia, b.ordem, s.key, p.key,
           json_extract(p.value, '$.chave'), json_extract(p.value, '$.mercado')
    FROM bilhetes_automaticos b, json_each(b.bilhete, '$.selecoes') s,
         json_each(s.value, '$.partes') p;
"""


# O que o passo acima sabe converter: campo fora daqui ficaria para tras.
_CAMPOS_CONHECIDOS = {
    "$": {"nome", "estrategia", "tipo", "origem", "criado_em", "comentario",
          "valor", "selecoes"},
    "$.selecoes[#]": {"fixture_id", "chave", "jogo", "liga", "inicio", "mercado",
                      "prob", "escudos", "ao_vivo", "partes", "aproximada"},
    "$.selecoes[#].ao_vivo": {"minuto", "placar", "momento"},
    "$.selecoes[#].partes[#]": {"chave", "mercado"},
}


def bilhetes_em_tabelas(conn: sqlite3.Connection) -> None:
    # A tabela velha sempre existe aqui: o passo 1 cria.
    for caminho, chave in conn.execute(
            "SELECT DISTINCT j.path, j.key FROM bilhetes_automaticos b, "
            "json_tree(b.bilhete) j WHERE typeof(j.key) = 'text'"):
        conhecidos = _CAMPOS_CONHECIDOS.get(_sem_indices(caminho))
        if conhecidos is not None and chave not in conhecidos:
            raise sqlite3.DataError(f"bilhete com campo sem coluna: {caminho}.{chave}")
    rodar(conn, BILHETES_EM_TABELAS)
    conn.execute("DROP TABLE bilhetes_automaticos")


def _sem_indices(caminho: str) -> str:
    """'$.selecoes[12].partes[3]' -> '$.selecoes[#].partes[#]'."""
    return re.sub(r"\[\d+\]", "[#]", caminho)
