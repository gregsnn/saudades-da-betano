"""
O banco: guardar o que foi previsto e conferir contra o que aconteceu.

E a peca que separa este projeto de uma planilha com formulas. Sem ela da
para afirmar que o modelo acerta; com ela da para medir.

Duas tabelas, com a mesma regra em comum:

    previsoes   uma linha por jogo previsto
    entradas    uma linha por mercado destacado no painel

**Previsao ja conferida nunca e reescrita.** E a regra mais importante daqui,
e esta no `WHERE ... IS NULL` de cada UPDATE. Sem ela, uma execucao feita
depois do jogo reescreveria a previsao com a base que ja viu o resultado, e
a medicao de acerto viraria autoelogio silencioso.

Cada linha guarda tambem a versao do modelo que a gerou, para que a
comparacao entre versoes continue possivel depois de uma mudanca.

Tudo aqui recebe o caminho do banco como parametro, em vez de ler das
opcoes: e o que deixa os testes rodarem cada um no seu arquivo temporario.
"""

import csv
import json
import math
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fontes.fonte_fotmob import VERSAO_DO_RESUMO
from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS, extra_bateu
from modelo.modelo_de_gols import MODEL_VERSION, VERIFICADORES

# --------------------------------------------------------------------------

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
    _migrar_entradas(conn)

    # Banco criado por uma versao anterior nao tem a coluna de versao.
    colunas = {linha[1] for linha in conn.execute("PRAGMA table_info(previsoes)")}
    for coluna, tipo in (("versao", "TEXT"), ("arbitro", "TEXT"), ("extras", "TEXT"),
                         ("escudo_casa", "TEXT"), ("escudo_fora", "TEXT")):
        if coluna not in colunas:
            conn.execute(f"ALTER TABLE previsoes ADD COLUMN {coluna} {tipo}")
    conn.commit()

    return conn
def _medias_dos_extras(extras):
    """
    {familia: [media da casa, media do visitante, dispersao por time]} em
    JSON curto: o que o bilhete ao vivo precisa para projetar cartoes,
    escanteios, chutes, faltas e defesas ate o fim (modelo.ao_vivo).
    """
    if not extras:
        return None
    return json.dumps({
        familia: [round(e["casa"], 3), round(e["fora"], 3),
                  round((e.get("dispersao") or {}).get("time", 1.0), 3)]
        for familia, e in extras.items() if "casa" in e and "fora" in e
    }, separators=(",", ":"))


def guardar_previsoes(db_path, previsoes):
    """Guarda a previsao. Depois do jogo apitado, ela congela."""
    agora = datetime.now(UTC).isoformat(timespec="seconds")
    conn = _abrir(db_path)
    with conn:
        for p in previsoes:
            conn.execute(
                """
                INSERT INTO previsoes (
                    fixture_id, criado_em, atualizado_em, data_jogo, liga,
                    casa, fora, lambda_casa, lambda_fora, jogos_casa,
                    jogos_fora, p_casa, p_empate, p_fora, p_over_1_5,
                    p_over_2_5, p_over_3_5, p_btts, p_casa_marca, p_fora_marca,
                    versao, extras, escudo_casa, escudo_fora
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(fixture_id) DO UPDATE SET
                    atualizado_em = excluded.atualizado_em,
                    lambda_casa   = excluded.lambda_casa,
                    lambda_fora   = excluded.lambda_fora,
                    jogos_casa    = excluded.jogos_casa,
                    jogos_fora    = excluded.jogos_fora,
                    p_casa        = excluded.p_casa,
                    p_empate      = excluded.p_empate,
                    p_fora        = excluded.p_fora,
                    p_over_1_5    = excluded.p_over_1_5,
                    p_over_2_5    = excluded.p_over_2_5,
                    p_over_3_5    = excluded.p_over_3_5,
                    p_btts        = excluded.p_btts,
                    p_casa_marca  = excluded.p_casa_marca,
                    p_fora_marca  = excluded.p_fora_marca,
                    versao        = excluded.versao,
                    extras        = excluded.extras,
                    escudo_casa   = COALESCE(excluded.escudo_casa,
                                             previsoes.escudo_casa),
                    escudo_fora   = COALESCE(excluded.escudo_fora,
                                             previsoes.escudo_fora)
                -- Depois que o resultado entrou, a previsao nao se mexe mais:
                -- senao a calibracao vira autoelogio.
                WHERE previsoes.gols_casa IS NULL
                """,
                (
                    p["fixture_id"], agora, agora, p["utc_date"], p["league"],
                    p["home"], p["away"], p["lambda_home"], p["lambda_away"],
                    p.get("home_games_eff", p["home_games"]),
                    p.get("away_games_eff", p["away_games"]), p["home_win"],
                    p["draw"], p["away_win"], p["over_1_5"], p["over_2_5"],
                    p["over_3_5"], p["btts"], p["home_scores"],
                    p["away_scores"], p.get("versao", MODEL_VERSION),
                    _medias_dos_extras(p.get("extras")),
                    p.get("home_crest") or None, p.get("away_crest") or None,
                ),
            )
    conn.close()


def conferir_previsoes(db_path, fixture_rows):
    """
    Casa os jogos ja encerrados com as previsoes feitas antes deles.

    O arbitro entra aqui, e nao na previsao, porque a fonte so informa quem
    apitou depois do jogo terminar.
    """
    conn = _abrir(db_path)
    atualizados = 0
    with conn:
        for f in fixture_rows:
            if f.get("home_goals") is None or f.get("away_goals") is None:
                continue
            cur = conn.execute(
                """
                UPDATE previsoes
                SET gols_casa = ?, gols_fora = ?, arbitro = ?
                WHERE fixture_id = ? AND gols_casa IS NULL
                """,
                (
                    f["home_goals"], f["away_goals"], f.get("referee"),
                    f["fixture_id"],
                ),
            )
            atualizados += cur.rowcount

            # O arbitro e fato, nao previsao: pode preencher depois sem
            # contaminar a medicao de acerto.
            if f.get("referee"):
                conn.execute(
                    "UPDATE previsoes SET arbitro = ? "
                    "WHERE fixture_id = ? AND arbitro IS NULL",
                    (f["referee"], f["fixture_id"]),
                )
    conn.close()
    return atualizados


def calibracao_medida(db_path, coluna="p_over_2_5", faixas=5):
    """
    A unica pergunta que importa: quando o modelo disse 70%, aconteceu 70%?

    Devolve faixas de probabilidade com o previsto e o observado lado a lado.
    """
    conn = _abrir(db_path)
    linhas = conn.execute(
        f"""
        SELECT {coluna}, gols_casa, gols_fora FROM previsoes
        WHERE gols_casa IS NOT NULL AND {coluna} IS NOT NULL
        """
    ).fetchall()
    conn.close()

    if not linhas:
        return []

    def aconteceu(gc, gf):
        if coluna == "p_over_2_5":
            return gc + gf >= 3
        if coluna == "p_over_1_5":
            return gc + gf >= 2
        if coluna == "p_over_3_5":
            return gc + gf >= 4
        if coluna == "p_btts":
            return gc >= 1 and gf >= 1
        if coluna == "p_casa":
            return gc > gf
        return False

    baldes = [[] for _ in range(faixas)]
    for p, gc, gf in linhas:
        idx = min(int(p * faixas), faixas - 1)
        baldes[idx].append((p, aconteceu(gc, gf)))

    saida = []
    for i, balde in enumerate(baldes):
        if not balde:
            continue
        previsto = sum(p for p, _ in balde) / len(balde)
        observado = sum(1 for _, ok in balde if ok) / len(balde)
        saida.append({
            "faixa": f"{i * 100 // faixas}-{(i + 1) * 100 // faixas}%",
            "jogos": len(balde),
            "previsto": previsto,
            "observado": observado,
        })
    return saida

# --------------------------------------------------------------------------
# Metricas: sem elas, "melhorou" e opiniao
# --------------------------------------------------------------------------

# (coluna no banco, rotulo, o que precisa acontecer para o evento ser 1)
MERCADOS_AVALIADOS = [
    ("p_over_2_5", "Mais de 2.5 gols", lambda gc, gf: gc + gf >= 3),
    ("p_over_1_5", "Mais de 1.5 gols", lambda gc, gf: gc + gf >= 2),
    ("p_btts", "Ambas equipes marcam", lambda gc, gf: gc >= 1 and gf >= 1),
    ("p_casa", "Vitória do mandante", lambda gc, gf: gc > gf),
    ("p_casa_marca", "O mandante marca", lambda gc, _gf: gc >= 1),
]

# Log loss explode se a previsao for 0 ou 1 exatos e o evento vier do outro
# lado. Nenhum modelo honesto crava 100%, entao o corte e so uma protecao.
EPS = 1e-6


def taxas_de_referencia(resultados):
    """
    A taxa historica de cada mercado avaliado, nos jogos encerrados.

    E o chute preguicoso honesto: o que se sabia antes da rodada. `resultados`
    no formato da football-data (home_goals/away_goals).
    """
    placares = [
        (r["home_goals"], r["away_goals"]) for r in resultados
        if r.get("home_goals") is not None and r.get("away_goals") is not None
    ]
    if not placares:
        return {}
    return {
        coluna: sum(1 for gc, gf in placares if aconteceu(gc, gf)) / len(placares)
        for coluna, _, aconteceu in MERCADOS_AVALIADOS
    }


def acerto_do_modelo(db_path, versao=None, referencia=None):
    """
    Quanto o modelo acerta, e se ele bate o chute preguicoso.

    Brier  - erro quadratico medio da probabilidade. Menor e melhor.
    Log loss - pune com forca quem crava alto e erra. Menor e melhor.
    Ganho  - quanto o modelo melhora sobre prever sempre a taxa historica
             do mercado (`referencia`, de taxas_de_referencia). Zero
             significa que ele nao esta agregando nada, e negativo
             significa que atrapalha.

    Sem `referencia`, o chute e a taxa dos proprios jogos conferidos - que
    so se conhece depois deles. Com poucos jogos essa regua e injusta: na
    rodada de 20/09/2026 o ambas marcam saiu em 11 de 13, e o modelo, que
    dizia ~50% (a taxa de sempre), aparecia 92% pior que um chute de 85%.
    """
    conn = _abrir(db_path)
    filtro = " AND versao = ?" if versao else ""
    parametros = (versao,) if versao else ()
    colunas = ", ".join(coluna for coluna, _, _ in MERCADOS_AVALIADOS)
    linhas = conn.execute(
        f"SELECT gols_casa, gols_fora, {colunas} FROM previsoes "
        f"WHERE gols_casa IS NOT NULL{filtro}",
        parametros,
    ).fetchall()
    conn.close()

    if not linhas:
        return []

    saida = []
    for indice, (_, rotulo, aconteceu) in enumerate(MERCADOS_AVALIADOS):
        pares = [
            (linha[2 + indice], 1.0 if aconteceu(linha[0], linha[1]) else 0.0)
            for linha in linhas
            if linha[2 + indice] is not None
        ]
        if not pares:
            continue

        n = len(pares)
        brier = sum((p - y) ** 2 for p, y in pares) / n
        log_loss = -sum(
            y * math.log(min(max(p, EPS), 1 - EPS))
            + (1 - y) * math.log(1 - min(max(p, EPS), 1 - EPS))
            for p, y in pares
        ) / n

        taxa = sum(y for _, y in pares) / n
        chute = (referencia or {}).get(MERCADOS_AVALIADOS[indice][0], taxa)
        brier_base = sum((chute - y) ** 2 for _, y in pares) / n
        ganho = 1 - brier / brier_base if brier_base else 0.0

        saida.append({
            "mercado": rotulo,
            "jogos": n,
            "brier": brier,
            "log_loss": log_loss,
            "brier_base": brier_base,
            "ganho": ganho,
            "taxa_real": taxa,
            "chute": chute,
        })

    return saida


ESTRUTURA_DAS_ENTRADAS = """
CREATE TABLE IF NOT EXISTS entradas (
    fixture_id INTEGER NOT NULL,
    chave      TEXT NOT NULL,
    familia    TEXT,
    prob       REAL,
    base       REAL,
    delta      REAL,
    bateu      INTEGER,
    PRIMARY KEY (fixture_id, chave)
) WITHOUT ROWID;
"""


def _migrar_entradas(conn):
    """
    O banco com o formato antigo de entradas (com nome do mercado, hora,
    versao e a odd da era das apostas) passa para o enxuto.
    """
    colunas = {linha[1] for linha in conn.execute("PRAGMA table_info(entradas)")}
    if "mercado" not in colunas:
        return
    conn.executescript("""
        ALTER TABLE entradas RENAME TO entradas_velhas;
        CREATE TABLE entradas (
            fixture_id INTEGER NOT NULL,
            chave      TEXT NOT NULL,
            familia    TEXT,
            prob       REAL,
            base       REAL,
            delta      REAL,
            bateu      INTEGER,
            PRIMARY KEY (fixture_id, chave)
        ) WITHOUT ROWID;
        INSERT INTO entradas
            SELECT fixture_id, chave, familia, prob, base, delta, bateu
            FROM entradas_velhas;
        DROP TABLE entradas_velhas;
    """)


def guardar_entradas(db_path, entradas):
    """
    Guarda cada entrada mostrada no painel, para conferir depois.

    Sem isto da para medir se o modelo acerta, mas nao se as entradas que o
    painel destaca acertam - que e a pergunta que interessa a quem usa.
    """
    conn = _abrir(db_path)
    with conn:
        conn.executescript(ESTRUTURA_DAS_ENTRADAS)
        for e in entradas:
            conn.execute(
                """
                INSERT INTO entradas (fixture_id, chave, familia, prob, base, delta)
                VALUES (?,?,?,?,?,?)
                ON CONFLICT(fixture_id, chave) DO UPDATE SET
                    prob = excluded.prob,
                    base = excluded.base,
                    delta = excluded.delta
                -- Depois de conferida, a entrada congela.
                WHERE entradas.bateu IS NULL
                """,
                (e["fixture_id"], e["chave"], e["familia"], e["prob"], e["base"],
                 e["delta"]),
            )
    conn.close()


def conferir_entradas(db_path, fixture_rows):
    """Confere cada entrada guardada contra o placar do jogo."""
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DAS_ENTRADAS)

    placares = {
        f["fixture_id"]: (
            f["home_goals"], f["away_goals"],
            f.get("home_goals_ht"), f.get("away_goals_ht"),
        )
        for f in fixture_rows
        if f.get("home_goals") is not None and f.get("away_goals") is not None
    }

    pendentes = conn.execute(
        "SELECT fixture_id, chave FROM entradas WHERE bateu IS NULL"
    ).fetchall()

    conferidas = 0
    with conn:
        for fixture_id, chave in pendentes:
            placar = placares.get(fixture_id)
            verificador = VERIFICADORES.get(chave)
            if not placar or not verificador:
                continue

            bateu = verificador(*placar)
            if bateu is None:
                continue

            conn.execute(
                "UPDATE entradas SET bateu = ? WHERE fixture_id = ? AND chave = ?",
                (1 if bateu else 0, fixture_id, chave),
            )
            conferidas += 1

    conn.close()
    return conferidas


def acerto_das_entradas(db_path, faixas=(0.60, 0.70, 0.80, 0.90, 1.01)):
    """
    O painel disse 70%; bateu 70% das vezes?

    Agrupa as entradas ja conferidas por faixa de probabilidade e compara o
    que foi prometido com o que aconteceu.
    """
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DAS_ENTRADAS)
    linhas = conn.execute(
        "SELECT prob, bateu, familia FROM entradas WHERE bateu IS NOT NULL"
    ).fetchall()
    conn.close()

    if not linhas:
        return {"faixas": [], "familias": [], "total": 0}

    saida_faixas = []
    for inicio, fim in zip(faixas, faixas[1:], strict=False):
        balde = [linha for linha in linhas if inicio <= linha[0] < fim]
        if not balde:
            continue
        saida_faixas.append({
            "faixa": f"{inicio:.0%} a {min(fim, 1.0):.0%}",
            "entradas": len(balde),
            "previsto": sum(linha[0] for linha in balde) / len(balde),
            "bateu": sum(linha[1] for linha in balde) / len(balde),
        })

    por_familia = {}
    for prob, bateu, familia in linhas:
        atual = por_familia.setdefault(familia, {"n": 0, "prev": 0.0, "ok": 0})
        atual["n"] += 1
        atual["prev"] += prob
        atual["ok"] += bateu

    saida_familias = [
        {
            "familia": nome,
            "entradas": dados["n"],
            "previsto": dados["prev"] / dados["n"],
            "bateu": dados["ok"] / dados["n"],
        }
        for nome, dados in sorted(por_familia.items())
    ]

    return {
        "faixas": saida_faixas,
        "familias": saida_familias,
        "total": len(linhas),
    }


def exportar_csv(db_path, pasta):
    """
    Copia previsoes e entradas para CSV, uma vez por execucao.

    Existia uma exportacao deste banco, mas era manual - pedida uma vez,
    feita uma vez, e desatualizada desde entao. Rodar isto a cada execucao
    do `atualizar.py` e o que garante que o arquivo de fora nunca fica mais
    velho que a ultima rodada processada.

    `SELECT *` em vez de listar colunas de proposito: se o schema ganhar
    uma coluna nova, o CSV acompanha sozinho, sem precisar lembrar de
    atualizar esta funcao tambem.
    """
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)

    conexao = _abrir(db_path)
    try:
        # _abrir so garante a tabela previsoes. entradas so existe depois
        # da primeira previsao com opcao destacada - garantir aqui evita
        # "no such table" se a exportacao rodar antes disso acontecer.
        conexao.executescript(ESTRUTURA_DAS_ENTRADAS)
        for tabela in ("previsoes", "entradas"):
            cursor = conexao.execute(f"SELECT * FROM {tabela}")
            colunas = [descricao[0] for descricao in cursor.description]
            destino = pasta / f"historico_{tabela}.csv"
            # utf-8-sig: o Excel no Windows le acento sem precisar de
            # import manual quando o arquivo comeca com o BOM.
            with destino.open("w", newline="", encoding="utf-8-sig") as arquivo:
                escritor = csv.writer(arquivo)
                escritor.writerow(colunas)
                escritor.writerows(cursor)
    finally:
        conexao.close()


# --------------------------------------------------------------------------
# Com o jogo rolando: o que foi previsto antes, para projetar o resto
# --------------------------------------------------------------------------

# Abaixo disso a media de gols conferidos da liga e ruido.
JOGOS_MINIMOS_PARA_MEDIA = 30

# Cada previsao ja e uma media de gols esperados, nao um placar: poucas
# bastam para a media delas ficar estavel.
PREVISOES_MINIMAS_PARA_MEDIA = 10


def previsoes_dos_jogos(db_path, fixture_ids):
    """
    Os gols esperados gravados para cada jogo, por fixture_id. Jogo que o
    painel nunca previu simplesmente nao aparece no dicionario.
    """
    ids = [int(i) for i in fixture_ids]
    if not ids:
        return {}
    conexao = _abrir(db_path)
    try:
        marcadores = ",".join("?" * len(ids))
        linhas = conexao.execute(
            "SELECT fixture_id, casa, fora, liga, data_jogo, lambda_casa, "
            f"lambda_fora, extras, escudo_casa, escudo_fora FROM previsoes "
            f"WHERE fixture_id IN ({marcadores})",
            ids,
        ).fetchall()
    finally:
        conexao.close()
    return {
        fixture_id: {
            "casa": casa, "fora": fora, "liga": liga, "data": data_jogo,
            "lambda_casa": lambda_casa, "lambda_fora": lambda_fora,
            "extras": json.loads(extras) if extras else {},
            "escudos": [escudo_casa, escudo_fora],
        }
        for (fixture_id, casa, fora, liga, data_jogo, lambda_casa, lambda_fora, extras,
             escudo_casa, escudo_fora) in linhas
    }


def media_de_gols_da_liga(db_path, liga):
    """
    Media de gols por jogo da liga, ou None.

    O que saiu de verdade nos jogos ja conferidos, quando ha jogo
    suficiente. Antes disso, a media dos gols esperados de todas as
    previsoes da liga - a forca dos times e medida contra a media da liga,
    entao a media das previsoes fica perto dela.
    """
    conexao = _abrir(db_path)
    try:
        jogos, media = conexao.execute(
            "SELECT COUNT(*), AVG(gols_casa + gols_fora) FROM previsoes "
            "WHERE liga = ? AND gols_casa IS NOT NULL", (liga,)
        ).fetchone()
        if jogos >= JOGOS_MINIMOS_PARA_MEDIA:
            return media
        jogos, media = conexao.execute(
            "SELECT COUNT(*), AVG(lambda_casa + lambda_fora) FROM previsoes "
            "WHERE liga = ?", (liga,)
        ).fetchone()
    finally:
        conexao.close()
    return media if jogos >= PREVISOES_MINIMAS_PARA_MEDIA else None


def previsoes_conferidas(db_path):
    """
    Toda previsao que ja tem placar, com o que foi dito antes do jogo. E o
    material da aba de revisao (modelo.revisao).
    """
    conexao = _abrir(db_path)
    try:
        cursor = conexao.execute(
            "SELECT fixture_id, data_jogo, liga, casa, fora, lambda_casa, "
            "lambda_fora, p_casa, p_empate, p_fora, p_over_1_5, p_over_2_5, "
            "p_over_3_5, p_btts, gols_casa, gols_fora, versao FROM previsoes "
            "WHERE gols_casa IS NOT NULL AND gols_fora IS NOT NULL"
        )
        colunas = [descricao[0] for descricao in cursor.description]
        return [dict(zip(colunas, linha, strict=True)) for linha in cursor]
    finally:
        conexao.close()


def dias_com_jogo_a_conferir(db_path, id_minimo, agora, horas=30, atras=12):
    """
    As datas (UTC) com jogo ainda sem placar, de fixture_id a partir de
    `id_minimo`, entre `atras` horas atras e `horas` a frente. E como o
    monitor ao vivo sabe em que dias perguntar a uma fonte por data.

    `atras` e largo de proposito: o servidor so le quando alguem abre a aba,
    e um jogo que acabou com ninguem olhando precisa continuar na janela
    para a proxima leitura ver o fim. Com 4 horas (o de antes), um jogo que
    comecou as 19h e acabou sem ninguem olhando ficava congelado no minuto
    em que foi visto pela ultima vez (26/09/2026, Antigua x Anguilla).
    """
    conexao = _abrir(db_path)
    try:
        linhas = conexao.execute(
            "SELECT data_jogo FROM previsoes "
            "WHERE fixture_id >= ? AND gols_casa IS NULL",
            (int(id_minimo),),
        ).fetchall()
    finally:
        conexao.close()
    inicio, fim = agora - timedelta(hours=atras), agora + timedelta(hours=horas)
    dias = set()
    for (texto,) in linhas:
        quando = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
        if inicio <= quando <= fim:
            dias.add(quando.date())
    return sorted(dias)


# --------------------------------------------------------------------------
# Todos os mercados, em todas as faixas de chance
# --------------------------------------------------------------------------
#
# A tabela de entradas so guarda o que passou de 70% - e o que o painel
# destaca. Mas um modelo que acerta os 80% e erra os 40% continua errado, e
# so conferindo tudo da para ver. Aqui vai cada mercado de cada previsao,
# com qualquer chance, e cada um e conferido depois do jogo.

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

# Quanto tempo um mercado conferido fica linha a linha (o modal do jogo
# mostra cada um; os bilhetes conferem por ele). Depois, vira soma.
DIAS_DE_MERCADO_VIVO = 60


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

# As faixas de chance da conferencia: de 10 em 10 pontos.
FAIXAS_DE_CHANCE = [i / 10 for i in range(11)]


def _mercados_da_previsao(p):
    """(chave, chance) de cada mercado da previsao que sabe se conferir."""
    saida = []
    for chave, valor in p.items():
        if chave in VERIFICADORES and isinstance(valor, float):
            saida.append((chave, valor))
    for rotulo, valor in (p.get("combinadas") or {}).items():
        if rotulo in VERIFICADORES and isinstance(valor, float):
            saida.append((rotulo, valor))
    # Os de cartao e escanteio (escanteios_e_cartoes.MERCADOS_DOS_EXTRAS),
    # conferidos a parte, pela contagem de cada jogo (conferir_extras).
    for chave in MERCADOS_DOS_EXTRAS:
        if isinstance(p.get(chave), float):
            saida.append((chave, p[chave]))
    return saida


def guardar_mercados(db_path, previsoes):
    """
    Cada mercado de cada previsao, qualquer que seja a chance. Como a
    previsao, congela depois que o jogo ganha placar.
    """
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DOS_MERCADOS)
    with conn:
        for p in previsoes:
            for chave, prob in _mercados_da_previsao(p):
                conn.execute(
                    """
                    INSERT INTO mercados (fixture_id, chave, prob) VALUES (?,?,?)
                    ON CONFLICT(fixture_id, chave) DO UPDATE SET
                        prob = excluded.prob
                    WHERE mercados.bateu IS NULL
                    """,
                    (p["fixture_id"], chave, prob),
                )
    conn.close()


def conferir_mercados(db_path, fixture_rows):
    """
    Confere cada mercado guardado contra o placar. Os de primeiro e segundo
    tempo precisam do placar do intervalo; sem ele, ficam esperando.
    """
    placares = {
        f["fixture_id"]: (
            f["home_goals"], f["away_goals"],
            f.get("home_goals_ht"), f.get("away_goals_ht"),
        )
        for f in fixture_rows
        if f.get("home_goals") is not None and f.get("away_goals") is not None
    }
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DOS_MERCADOS)
    conferidos = 0
    with conn:
        pendentes = conn.execute(
            "SELECT fixture_id, chave FROM mercados WHERE bateu IS NULL"
        ).fetchall()
        for fixture_id, chave in pendentes:
            placar = placares.get(fixture_id)
            verificar = VERIFICADORES.get(chave)
            if not placar or not verificar:
                continue
            bateu = verificar(*placar)
            if bateu is None:
                continue
            conn.execute(
                "UPDATE mercados SET bateu = ? WHERE fixture_id = ? AND chave = ?",
                (1 if bateu else 0, fixture_id, chave),
            )
            conferidos += 1
    conn.close()
    return conferidos


def _desvio(saiu, esperado, variancia):
    return (saiu - esperado) / math.sqrt(variancia) if variancia > 0 else None


def acerto_dos_mercados(db_path, minimo_para_veredito=30):
    """
    O acerto de todos os mercados conferidos: por mercado e por faixa de
    chance. Em cada linha, o previsto medio, o que aconteceu e o desvio em
    unidades de variacao natural (soma de moedas viciadas) - o mesmo
    criterio da aba de revisao.
    """
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DOS_MERCADOS)
    # As somas de cada (chave, faixa): das linhas vivas e das compactadas.
    somas = {}
    for chave, prob, bateu in conn.execute(
        "SELECT chave, prob, bateu FROM mercados WHERE bateu IS NOT NULL"
    ):
        _somar(somas, (chave, _faixa(prob)), 1, prob, bateu,
               (prob - bateu) ** 2, prob * (1 - prob))
    for chave, faixa, n, sp, sy, sb, sv in conn.execute(
        "SELECT chave, faixa, n, soma_prob, soma_bateu, soma_brier, soma_var "
        "FROM mercados_antigos"
    ):
        _somar(somas, (chave, faixa), n, sp, sy, sb, sv)
    pendentes = conn.execute(
        "SELECT COUNT(*) FROM mercados WHERE bateu IS NULL"
    ).fetchone()[0]
    conn.close()

    def resumo(grupo):
        n, esperado, saiu, brier, variancia = grupo
        z = _desvio(saiu, esperado, variancia)
        if n < minimo_para_veredito or z is None:
            veredito = "poucos jogos"
        elif abs(z) < 2:
            veredito = "dentro do esperado"
        else:
            veredito = "acima do previsto" if z > 0 else "abaixo do previsto"
        return {
            "jogos": n,
            "previsto": esperado / n,
            "aconteceu": saiu / n,
            "brier": brier / n,
            "z": z,
            "veredito": veredito,
        }

    por_chave, por_faixa = {}, {}
    for (chave, faixa), grupo in somas.items():
        _somar(por_chave, chave, *grupo)
        _somar(por_faixa, faixa, *grupo)

    faixas = [
        {"faixa": f"{FAIXAS_DE_CHANCE[i]:.0%} a {FAIXAS_DE_CHANCE[i + 1]:.0%}",
         **resumo(por_faixa[i])}
        for i in sorted(por_faixa)
    ]
    return {
        "conferidos": sum(g[0] for g in por_chave.values()),
        "pendentes": pendentes,
        "mercados": sorted(
            ({"chave": chave, **resumo(g)} for chave, g in por_chave.items()),
            key=lambda m: (-m["jogos"], m["chave"]),
        ),
        "faixas": faixas,
    }


def _faixa(prob):
    """A faixa de chance (0 a 9) de FAIXAS_DE_CHANCE; 100% fica na ultima."""
    return min(int(prob * 10), 9)


def _somar(somas, chave, n, soma_prob, soma_bateu, soma_brier, soma_var):
    atual = somas.setdefault(chave, [0, 0.0, 0.0, 0.0, 0.0])
    for i, valor in enumerate((n, soma_prob, soma_bateu, soma_brier, soma_var)):
        atual[i] += valor


def compactar_mercados(db_path, protegidos=(), agora=None,
                       dias=DIAS_DE_MERCADO_VIVO):
    """
    Os mercados conferidos de jogos com mais de `dias` viram somas
    (mercados_antigos por chave e faixa; familias_antigas por familia, com o
    desvio somado jogo a jogo) e as linhas saem. Jogo em `protegidos` (os
    dos bilhetes, que conferem por linha) fica. Devolve quantas sairam.
    """
    from modelo.bilhetes import familia_de

    agora = agora or datetime.now(UTC)
    corte = (agora - timedelta(days=dias)).isoformat()[:19]
    protegidos = {int(f) for f in protegidos}
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DOS_MERCADOS)
    linhas = [
        linha for linha in conn.execute(
            """
            SELECT m.fixture_id, m.chave, m.prob, m.bateu
            FROM mercados m JOIN previsoes p ON p.fixture_id = m.fixture_id
            WHERE m.bateu IS NOT NULL AND substr(p.data_jogo, 1, 19) < ?
            """, (corte,),
        )
        if linha[0] not in protegidos
    ]
    if not linhas:
        conn.close()
        return 0
    por_chave, por_familia, por_jogo = {}, {}, {}
    for fixture_id, chave, prob, bateu in linhas:
        _somar(por_chave, (chave, _faixa(prob)), 1, prob, bateu,
               (prob - bateu) ** 2, prob * (1 - prob))
        familia = familia_de(chave)
        atual = por_familia.setdefault(familia, [0, 0.0, 0.0])
        atual[0] += 1
        atual[1] += prob
        atual[2] += bateu
        por_jogo[(familia, fixture_id)] = por_jogo.get((familia, fixture_id), 0.0) \
            + (bateu - prob)
    quadrados = {}
    for (familia, _), diferenca in por_jogo.items():
        quadrados[familia] = quadrados.get(familia, 0.0) + diferenca * diferenca
    with conn:
        for (chave, faixa), (n, sp, sy, sb, sv) in por_chave.items():
            conn.execute(
                """
                INSERT INTO mercados_antigos VALUES (?,?,?,?,?,?,?)
                ON CONFLICT(chave, faixa) DO UPDATE SET
                    n = n + excluded.n,
                    soma_prob = soma_prob + excluded.soma_prob,
                    soma_bateu = soma_bateu + excluded.soma_bateu,
                    soma_brier = soma_brier + excluded.soma_brier,
                    soma_var = soma_var + excluded.soma_var
                """, (chave, faixa, n, sp, sy, sb, sv),
            )
        for familia, (n, sp, sy) in por_familia.items():
            conn.execute(
                """
                INSERT INTO familias_antigas VALUES (?,?,?,?,?)
                ON CONFLICT(familia) DO UPDATE SET
                    n = n + excluded.n,
                    soma_prob = soma_prob + excluded.soma_prob,
                    soma_bateu = soma_bateu + excluded.soma_bateu,
                    soma_quadrados = soma_quadrados + excluded.soma_quadrados
                """, (familia, n, sp, sy, quadrados[familia]),
            )
        conn.executemany(
            "DELETE FROM mercados WHERE fixture_id = ? AND chave = ?",
            [(f, c) for f, c, _, _ in linhas],
        )
    # Devolve o espaco ao arquivo: e o tamanho dele que sobe para o GitHub.
    conn.execute("VACUUM")
    conn.close()
    return len(linhas)


def fixtures_com_mercados_pendentes(db_path, id_minimo=0):
    """Os jogos com algum mercado ainda sem conferencia (a partir do id)."""
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DOS_MERCADOS)
    try:
        return {
            linha[0] for linha in conn.execute(
                "SELECT DISTINCT fixture_id FROM mercados "
                "WHERE bateu IS NULL AND fixture_id >= ?", (int(id_minimo),),
            )
        }
    finally:
        conn.close()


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


def guardar_antes_do_jogo(db_path, previsoes):
    """
    A ultima leitura antes do inicio dos desfalques e da escalacao de cada
    jogo previsto que os tem (JSON). Congela quando o jogo comeca.
    """
    agora = datetime.now(UTC).isoformat(timespec="seconds")
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DO_ANTES_DO_JOGO)
    with conn:
        for p in previsoes:
            if p.get("desfalques") is None and p.get("escalacao") is None:
                continue
            conn.execute(
                """
                INSERT INTO antes_do_jogo (fixture_id, liga, data_jogo,
                                           visto_em, desfalques, escalacao)
                VALUES (?,?,?,?,?,?)
                ON CONFLICT(fixture_id) DO UPDATE SET
                    visto_em = excluded.visto_em,
                    desfalques = excluded.desfalques,
                    escalacao = excluded.escalacao
                WHERE substr(excluded.visto_em, 1, 19)
                    < substr(antes_do_jogo.data_jogo, 1, 19)
                """,
                (p["fixture_id"], p.get("league"), p.get("utc_date"), agora,
                 json.dumps(p.get("desfalques"), ensure_ascii=False),
                 json.dumps(p.get("escalacao"), ensure_ascii=False)),
            )
    conn.close()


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


def encerrados_sem_detalhe(db_path, dias=10, dias_para_nome=3):
    """
    Jogos previstos, ja com placar, dos ultimos `dias`, ainda sem detalhe -
    e os dos ultimos `dias_para_nome` com lance sem nome de jogador: o
    FotMob manda "<TBD>" e as vezes preenche horas depois - e os guardados
    com uma versao de resumo mais velha (campo novo).
    """
    desde = (datetime.now(UTC) - timedelta(days=dias)).isoformat()[:19]
    desde_nome = (datetime.now(UTC) - timedelta(days=dias_para_nome)).isoformat()[:19]
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DO_DEPOIS_DO_JOGO)
    ids = [
        linha[0] for linha in conn.execute(
            """
            SELECT p.fixture_id FROM previsoes p
            LEFT JOIN depois_do_jogo d ON d.fixture_id = p.fixture_id
            WHERE p.gols_casa IS NOT NULL
              AND ((d.fixture_id IS NULL AND substr(p.data_jogo, 1, 19) >= ?)
                   OR (d.lances LIKE '%"jogador": ""%'
                       AND substr(p.data_jogo, 1, 19) >= ?)
                   OR (d.estatisticas NOT LIKE ?
                       AND substr(p.data_jogo, 1, 19) >= ?))
            """,
            (desde, desde_nome, f'%"versao": {VERSAO_DO_RESUMO}%', desde),
        )
    ]
    conn.close()
    return ids


def guardar_depois_do_jogo(db_path, detalhes):
    """detalhes: fixture_id -> {lances, estatisticas, escalacao}."""
    agora = datetime.now(UTC).isoformat(timespec="seconds")
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DO_DEPOIS_DO_JOGO)
    with conn:
        for fixture_id, d in detalhes.items():
            conn.execute(
                "INSERT OR REPLACE INTO depois_do_jogo VALUES (?,?,?,?,?)",
                (fixture_id, agora,
                 json.dumps(d.get("lances"), ensure_ascii=False),
                 json.dumps(d.get("estatisticas"), ensure_ascii=False),
                 json.dumps(d.get("escalacao"), ensure_ascii=False)),
            )
    conn.close()


# --------------------------------------------------------------------------
# Os mercados de cartao e escanteio: conferidos pela contagem de cada jogo
# --------------------------------------------------------------------------


def jogos_com_extra_pendente(db_path):
    """Jogos ja com placar e mercado de cartao/escanteio sem conferir."""
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DOS_MERCADOS)
    try:
        linhas = conn.execute(
            """
            SELECT DISTINCT p.fixture_id, p.liga, p.data_jogo, p.casa, p.fora
            FROM mercados m JOIN previsoes p ON p.fixture_id = m.fixture_id
            WHERE (m.chave LIKE 'cartoes_%' OR m.chave LIKE 'escanteios_%'
                   OR m.chave LIKE 'chutes_%' OR m.chave LIKE 'faltas_%'
                   OR m.chave LIKE 'defesas_%')
              AND m.bateu IS NULL AND p.gols_casa IS NOT NULL
            """
        ).fetchall()
    finally:
        conn.close()
    return [{"fixture_id": f, "league": liga, "utc_date": data, "home": casa,
             "away": fora} for f, liga, data, casa, fora in linhas]


def _amarelos_dos_lances(lances, gols_casa, gols_fora):
    """(casa, fora), ou None quando a lista de lances nao confere com o placar."""
    gols = sum(x["tipo"].startswith("gol") for x in lances)
    if gols != (gols_casa or 0) + (gols_fora or 0):
        return None
    return tuple(
        sum(x["tipo"] == "amarelo" and x["lado"] == lado for x in lances)
        for lado in ("casa", "fora")
    )


def contagens_do_fotmob(db_path, fixture_ids):
    """
    fixture_id -> {"cartoes": (casa, fora), "escanteios": (casa, fora)}, do
    que o FotMob contou (depois_do_jogo). Os amarelos saem dos lances, e so
    quando os lances conferem com o placar (os gols todos la) - senao a
    lista pode estar incompleta. Escanteios, chutes, chutes no gol, faltas e
    defesas, das estatisticas.
    """
    if not fixture_ids:
        return {}
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DO_DEPOIS_DO_JOGO)
    saida = {}
    try:
        for fixture_id in fixture_ids:
            linha = conn.execute(
                "SELECT d.lances, d.estatisticas, p.gols_casa, p.gols_fora "
                "FROM depois_do_jogo d "
                "JOIN previsoes p ON p.fixture_id = d.fixture_id "
                "WHERE d.fixture_id = ?", (fixture_id,),
            ).fetchone()
            if not linha:
                continue
            contagem = {}
            lances = json.loads(linha[0]) if linha[0] else None
            if lances is not None:
                amarelos = _amarelos_dos_lances(lances, linha[2], linha[3])
                if amarelos is not None:
                    contagem["cartoes"] = amarelos
            estatisticas = (json.loads(linha[1]) if linha[1] else None) or {}
            for familia in ("escanteios", "chutes", "chutes_no_gol", "faltas",
                            "defesas"):
                if estatisticas.get(familia):
                    contagem[familia] = tuple(estatisticas[familia])
            if contagem:
                saida[fixture_id] = contagem
    finally:
        conn.close()
    return saida


def conferir_extras(db_path, contagens):
    """Confere os mercados de cartao e escanteio pendentes com as contagens."""
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DOS_MERCADOS)
    conferidos = 0
    with conn:
        pendentes = conn.execute(
            "SELECT fixture_id, chave FROM mercados WHERE bateu IS NULL "
            "AND (chave LIKE 'cartoes_%' OR chave LIKE 'escanteios_%' "
            "OR chave LIKE 'chutes_%' OR chave LIKE 'faltas_%' "
            "OR chave LIKE 'defesas_%')"
        ).fetchall()
        for fixture_id, chave in pendentes:
            if fixture_id not in contagens or chave not in MERCADOS_DOS_EXTRAS:
                continue
            bateu = extra_bateu(chave, contagens[fixture_id])
            if bateu is None:
                continue
            conn.execute(
                "UPDATE mercados SET bateu = ? WHERE fixture_id = ? AND chave = ?",
                (1 if bateu else 0, fixture_id, chave),
            )
            conferidos += 1
    conn.close()
    return conferidos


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


def escudos_dos_jogos(db_path, fixture_ids):
    """fixture_id -> [escudo da casa, do visitante], dos que a previsao guardou."""
    ids = [int(i) for i in fixture_ids]
    if not ids:
        return {}
    conn = _abrir(db_path)
    try:
        marcadores = ",".join("?" * len(ids))
        return {
            f: [c, v] for f, c, v in conn.execute(
                "SELECT fixture_id, escudo_casa, escudo_fora FROM previsoes "
                f"WHERE fixture_id IN ({marcadores})", ids)
            if c or v
        }
    finally:
        conn.close()
