"""
A tabela previsoes: guardar o que foi previsto, conferir contra o placar e
medir o acerto (calibracao, log loss contra as taxas de referencia).
"""

import math
import sqlite3
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from banco import detalhes_do_jogo
from banco.conexao import Caminho, Dado, _abrir
from fontes.identidade_do_jogo import fonte_do_placar
from modelo.mercado import VERSAO as VERSAO_DAS_ODDS
from modelo.modelo_de_gols import MODEL_VERSION


def _medias_dos_extras(extras: Dado | None) -> dict[str, list[float]] | None:
    """
    {familia: [media da casa, media do visitante, dispersao por time]}: o
    que o bilhete ao vivo precisa para projetar cartoes, escanteios, chutes,
    faltas e defesas ate o fim (modelo.ao_vivo). Tabela previsao_extras.
    """
    if not extras:
        return None
    return {
        familia: [round(e["casa"], 3), round(e["fora"], 3),
                  round((e.get("dispersao") or {}).get("time", 1.0), 3)]
        for familia, e in extras.items() if "casa" in e and "fora" in e
    }


def guardar_previsoes(db_path: Caminho, previsoes: Iterable[Dado]) -> None:
    """
    Guarda a previsao, e a refaz a cada execucao ate o resultado entrar;
    dai ela congela. A data acompanha o jogo remarcado (desde 02/10/2026:
    antes ficava a primeira, e o jogo de Bogota adiado de 01 para 04/10
    parecia "sem placar" com os bilhetes dele presos).
    """
    agora = datetime.now(UTC).isoformat(timespec="seconds")
    conn = _abrir(db_path)
    with conn:
        for p in previsoes:
            gravou = conn.execute(
                """
                INSERT INTO previsoes (
                    fixture_id, criado_em, atualizado_em, data_jogo, liga,
                    casa, fora, lambda_casa, lambda_fora, jogos_casa,
                    jogos_fora, p_casa, p_empate, p_fora, p_over_1_5,
                    p_over_2_5, p_over_3_5, p_btts, p_casa_marca, p_fora_marca,
                    versao, escudo_casa, escudo_fora
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(fixture_id) DO UPDATE SET
                    atualizado_em = excluded.atualizado_em,
                    data_jogo     = excluded.data_jogo,
                    casa          = excluded.casa,
                    fora          = excluded.fora,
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
                    p.get("home_crest") or None, p.get("away_crest") or None,
                ),
            ).rowcount
            # Congelada (ja conferida), as medias tambem ficam.
            if gravou:
                detalhes_do_jogo.gravar_extras(
                    conn, p["fixture_id"], _medias_dos_extras(p.get("extras")))
    conn.close()


def conferir_previsoes(db_path: Caminho, fixture_rows: Iterable[Dado]) -> int:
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
                SET gols_casa = ?, gols_fora = ?, arbitro = ?, fonte_do_placar = ?
                WHERE fixture_id = ? AND gols_casa IS NULL
                """,
                (
                    f["home_goals"], f["away_goals"], f.get("referee"),
                    fonte_do_placar(f), f["fixture_id"],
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


def calibracao_medida(db_path: Caminho, coluna: str = "p_over_2_5",
                      faixas: int = 5) -> list[Dado]:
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
    aconteceu = _EVENTOS_DA_CALIBRACAO.get(coluna, lambda _gc, _gf: False)

    baldes: list[list] = [[] for _ in range(faixas)]
    for p, gc, gf in linhas:
        idx = min(int(p * faixas), faixas - 1)
        baldes[idx].append((p, aconteceu(gc, gf)))
    return _resumir_as_faixas(baldes, faixas)


# O que precisa acontecer para a coluna valer 1 (coluna desconhecida: nunca).
_EVENTOS_DA_CALIBRACAO = {
    "p_over_2_5": lambda gc, gf: gc + gf >= 3,
    "p_over_1_5": lambda gc, gf: gc + gf >= 2,
    "p_over_3_5": lambda gc, gf: gc + gf >= 4,
    "p_btts": lambda gc, gf: gc >= 1 and gf >= 1,
    "p_casa": lambda gc, gf: gc > gf,
}


def _resumir_as_faixas(baldes: list[list], faixas: int) -> list[Dado]:
    """O previsto e o observado de cada faixa que tem jogo."""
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


def taxas_de_referencia(resultados: Iterable[Dado]) -> dict[str, float]:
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


def acerto_do_modelo(db_path: Caminho, das_odds: bool | None = None,
                    referencia: dict[str, float] | None = None) -> list[Dado]:
    """
    Quanto o modelo acerta, e se ele bate o chute preguicoso.

    Brier  - erro quadratico medio da probabilidade. Menor e melhor.
    Log loss - pune com forca quem crava alto e erra. Menor e melhor.
    Ganho  - quanto o modelo melhora sobre prever sempre a taxa historica
             do mercado (`referencia`, de taxas_de_referencia). Zero
             significa que ele nao esta agregando nada, e negativo
             significa que atrapalha.

    `das_odds`: so as previsoes que sairam da media das odds (True) ou so as
    do calculo do app (False). None: todas.

    Sem `referencia`, o chute e a taxa dos proprios jogos conferidos - que
    so se conhece depois deles. Com poucos jogos essa regua e injusta: na
    rodada de 20/09/2026 o ambas marcam saiu em 11 de 13, e o modelo, que
    dizia ~50% (a taxa de sempre), aparecia 92% pior que um chute de 85%.
    """
    conn = _abrir(db_path)
    filtro = "" if das_odds is None else (
        f" AND versao IS {'' if das_odds else 'NOT '}?")
    parametros = () if das_odds is None else (VERSAO_DAS_ODDS,)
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


# --------------------------------------------------------------------------
# Com o jogo rolando: o que foi previsto antes, para projetar o resto
# --------------------------------------------------------------------------

# Abaixo disso a media de gols conferidos da liga e ruido.
JOGOS_MINIMOS_PARA_MEDIA = 30

# Cada previsao ja e uma media de gols esperados, nao um placar: poucas
# bastam para a media delas ficar estavel.
PREVISOES_MINIMAS_PARA_MEDIA = 10


def previsoes_dos_jogos(db_path: Caminho,
                        fixture_ids: Iterable[int]) -> dict[int, Dado]:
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
            f"lambda_fora, escudo_casa, escudo_fora, versao FROM previsoes "
            f"WHERE fixture_id IN ({marcadores})",
            ids,
        ).fetchall()
        extras = detalhes_do_jogo.ler_extras(conexao, ids)
    finally:
        conexao.close()
    return {
        fixture_id: {
            "casa": casa, "fora": fora, "liga": liga, "data": data_jogo,
            "lambda_casa": lambda_casa, "lambda_fora": lambda_fora,
            "extras": extras.get(fixture_id, {}),
            "escudos": [escudo_casa, escudo_fora],
            "versao": versao,
        }
        for (fixture_id, casa, fora, liga, data_jogo, lambda_casa, lambda_fora,
             escudo_casa, escudo_fora, versao) in linhas
    }


def previsoes_entre(db_path: Caminho, desde: str, ate: str,
                   ligas: Iterable[str]) -> dict[int, Dado]:
    """
    {fixture_id: {"casa", "fora", "data"}} dos jogos previstos das `ligas`
    que comecam entre `desde` e `ate` (ISO, UTC).
    """
    ligas = list(ligas)
    if not ligas:
        return {}
    conexao = _abrir(db_path)
    try:
        marcadores = ",".join("?" * len(ligas))
        linhas = conexao.execute(
            "SELECT fixture_id, casa, fora, data_jogo, liga FROM previsoes "
            "WHERE substr(data_jogo, 1, 19) BETWEEN ? AND ? "
            f"AND liga IN ({marcadores})",
            [desde[:19], ate[:19], *ligas],
        ).fetchall()
    finally:
        conexao.close()
    return {f: {"casa": c, "fora": v, "data": d, "liga": liga}
            for f, c, v, d, liga in linhas}


def media_de_gols_da_liga(db_path: Caminho, liga: str) -> float | None:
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


def previsoes_conferidas(db_path: Caminho) -> list[Dado]:
    """
    Toda previsao que ja tem placar, com o que foi dito antes do jogo. E o
    material da aba de revisao (modelo.revisao).
    """
    conexao = _abrir(db_path)
    try:
        cursor = conexao.execute(
            "SELECT fixture_id, data_jogo, liga, casa, fora, lambda_casa, "
            "lambda_fora, p_casa, p_empate, p_fora, p_over_1_5, p_over_2_5, "
            "p_over_3_5, p_btts, p_casa_marca, p_fora_marca, gols_casa, gols_fora, "
            "versao FROM previsoes "
            "WHERE gols_casa IS NOT NULL AND gols_fora IS NOT NULL"
        )
        colunas = [descricao[0] for descricao in cursor.description]
        return [dict(zip(colunas, linha, strict=True)) for linha in cursor]
    finally:
        conexao.close()


def dias_com_jogo_a_conferir(db_path: Caminho, id_minimo: int, agora: datetime,
                             horas: int = 30, atras: int = 12) -> list[date]:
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


def datas_marcadas(db_path: Caminho, fixture_ids: Iterable[int]) -> dict[int, str]:
    """fixture_id -> a data guardada, dos jogos pedidos ainda sem resultado."""
    ids = [int(i) for i in fixture_ids]
    if not ids or not Path(db_path).exists():
        return {}
    conexao = _abrir(db_path)
    try:
        saida: dict[int, str] = {}
        for inicio in range(0, len(ids), 500):
            lote = ids[inicio:inicio + 500]
            saida.update(conexao.execute(
                "SELECT fixture_id, data_jogo FROM previsoes WHERE gols_casa IS NULL "
                f"AND fixture_id IN ({','.join('?' * len(lote))})", lote).fetchall())
        return saida
    finally:
        conexao.close()


def previsto_antes(db_path: Caminho, fixture_ids: Iterable[int]) -> dict[int, Dado]:
    """
    fixture_id -> o que dissemos antes do jogo (gols esperados, mais de 2.5,
    ambas marcam), para os que tem previsao. So le: a conferencia e a de
    conferir_previsoes. Banco sem a tabela ainda: vazio.
    """
    if not fixture_ids or not db_path or not Path(db_path).exists():
        return {}
    conexao = sqlite3.connect(db_path)
    try:
        achados, lista = {}, list(fixture_ids)
        # SQLite tem teto de variaveis por consulta; vai em lotes.
        for inicio in range(0, len(lista), 500):
            lote = lista[inicio:inicio + 500]
            marcadores = ",".join("?" * len(lote))
            for linha in conexao.execute(
                f"""
                SELECT fixture_id, lambda_casa, lambda_fora, p_over_2_5, p_btts
                FROM previsoes WHERE fixture_id IN ({marcadores})
                """,
                lote,
            ):
                achados[linha[0]] = {
                    "gols_esperados": (linha[1] or 0) + (linha[2] or 0),
                    "over_2_5": linha[3],
                    "btts": linha[4],
                }
        return achados
    except sqlite3.Error:
        return {}
    finally:
        conexao.close()
