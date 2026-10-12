"""
A tabela jogos_fontes: o mesmo jogo visto por mais de uma fonte (a regra de
quem e quem e quem tem razao no placar mora em fontes/identidade_do_jogo.py;
aqui so se le e se grava).
"""

from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from banco.conexao import Caminho, Dado, _abrir

COLUNAS = ("fonte", "id_na_fonte", "jogo_id", "liga", "casa", "fora", "data_jogo",
           "gols_casa", "gols_fora", "gols_casa_ht", "gols_fora_ht", "placar_de")


def _par(valor: Any) -> tuple[Any, Any]:
    return tuple(valor) if valor else (None, None)


def guardar_observacoes(db_path: Caminho, observacoes: Iterable[Dado]) -> list[Dado]:
    """
    Guarda o que as fontes disseram do jogo (ver fontes/identidade_do_jogo.py
    para o formato). Uma observacao nova ganha um jogo_id so dela; uma que ja
    estava mantem o jogo em que esta, e so troca o placar quando a fonte traz
    um (sem placar nao apaga o que ja tinha). Devolve as observacoes cujo
    placar entrou ou mudou - quem chama avisa das que discordam.
    """
    agora = datetime.now(UTC).isoformat(timespec="seconds")
    mudaram = []
    conn = _abrir(db_path)
    with conn:
        for o in observacoes:
            chave = (o["fonte"], str(o["id"]))
            antes = conn.execute(
                "SELECT gols_casa, gols_fora FROM jogos_fontes "
                "WHERE fonte = ? AND id_na_fonte = ?", chave).fetchone()
            gols, intervalo = _par(o.get("gols")), _par(o.get("gols_ht"))
            conn.execute(
                """
                INSERT INTO jogos_fontes (fonte, id_na_fonte, jogo_id, liga, casa,
                    fora, data_jogo, gols_casa, gols_fora, gols_casa_ht,
                    gols_fora_ht, placar_de, mudou_em)
                VALUES (?, ?, (SELECT COALESCE(MAX(jogo_id), 0) + 1 FROM jogos_fontes),
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(fonte, id_na_fonte) DO UPDATE SET
                    liga = excluded.liga, casa = excluded.casa, fora = excluded.fora,
                    data_jogo = excluded.data_jogo,
                    gols_casa = COALESCE(excluded.gols_casa, gols_casa),
                    gols_fora = COALESCE(excluded.gols_fora, gols_fora),
                    gols_casa_ht = COALESCE(excluded.gols_casa_ht, gols_casa_ht),
                    gols_fora_ht = COALESCE(excluded.gols_fora_ht, gols_fora_ht),
                    placar_de = CASE WHEN excluded.gols_casa IS NULL THEN placar_de
                                     ELSE excluded.placar_de END,
                    mudou_em = CASE WHEN excluded.gols_casa IS NOT NULL
                                         AND (gols_casa IS NOT excluded.gols_casa
                                              OR gols_fora IS NOT excluded.gols_fora)
                                    THEN excluded.mudou_em ELSE mudou_em END
                """,
                (*chave, o["liga"], o["casa"], o["fora"], o["data"], *gols,
                 *intervalo, o.get("placar_de"), agora))
            if gols[0] is not None and (antes is None or tuple(antes) != gols):
                mudaram.append(o)
    conn.close()
    return mudaram


def observacoes_desde(db_path: Caminho, desde: str) -> list[Dado]:
    """As observacoes de `desde` (ISO) em diante (fontes/identidade_do_jogo)."""
    conn = _abrir(db_path)
    try:
        linhas = conn.execute(
            f"SELECT {', '.join(COLUNAS)} FROM jogos_fontes "
            "WHERE substr(data_jogo, 1, 19) >= ? "
            "ORDER BY data_jogo, fonte, id_na_fonte",
            (desde[:19],)).fetchall()
    finally:
        conn.close()
    saida = []
    for (fonte, id_, jogo, liga, casa, fora, data, gc, gf, gc_ht, gf_ht,
         placar_de) in linhas:
        saida.append({
            "fonte": fonte, "id": id_, "grupo": jogo, "liga": liga, "casa": casa,
            "fora": fora, "data": data, "placar_de": placar_de,
            "gols": (gc, gf) if gc is not None and gf is not None else None,
            "gols_ht": (gc_ht, gf_ht) if gc_ht is not None and gf_ht is not None
            else None,
        })
    return saida


def religar_observacoes(db_path: Caminho,
                        grupos: Iterable[Iterable[tuple[str, str]]]) -> int:
    """
    Cada grupo de (fonte, id) que e o mesmo jogo passa a dividir o jogo_id
    (o menor que algum deles ja tinha). Devolve quantas linhas mudaram de
    jogo; rodar de novo nao muda nada.
    """
    mudaram = 0
    conn = _abrir(db_path)
    with conn:
        for grupo in grupos:
            chaves = list(grupo)
            if len(chaves) < 2:
                continue
            ids = [conn.execute(
                "SELECT jogo_id FROM jogos_fontes WHERE fonte = ? AND id_na_fonte = ?",
                chave).fetchone()[0] for chave in chaves]
            alvo = min(ids)
            for chave, atual in zip(chaves, ids, strict=True):
                if atual != alvo:
                    mudaram += conn.execute(
                        "UPDATE jogos_fontes SET jogo_id = ? "
                        "WHERE fonte = ? AND id_na_fonte = ?", (alvo, *chave)).rowcount
    conn.close()
    return mudaram


def previsoes_vistas(db_path: Caminho, desde: str, ate: str) -> list[Dado]:
    """
    O que cada fonte listou: as previsoes de jogos entre `desde` e `ate`
    (ISO), com `aberta` dizendo se ainda faltam o placar (e o jogo nao saiu
    de jogo: cancelado, adiado).
    """
    conn = _abrir(db_path)
    try:
        linhas = conn.execute(
            "SELECT fixture_id, liga, casa, fora, data_jogo, "
            "gols_casa IS NULL AND fixture_id NOT IN "
            "(SELECT fixture_id FROM jogos_fora_de_jogo) FROM previsoes "
            "WHERE substr(data_jogo, 1, 19) BETWEEN ? AND ? ORDER BY data_jogo",
            (desde[:19], ate[:19])).fetchall()
    finally:
        conn.close()
    return [{"fixture_id": f, "league": liga, "home": casa, "away": fora,
             "date": data, "aberta": bool(aberta)}
            for f, liga, casa, fora, data, aberta in linhas]


def ids_do_mesmo_jogo(db_path: Caminho, fixture_ids: Iterable[int],
                      fonte: str) -> dict[int, str]:
    """
    fixture_id -> id_na_fonte, para quem tem um irmao (o mesmo jogo) em
    `fonte`: o jogo da planilha cujo irmao do FotMob traz os numeros.
    """
    ids = [int(i) for i in fixture_ids]
    if not ids:
        return {}
    conn = _abrir(db_path)
    try:
        saida: dict[int, str] = {}
        for inicio in range(0, len(ids), 500):
            lote = ids[inicio:inicio + 500]
            marcas = ",".join("?" * len(lote))
            saida.update({
                int(meu): irmao for meu, irmao in conn.execute(
                    f"""
                    SELECT a.id_na_fonte, b.id_na_fonte FROM jogos_fontes a
                    JOIN jogos_fontes b ON b.jogo_id = a.jogo_id AND b.fonte = ?
                    WHERE a.fonte != ? AND CAST(a.id_na_fonte AS INTEGER) IN ({marcas})
                    """, (fonte, fonte, *lote))})
    finally:
        conn.close()
    return saida


def podar_observacoes(db_path: Caminho, antes_de: str) -> int:
    """Tira os jogos de antes de `antes_de` (ISO): o banco sobe a cada 2 h."""
    conn = _abrir(db_path)
    with conn:
        apagadas = conn.execute(
            "DELETE FROM jogos_fontes WHERE substr(data_jogo, 1, 19) < ?",
            (antes_de[:19],)).rowcount
    conn.close()
    return apagadas
