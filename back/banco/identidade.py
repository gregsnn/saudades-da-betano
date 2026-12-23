"""
A tabela jogos_fontes: o mesmo jogo visto por mais de uma fonte (a regra de
quem e quem e quem tem razao no placar mora em fontes/identidade_do_jogo.py;
aqui so se le e se grava).
"""

from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from banco.conexao import Caminho, Dado, _abrir
from fontes.identidade_do_jogo import FLASHSCORE

COLUNAS = ("fonte", "id_na_fonte", "jogo_id", "liga", "casa", "fora", "data_jogo",
           "gols_casa", "gols_fora", "gols_casa_ht", "gols_fora_ht", "placar_de")
# O que uma observacao nova pode mudar numa linha que ja existe.
DADOS = COLUNAS[3:]


def _par(valor: Any) -> tuple[Any, Any]:
    return tuple(valor) if valor else (None, None)


def _dados(o: Dado, antes: tuple[Any, ...] | None) -> tuple[Any, ...]:
    """
    Os DADOS da linha depois desta observacao: o que ela traz, e do que ja
    estava so o que ela nao traz (sem placar nao apaga o placar de antes).
    """
    gols, intervalo = _par(o.get("gols")), _par(o.get("gols_ht"))
    novos = [o["liga"], o["casa"], o["fora"], o["data"], *gols, *intervalo,
             o.get("placar_de")]
    if antes is None:
        return tuple(novos)
    antigos = antes[3:]        # liga, casa, fora, data_jogo, 4 gols, placar_de
    if gols[0] is None:
        novos[4:8] = antigos[4:8]
        novos[8] = antigos[8]
    elif intervalo[0] is None:
        novos[6:8] = antigos[6:8]
    return tuple(novos)


def guardar_observacoes(db_path: Caminho, observacoes: Iterable[Dado]) -> list[Dado]:
    """
    Guarda o que as fontes disseram do jogo (ver fontes/identidade_do_jogo.py
    para o formato). Uma observacao nova ganha um jogo_id so dela; uma que ja
    estava mantem o jogo em que esta, e so troca o que mudou - linha igual
    nao e reescrita (o banco e copiado todo dia). Devolve as
    observacoes cujo placar entrou ou mudou: quem chama avisa das que
    discordam.
    """
    agora = datetime.now(UTC).isoformat(timespec="seconds")
    mudaram = []
    conn = _abrir(db_path)
    with conn:
        existentes = {
            (linha[0], linha[1]): linha for linha in conn.execute(
                f"SELECT {', '.join(COLUNAS)} FROM jogos_fontes")}
        proximo = max((linha[2] for linha in existentes.values()), default=0)
        for o in observacoes:
            chave = (o["fonte"], str(o["id"]))
            antes = existentes.get(chave)
            dados = _dados(o, antes)
            if antes is not None and tuple(antes[3:]) == dados:
                continue
            if antes is None:
                proximo += 1
                conn.execute(
                    f"INSERT INTO jogos_fontes ({', '.join(COLUNAS)}, mudou_em) "
                    f"VALUES ({', '.join('?' * (len(COLUNAS) + 1))})",
                    (*chave, proximo, *dados, agora))
                existentes[chave] = (*chave, proximo, *dados)
            else:
                conn.execute(
                    f"UPDATE jogos_fontes SET {', '.join(c + ' = ?' for c in DADOS)}"
                    ", mudou_em = ? WHERE fonte = ? AND id_na_fonte = ?",
                    (*dados, agora, *chave))
                existentes[chave] = (*chave, antes[2], *dados)
            gols = _par(o.get("gols"))
            if gols[0] is not None and (antes is None or tuple(antes[7:9]) != gols):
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
            "fonte": fonte, "id": id_, "jogo_id": jogo, "liga": liga, "casa": casa,
            "fora": fora, "data": data, "placar_de": placar_de,
            "gols": (gc, gf) if gc is not None and gf is not None else None,
            "gols_ht": (gc_ht, gf_ht) if gc_ht is not None and gf_ht is not None
            else None,
        })
    return saida


def religar_observacoes(db_path: Caminho, grupos: Iterable[Iterable[Dado]]) -> int:
    """
    Cada grupo de observacoes (as que `observacoes_desde` devolveu) que e o
    mesmo jogo passa a dividir um jogo_id: o menor que algum deles ja tinha.
    Quem deixou de ser o mesmo jogo (os dados mudaram) ganha um jogo_id novo
    em vez de seguir dividindo o do outro. Devolve quantas linhas mudaram de
    jogo; rodar de novo com os mesmos grupos nao muda nada.
    """
    listas = sorted((list(g) for g in grupos),
                    key=lambda g: min(o["jogo_id"] for o in g))
    conn = _abrir(db_path)
    mudaram = 0
    with conn:
        proximo = conn.execute(
            "SELECT COALESCE(MAX(jogo_id), 0) FROM jogos_fontes").fetchone()[0]
        usados: set[int] = set()
        for grupo in listas:
            alvo = min(o["jogo_id"] for o in grupo)
            if alvo in usados:
                proximo += 1
                alvo = proximo
            usados.add(alvo)
            for o in grupo:
                if o["jogo_id"] != alvo:
                    mudaram += conn.execute(
                        "UPDATE jogos_fontes SET jogo_id = ? "
                        "WHERE fonte = ? AND id_na_fonte = ?",
                        (alvo, o["fonte"], o["id"])).rowcount
    conn.close()
    return mudaram


def previsoes_vistas(db_path: Caminho, desde: str, ate: str) -> list[Dado]:
    """
    O que cada fonte listou: as previsoes de jogos entre `desde` e `ate`
    (ISO), com `aberta` dizendo se ainda faltam o placar (e o jogo nao saiu
    de jogo: cancelado, adiado). O adiado que ganhou horario novo volta a
    contar: seis jogos da La Liga de 20/12/2026 ficaram sem placar por isso.
    """
    conn = _abrir(db_path)
    try:
        linhas = conn.execute(
            "SELECT fixture_id, liga, casa, fora, data_jogo, "
            "gols_casa IS NULL AND fixture_id NOT IN "
            "(SELECT f.fixture_id FROM jogos_fora_de_jogo f WHERE f.inicio IS NULL "
            "OR substr(f.inicio, 1, 16) >= substr(previsoes.data_jogo, 1, 16)) "
            "FROM previsoes "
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
    `fonte`: o jogo da planilha cujo irmao do FotMob traz os numeros. So as
    fontes de id numerico (o do Flashscore e texto) tem previsao.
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
                    WHERE a.fonte NOT IN (?, ?)
                      AND CAST(a.id_na_fonte AS INTEGER) IN ({marcas})
                    """, (fonte, fonte, FLASHSCORE, *lote))})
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
