"""
O detalhe de cada jogo em tabelas, ida e volta: desfalques, escalacoes,
lances, estatisticas e as medias dos extras da previsao. Recebe e devolve os
mesmos dicionarios de quando eram JSON numa coluna (ate 30/09/2026), na
mesma ordem de chaves; campo sem coluna e recusado (ValueError) - campo
novo = migracao nova (migracoes.py).

Tudo aqui trabalha numa conexao ja aberta: quem abre, fecha e decide a
transacao e jogos.py / previsoes.py.
"""

import sqlite3
from collections.abc import Iterable
from typing import Any

LADOS = ("casa", "fora")
TEMPOS = ("1t", "2t")


def _recusar(o_que: str, sobra: set[str]) -> None:
    if sobra:
        raise ValueError(f"{o_que} com campo sem coluna no banco: {sorted(sobra)}")


def _par(valor: Any) -> list[Any] | tuple[Any, ...]:
    if not (isinstance(valor, list | tuple) and len(valor) == 2):
        raise ValueError(f"esperava [casa, fora], veio {valor!r}")
    return valor


# --------------------------------------------------------------------------
# As medias dos extras (escanteios, cartoes, ...) de cada previsao
# --------------------------------------------------------------------------


def gravar_extras(conn: sqlite3.Connection, fixture_id: int,
                  medias: dict[str, list[float]] | None) -> None:
    """medias: {familia: [media da casa, do visitante, dispersao]} ou None."""
    conn.execute("DELETE FROM previsao_extras WHERE fixture_id = ?", (fixture_id,))
    for ordem, (familia, valores) in enumerate((medias or {}).items()):
        casa, fora, dispersao = valores
        conn.execute("INSERT INTO previsao_extras VALUES (?,?,?,?,?,?)",
                     (fixture_id, ordem, familia, casa, fora, dispersao))


def ler_extras(conn: sqlite3.Connection,
               fixture_ids: Iterable[int]) -> dict[int, dict[str, list[float]]]:
    """fixture_id -> {familia: [casa, fora, dispersao]}, dos que tem."""
    saida: dict = {}
    ids = list(fixture_ids)
    for inicio in range(0, len(ids), 500):
        lote = ids[inicio:inicio + 500]
        marcadores = ",".join("?" * len(lote))
        for fixture_id, familia, casa, fora, dispersao in conn.execute(
                "SELECT fixture_id, familia, media_casa, media_fora, dispersao "
                f"FROM previsao_extras WHERE fixture_id IN ({marcadores}) "
                "ORDER BY fixture_id, ordem", lote):
            saida.setdefault(fixture_id, {})[familia] = [casa, fora, dispersao]
    return saida


# --------------------------------------------------------------------------
# Desfalques
# --------------------------------------------------------------------------


def gravar_desfalques(conn: sqlite3.Connection, fixture_id: int,
                      desfalques: dict[str, list[dict[str, Any]]] | None) -> None:
    """{"casa": [{jogador, motivo, volta}], "fora": [...]} ou None."""
    conn.execute("DELETE FROM desfalques WHERE fixture_id = ?", (fixture_id,))
    if desfalques is None:
        return
    _recusar("desfalques", set(desfalques) - set(LADOS))
    for lado in LADOS:
        for ordem, d in enumerate(desfalques.get(lado) or []):
            _recusar("desfalque", set(d) - {"jogador", "motivo", "volta"})
            conn.execute("INSERT INTO desfalques VALUES (?,?,?,?,?,?)",
                         (fixture_id, lado, ordem, d.get("jogador"), d.get("motivo"),
                          d.get("volta")))


def ler_desfalques(conn: sqlite3.Connection,
                   fixture_id: int) -> dict[str, list[dict[str, Any]]]:
    saida: dict = {lado: [] for lado in LADOS}
    for lado, jogador, motivo, volta in conn.execute(
            "SELECT lado, jogador, motivo, volta FROM desfalques WHERE fixture_id = ? "
            "ORDER BY lado, ordem", (fixture_id,)):
        saida[lado].append({"jogador": jogador, "motivo": motivo, "volta": volta})
    return saida


# --------------------------------------------------------------------------
# Escalacoes: a prevista ('antes') e a que jogou ('depois')
# --------------------------------------------------------------------------


def gravar_escalacao(conn: sqlite3.Connection, fixture_id: int, quando: str,
                     escalacao: dict[str, Any] | None) -> None:
    """{"tipo", "casa": {"formacao", "titulares"}, "fora": {...}} ou None."""
    conn.execute("DELETE FROM escalacoes WHERE fixture_id = ? AND quando = ?",
                 (fixture_id, quando))
    conn.execute("DELETE FROM escalacao_titulares WHERE fixture_id = ? AND quando = ?",
                 (fixture_id, quando))
    if escalacao is None:
        return
    _recusar("escalacao", set(escalacao) - {"tipo", *LADOS})
    for lado in LADOS:
        _recusar("escalacao", set(escalacao[lado]) - {"formacao", "titulares"})
    conn.execute("INSERT INTO escalacoes VALUES (?,?,?,?,?)",
                 (fixture_id, quando, escalacao.get("tipo"),
                  escalacao["casa"].get("formacao"), escalacao["fora"].get("formacao")))
    for lado in LADOS:
        for ordem, jogador in enumerate(escalacao[lado].get("titulares") or []):
            conn.execute("INSERT INTO escalacao_titulares VALUES (?,?,?,?,?)",
                         (fixture_id, quando, lado, ordem, jogador))


def ler_escalacao(conn: sqlite3.Connection, fixture_id: int,
                  quando: str) -> dict[str, Any] | None:
    linha = conn.execute(
        "SELECT tipo, formacao_casa, formacao_fora FROM escalacoes "
        "WHERE fixture_id = ? AND quando = ?", (fixture_id, quando)).fetchone()
    if not linha:
        return None
    titulares: dict = {lado: [] for lado in LADOS}
    for lado, jogador in conn.execute(
            "SELECT lado, jogador FROM escalacao_titulares WHERE fixture_id = ? "
            "AND quando = ? ORDER BY lado, ordem", (fixture_id, quando)):
        titulares[lado].append(jogador)
    tipo, formacao_casa, formacao_fora = linha
    return {"tipo": tipo,
            "casa": {"formacao": formacao_casa, "titulares": titulares["casa"]},
            "fora": {"formacao": formacao_fora, "titulares": titulares["fora"]}}


# --------------------------------------------------------------------------
# Lances
# --------------------------------------------------------------------------

CAMPOS_DO_LANCE = {"tipo", "lado", "minuto", "jogador", "placar"}


def gravar_lances(conn: sqlite3.Connection, fixture_id: int,
                  lances: list[dict[str, Any]] | None) -> None:
    """[{tipo, lado, minuto, jogador, placar: [casa, fora]}] ou None."""
    conn.execute("DELETE FROM lances WHERE fixture_id = ?", (fixture_id,))
    for ordem, lance in enumerate(lances or []):
        _recusar("lance", set(lance) - CAMPOS_DO_LANCE)
        placar = _par(lance.get("placar") or [None, None])
        conn.execute("INSERT INTO lances VALUES (?,?,?,?,?,?,?,?)",
                     (fixture_id, ordem, lance.get("tipo"), lance.get("lado"),
                      lance.get("minuto"), lance.get("jogador"), placar[0], placar[1]))


def ler_lances(conn: sqlite3.Connection, fixture_id: int) -> list[dict[str, Any]]:
    return [
        {"tipo": tipo, "lado": lado, "minuto": minuto, "jogador": jogador,
         "placar": [casa, fora]}
        for tipo, lado, minuto, jogador, casa, fora in conn.execute(
            "SELECT tipo, lado, minuto, jogador, placar_casa, placar_fora FROM lances "
            "WHERE fixture_id = ? ORDER BY ordem", (fixture_id,))
    ]


# --------------------------------------------------------------------------
# Estatisticas: do jogo e de cada tempo
# --------------------------------------------------------------------------


def gravar_estatisticas(conn: sqlite3.Connection, fixture_id: int,
                        estatisticas: dict[str, Any] | None) -> int | None:
    """
    {nome: [casa, fora], ..., "por_tempo": {"1t": {...}, "2t": {...}},
    "versao": n} ou None. Devolve a versao (vai na linha do depois_do_jogo).
    """
    conn.execute("DELETE FROM estatisticas WHERE fixture_id = ?", (fixture_id,))
    if estatisticas is None:
        return None
    por_tempo = estatisticas.get("por_tempo") or {}
    _recusar("estatisticas por tempo", set(por_tempo) - set(TEMPOS))
    blocos = [("jogo", {n: v for n, v in estatisticas.items()
                        if n not in ("por_tempo", "versao")})]
    blocos += [(tempo, por_tempo[tempo]) for tempo in TEMPOS if tempo in por_tempo]
    for tempo, numeros in blocos:
        for ordem, (nome, valor) in enumerate(numeros.items()):
            casa, fora = _par(valor)
            conn.execute("INSERT INTO estatisticas VALUES (?,?,?,?,?,?)",
                         (fixture_id, tempo, ordem, nome, casa, fora))
    return estatisticas.get("versao")


def ler_estatisticas(conn: sqlite3.Connection, fixture_id: int,
                     versao: int | None) -> dict[str, Any]:
    blocos: dict = {}
    for tempo, nome, casa, fora in conn.execute(
            "SELECT tempo, nome, casa, fora FROM estatisticas WHERE fixture_id = ? "
            "ORDER BY tempo = 'jogo' DESC, tempo, ordem", (fixture_id,)):
        blocos.setdefault(tempo, {})[nome] = [casa, fora]
    saida = blocos.pop("jogo", {})
    if blocos:
        saida["por_tempo"] = blocos
    if versao is not None:
        saida["versao"] = versao
    return saida
