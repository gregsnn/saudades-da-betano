"""
A estrutura do banco, em passos numerados. O numero do ultimo passo feito
fica dentro do proprio arquivo (PRAGMA user_version); ao abrir, `migrar`
faz so os que faltam, em ordem, cada um numa transacao.

Mudar a estrutura = acrescentar um passo no fim de MIGRACOES. Passo que ja
rodou no banco do GitHub nunca muda: o banco de la ja esta depois dele.

O passo 1 e o banco como estava em 30/09/2026, antes daqui: cada modulo
criava a sua tabela ao abrir e acrescentava coluna quando faltava. Por isso
ele aceita qualquer banco daquela epoca (vazio, antigo, completo) e deixa
todos iguais.
"""

import re
import sqlite3
from collections.abc import Callable, Iterator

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


def _comandos(sql: str) -> Iterator[str]:
    """Os comandos de um texto SQL, um a um (o ; de comentario nao corta)."""
    inicio = 0
    for i, letra in enumerate(sql):
        if letra == ";" and sqlite3.complete_statement(sql[inicio:i + 1]):
            yield sql[inicio:i + 1]
            inicio = i + 1


def _rodar(conn: sqlite3.Connection, sql: str) -> None:
    # Um por um, e nao executescript: esse faz COMMIT antes, e o passo
    # deixaria de ser uma transacao so.
    for comando in _comandos(sql):
        conn.execute(comando)


def _colunas(conn: sqlite3.Connection, tabela: str) -> set[str]:
    return {linha[1] for linha in conn.execute(f"PRAGMA table_info({tabela})")}


def _estrutura_de_30_09_2026(conn: sqlite3.Connection) -> None:
    # Mercados no formato de antes de 27/09/2026 (8 colunas, com liga e data).
    if "liga" in _colunas(conn, "mercados"):
        conn.execute("ALTER TABLE mercados RENAME TO mercados_velhos")
    _rodar(conn, ESTRUTURA_DE_30_09_2026)
    if "mercados_velhos" in {n for (n,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'")}:
        conn.execute("INSERT INTO mercados SELECT fixture_id, chave, prob, bateu "
                     "FROM mercados_velhos")
        conn.execute("DROP TABLE mercados_velhos")
    # As colunas que entraram depois da tabela previsoes.
    colunas = _colunas(conn, "previsoes")
    for coluna in ("versao", "arbitro", "extras", "escudo_casa", "escudo_fora"):
        if coluna not in colunas:
            conn.execute(f"ALTER TABLE previsoes ADD COLUMN {coluna} TEXT")
    # A aba Destaques, ate 27/09/2026: a tabela mercados confere tudo.
    conn.execute("DROP TABLE IF EXISTS entradas")
    conn.execute("DROP TABLE IF EXISTS entradas_velhas")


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


def _bilhetes_em_tabelas(conn: sqlite3.Connection) -> None:
    # A tabela velha sempre existe aqui: o passo 1 cria.
    for caminho, chave in conn.execute(
            "SELECT DISTINCT j.path, j.key FROM bilhetes_automaticos b, "
            "json_tree(b.bilhete) j WHERE typeof(j.key) = 'text'"):
        conhecidos = _CAMPOS_CONHECIDOS.get(_sem_indices(caminho))
        if conhecidos is not None and chave not in conhecidos:
            raise sqlite3.DataError(f"bilhete com campo sem coluna: {caminho}.{chave}")
    _rodar(conn, BILHETES_EM_TABELAS)
    conn.execute("DROP TABLE bilhetes_automaticos")


def _sem_indices(caminho: str) -> str:
    """'$.selecoes[12].partes[3]' -> '$.selecoes[#].partes[#]'."""
    return re.sub(r"\[\d+\]", "[#]", caminho)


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


def _jogos_em_tabelas(conn: sqlite3.Connection) -> None:
    for (tabela, coluna), conhecidos in _CAMINHOS_CONHECIDOS.items():
        for (caminho,) in conn.execute(
                f"SELECT DISTINCT j.fullkey FROM {tabela} x, json_tree(x.{coluna}) j "
                f"WHERE json_valid(x.{coluna})"):
            if _caminho_generico(caminho) not in conhecidos:
                raise sqlite3.DataError(
                    f"{tabela}.{coluna} com campo sem coluna: {caminho}")
    _rodar(conn, JOGOS_EM_TABELAS)


# Os jogos cancelados, adiados ou suspensos (30/09/2026): a coleta deixava
# de fora, a previsao ficava sem placar para sempre e o bilhete, "em jogo".
# Uma linha por jogo, da primeira vez que foi visto assim: bilhete montado
# antes disso tem a selecao anulada (modelo/bilhetes/conferencia.py); o
# montado depois, com o jogo remarcado, vale.
FORA_DE_JOGO = """
CREATE TABLE jogos_fora_de_jogo (
    fixture_id INTEGER PRIMARY KEY,
    status     TEXT NOT NULL,
    inicio     TEXT,
    visto_em   TEXT NOT NULL
) WITHOUT ROWID;
"""

# O nome do roteiro da selecao (Massacre, Jogo pegado...), que as multiplas
# poem desde antes das tabelas: o passo 4 nao viu nenhum no banco de
# 30/09/2026, e em 01/10/2026 o primeiro roteiro do dia barrou a gravacao de
# todos os bilhetes (os do dia e os ao vivo).
ROTEIRO = """
ALTER TABLE bilhete_selecoes ADD COLUMN roteiro TEXT;
"""


# (numero, o que muda, como). So acrescentar no fim.
MIGRACOES: list[tuple[int, str, str | Callable[[sqlite3.Connection], None]]] = [
    (1, "a estrutura de 30/09/2026", _estrutura_de_30_09_2026),
    (2, "previsoes na mesma forma em todo banco", PREVISOES_NUMA_FORMA_SO),
    (3, "indices das previsoes: a conferir, liga e data", INDICES),
    (4, "bilhetes automaticos em tabelas, nao em JSON", _bilhetes_em_tabelas),
    (5, "o antes e o depois dos jogos e os extras em tabelas", _jogos_em_tabelas),
    (6, "jogos cancelados, adiados ou suspensos", FORA_DE_JOGO),
    (7, "o roteiro da selecao", ROTEIRO),
]


def versao(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def migrar(conn: sqlite3.Connection) -> int:
    """Faz os passos que faltam; devolve quantos fez."""
    feitos = 0
    if versao(conn) >= MIGRACOES[-1][0]:
        return feitos
    conn.commit()
    antes, conn.isolation_level = conn.isolation_level, None  # BEGIN/COMMIT a mao
    try:
        for numero, _, passo in MIGRACOES:
            if numero <= versao(conn):
                continue
            conn.execute("BEGIN IMMEDIATE")
            try:
                if callable(passo):
                    passo(conn)
                else:
                    _rodar(conn, passo)
                conn.execute(f"PRAGMA user_version = {int(numero)}")
                conn.execute("COMMIT")
            except BaseException:
                conn.execute("ROLLBACK")
                raise
            feitos += 1
    finally:
        conn.isolation_level = antes
    return feitos
