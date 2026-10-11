"""Passo 5: o antes e o depois dos jogos e os extras em tabelas."""

import re
import sqlite3

from .base import rodar

# O antes e o depois de cada jogo e as medias dos extras da previsao: de
# JSON em colunas para tabelas. As colunas com_* dizem se o JSON existia
# ("[]" de lances e diferente de nao ter lido: sem lance nenhum, o jogo
# teve 0 cartoes; sem leitura, nao se sabe).
JOGOS_EM_TABELAS = """
CREATE TABLE previsao_extras (
    fixture_id INTEGER NOT NULL,
    ordem      INTEGER NOT NULL,
    familia    TEXT NOT NULL,
    media_casa REAL,
    media_fora REAL,
    dispersao  REAL,
    PRIMARY KEY (fixture_id, familia)
) WITHOUT ROWID;

CREATE TABLE desfalques (
    fixture_id INTEGER NOT NULL,
    lado       TEXT NOT NULL,
    ordem      INTEGER NOT NULL,
    jogador    TEXT,
    motivo     TEXT,
    volta      TEXT,
    PRIMARY KEY (fixture_id, lado, ordem)
) WITHOUT ROWID;

-- quando: 'antes' (a prevista, antes do apito) ou 'depois' (a que jogou).
CREATE TABLE escalacoes (
    fixture_id    INTEGER NOT NULL,
    quando        TEXT NOT NULL,
    tipo          TEXT,
    formacao_casa TEXT,
    formacao_fora TEXT,
    PRIMARY KEY (fixture_id, quando)
) WITHOUT ROWID;

CREATE TABLE escalacao_titulares (
    fixture_id INTEGER NOT NULL,
    quando     TEXT NOT NULL,
    lado       TEXT NOT NULL,
    ordem      INTEGER NOT NULL,
    jogador    TEXT,
    PRIMARY KEY (fixture_id, quando, lado, ordem)
) WITHOUT ROWID;

CREATE TABLE lances (
    fixture_id  INTEGER NOT NULL,
    ordem       INTEGER NOT NULL,
    tipo        TEXT,
    lado        TEXT,
    minuto      TEXT,
    jogador     TEXT,
    placar_casa INTEGER,
    placar_fora INTEGER,
    PRIMARY KEY (fixture_id, ordem)
) WITHOUT ROWID;

-- tempo: 'jogo', '1t' ou '2t'. casa e fora sem tipo: cada valor fica como
-- entrou (contagem inteira, xG real - com NUMERIC, o xG 1.0 virava 1).
CREATE TABLE estatisticas (
    fixture_id INTEGER NOT NULL,
    tempo      TEXT NOT NULL,
    ordem      INTEGER NOT NULL,
    nome       TEXT NOT NULL,
    casa,
    fora,
    PRIMARY KEY (fixture_id, tempo, nome)
) WITHOUT ROWID;

INSERT INTO previsao_extras
    SELECT p.fixture_id,
           row_number() OVER (PARTITION BY p.fixture_id ORDER BY e.id) - 1,
           e.key, json_extract(e.value, '$[0]'), json_extract(e.value, '$[1]'),
           json_extract(e.value, '$[2]')
    FROM previsoes p, json_each(p.extras) e
    WHERE p.extras IS NOT NULL;

INSERT INTO desfalques
    SELECT a.fixture_id, l.key, d.key, json_extract(d.value, '$.jogador'),
           json_extract(d.value, '$.motivo'), json_extract(d.value, '$.volta')
    FROM antes_do_jogo a, json_each(a.desfalques) l, json_each(l.value) d
    WHERE a.desfalques IS NOT NULL AND a.desfalques != 'null';

INSERT INTO escalacoes
    SELECT fixture_id, 'antes', json_extract(escalacao, '$.tipo'),
           json_extract(escalacao, '$.casa.formacao'),
           json_extract(escalacao, '$.fora.formacao')
    FROM antes_do_jogo WHERE escalacao IS NOT NULL AND escalacao != 'null';
INSERT INTO escalacoes
    SELECT fixture_id, 'depois', json_extract(escalacao, '$.tipo'),
           json_extract(escalacao, '$.casa.formacao'),
           json_extract(escalacao, '$.fora.formacao')
    FROM depois_do_jogo WHERE escalacao IS NOT NULL AND escalacao != 'null';

INSERT INTO escalacao_titulares
    SELECT a.fixture_id, 'antes', 'casa', t.key, t.value
    FROM antes_do_jogo a, json_each(a.escalacao, '$.casa.titulares') t
    WHERE a.escalacao IS NOT NULL AND a.escalacao != 'null';
INSERT INTO escalacao_titulares
    SELECT a.fixture_id, 'antes', 'fora', t.key, t.value
    FROM antes_do_jogo a, json_each(a.escalacao, '$.fora.titulares') t
    WHERE a.escalacao IS NOT NULL AND a.escalacao != 'null';
INSERT INTO escalacao_titulares
    SELECT d.fixture_id, 'depois', 'casa', t.key, t.value
    FROM depois_do_jogo d, json_each(d.escalacao, '$.casa.titulares') t
    WHERE d.escalacao IS NOT NULL AND d.escalacao != 'null';
INSERT INTO escalacao_titulares
    SELECT d.fixture_id, 'depois', 'fora', t.key, t.value
    FROM depois_do_jogo d, json_each(d.escalacao, '$.fora.titulares') t
    WHERE d.escalacao IS NOT NULL AND d.escalacao != 'null';

INSERT INTO lances
    SELECT d.fixture_id, l.key, json_extract(l.value, '$.tipo'),
           json_extract(l.value, '$.lado'), json_extract(l.value, '$.minuto'),
           json_extract(l.value, '$.jogador'), json_extract(l.value, '$.placar[0]'),
           json_extract(l.value, '$.placar[1]')
    FROM depois_do_jogo d, json_each(d.lances) l
    WHERE d.lances IS NOT NULL AND d.lances != 'null';

INSERT INTO estatisticas
    SELECT d.fixture_id, 'jogo',
           row_number() OVER (PARTITION BY d.fixture_id ORDER BY e.id) - 1,
           e.key, json_extract(e.value, '$[0]'), json_extract(e.value, '$[1]')
    FROM depois_do_jogo d, json_each(d.estatisticas) e
    WHERE d.estatisticas IS NOT NULL AND d.estatisticas != 'null'
      AND e.type = 'array';
INSERT INTO estatisticas
    SELECT d.fixture_id, t.key,
           row_number() OVER (PARTITION BY d.fixture_id, t.key ORDER BY e.id) - 1,
           e.key, json_extract(e.value, '$[0]'), json_extract(e.value, '$[1]')
    FROM depois_do_jogo d, json_each(d.estatisticas, '$.por_tempo') t,
         json_each(t.value) e
    WHERE d.estatisticas IS NOT NULL AND d.estatisticas != 'null'
      AND e.type = 'array';

ALTER TABLE antes_do_jogo ADD COLUMN com_desfalques INTEGER NOT NULL DEFAULT 0;
UPDATE antes_do_jogo
    SET com_desfalques = desfalques IS NOT NULL AND desfalques != 'null';
ALTER TABLE depois_do_jogo ADD COLUMN com_lances INTEGER NOT NULL DEFAULT 0;
ALTER TABLE depois_do_jogo ADD COLUMN com_estatisticas INTEGER NOT NULL DEFAULT 0;
ALTER TABLE depois_do_jogo ADD COLUMN versao_estatisticas INTEGER;
UPDATE depois_do_jogo
    SET com_lances = lances IS NOT NULL AND lances != 'null',
        com_estatisticas = estatisticas IS NOT NULL AND estatisticas != 'null',
        versao_estatisticas = CASE WHEN json_valid(estatisticas)
            THEN json_extract(estatisticas, '$.versao') END;

ALTER TABLE previsoes DROP COLUMN extras;
ALTER TABLE antes_do_jogo DROP COLUMN desfalques;
ALTER TABLE antes_do_jogo DROP COLUMN escalacao;
ALTER TABLE depois_do_jogo DROP COLUMN lances;
ALTER TABLE depois_do_jogo DROP COLUMN estatisticas;
ALTER TABLE depois_do_jogo DROP COLUMN escalacao;
"""


# O que o passo acima sabe converter, por coluna: o caminho de cada valor,
# com [#] no lugar do indice e * no lugar do nome da estatistica ou da
# familia. Campo fora daqui ficaria para tras: o passo recusa.
_FIXOS = {"casa", "fora", "tipo", "titulares", "formacao", "jogador", "motivo",
          "volta", "lado", "minuto", "placar", "versao", "por_tempo", "1t", "2t"}


_ESCALACAO = {"$", "$.tipo", "$.casa", "$.fora",
              *(f"$.{lado}{c}" for lado in ("casa", "fora")
                for c in (".formacao", ".titulares", ".titulares[#]"))}


_CAMINHOS_CONHECIDOS = {
    ("previsoes", "extras"): {"$", "$.*", "$.*[#]"},
    ("antes_do_jogo", "desfalques"): {
        "$", "$.casa", "$.fora", "$.casa[#]", "$.fora[#]",
        *(f"$.{lado}[#].{c}" for lado in ("casa", "fora")
          for c in ("jogador", "motivo", "volta"))},
    ("antes_do_jogo", "escalacao"): _ESCALACAO,
    ("depois_do_jogo", "escalacao"): _ESCALACAO,
    ("depois_do_jogo", "lances"): {
        "$", "$[#]", "$[#].placar[#]",
        *(f"$[#].{c}" for c in ("tipo", "lado", "minuto", "jogador", "placar"))},
    ("depois_do_jogo", "estatisticas"): {
        "$", "$.versao", "$.*", "$.*[#]", "$.por_tempo",
        *(f"$.por_tempo.{t}{c}" for t in ("1t", "2t") for c in ("", ".*", ".*[#]"))},
}


def _caminho_generico(caminho: str) -> str:
    """'$."chutes_no_gol"[1]' -> '$.*[#]'; o que tem nome fixo fica."""
    partes = re.sub(r"\[\d+\]", "[#]", caminho).replace('"', "").split(".")
    return ".".join(
        p if i == 0 or p.removesuffix("[#]") in _FIXOS
        else "*" + ("[#]" if p.endswith("[#]") else "")
        for i, p in enumerate(partes))


def jogos_em_tabelas(conn: sqlite3.Connection) -> None:
    for (tabela, coluna), conhecidos in _CAMINHOS_CONHECIDOS.items():
        for (caminho,) in conn.execute(
                f"SELECT DISTINCT j.fullkey FROM {tabela} x, json_tree(x.{coluna}) j "
                f"WHERE json_valid(x.{coluna})"):
            if _caminho_generico(caminho) not in conhecidos:
                raise sqlite3.DataError(
                    f"{tabela}.{coluna} com campo sem coluna: {caminho}")
    rodar(conn, JOGOS_EM_TABELAS)
