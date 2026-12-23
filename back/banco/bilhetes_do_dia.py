"""
Os bilhetes que o pipeline monta sozinho (modelo/bilhetes_automaticos), em
tres tabelas: bilhetes (um por linha, na ordem do dia), bilhete_selecoes
(cada selecao) e bilhete_partes (as partes de uma selecao combinada,
"home_win+over_2_5"). O que eles querem dizer (nomes, conferencia, banca)
mora em modelo/bilhetes; aqui, so guardar e ler.

Campo ausente vira NULL, e NULL volta ausente (o bilhete dos testes tem so
o que o teste usa).

Ate 30/09/2026 cada bilhete era um JSON numa coluna so. Em tabela, da para
perguntar ao banco ("quantas selecoes de escanteio bateram nas multiplas
zebra") sem carregar tudo no Python. O que entra sai igual, na mesma ordem
de chaves; campo sem coluna aqui e recusado (ValueError), para nada se
perder calado - campo novo no bilhete = migracao nova.
"""

import sqlite3
from pathlib import Path
from typing import Any

from banco.conexao import Caminho, Dado, Linha, _abrir

CAMPOS_DO_BILHETE = ("nome", "estrategia", "tipo", "origem", "criado_em",
                     "comentario", "valor")
CAMPOS_DA_SELECAO = {"fixture_id", "chave", "jogo", "liga", "inicio", "mercado",
                     "prob", "escudos", "ao_vivo", "partes", "aproximada", "roteiro"}
CAMPOS_DO_AO_VIVO = {"minuto", "placar", "momento"}


def _conferir_campos(dia: str, bilhete: Dado) -> None:
    # O dia e a coluna: pode vir no bilhete (o lido do banco traz), se for o mesmo.
    if bilhete.get("dia", dia) != dia:
        raise ValueError(f"bilhete do dia {bilhete['dia']} gravado em {dia}")
    sobra = set(bilhete) - {*CAMPOS_DO_BILHETE, "selecoes", "dia"}
    for s in bilhete["selecoes"]:
        sobra |= set(s) - CAMPOS_DA_SELECAO
        sobra |= set(s.get("ao_vivo") or {}) - CAMPOS_DO_AO_VIVO
        for p in s.get("partes") or []:
            sobra |= set(p) - {"chave", "mercado"}
    if sobra:
        raise ValueError(f"campo do bilhete sem coluna no banco: {sorted(sobra)}")


def _inserir(conn: sqlite3.Connection, dia: str, ordem: int,
             bilhete: Dado) -> None:
    _conferir_campos(dia, bilhete)
    conn.execute("DELETE FROM bilhete_selecoes WHERE dia = ? AND bilhete = ?",
                 (dia, ordem))
    conn.execute("DELETE FROM bilhete_partes WHERE dia = ? AND bilhete = ?",
                 (dia, ordem))
    conn.execute(
        "INSERT OR REPLACE INTO bilhetes (dia, ordem, nome, estrategia, tipo, "
        "origem, criado_em, comentario, valor) VALUES (?,?,?,?,?,?,?,?,?)",
        (dia, ordem, *(bilhete.get(c) for c in CAMPOS_DO_BILHETE)),
    )
    for i, s in enumerate(bilhete["selecoes"]):
        escudos = s.get("escudos") or [None, None]
        ao_vivo = s.get("ao_vivo")
        placar = (ao_vivo or {}).get("placar") or [None, None]
        conn.execute(
            "INSERT INTO bilhete_selecoes (dia, bilhete, ordem, fixture_id, chave, "
            "jogo, liga, inicio, mercado, prob, escudo_casa, escudo_fora, ao_vivo, "
            "minuto, placar_casa, placar_fora, momento, aproximada, roteiro) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (dia, ordem, i, s["fixture_id"], s["chave"], s.get("jogo"),
             s.get("liga"), s.get("inicio"), s.get("mercado"), s.get("prob"),
             escudos[0], escudos[1],
             1 if ao_vivo is not None else 0,
             (ao_vivo or {}).get("minuto"), placar[0], placar[1],
             (ao_vivo or {}).get("momento"),
             None if "aproximada" not in s else int(s["aproximada"]),
             s.get("roteiro")),
        )
        for j, p in enumerate(s.get("partes") or []):
            conn.execute(
                "INSERT INTO bilhete_partes (dia, bilhete, selecao, ordem, chave, "
                "mercado) VALUES (?,?,?,?,?,?)",
                (dia, ordem, i, j, p["chave"], p["mercado"]),
            )


def _se_tem(destino: Dado, **campos: Any) -> None:
    destino.update({c: v for c, v in campos.items() if v is not None})


def _selecao(linha: Linha, partes: list[Dado]) -> Dado:
    (fixture_id, chave, jogo, liga, inicio, mercado, prob, escudo_casa,
     escudo_fora, ao_vivo, minuto, placar_casa, placar_fora, momento,
     aproximada, roteiro) = linha
    s = {"fixture_id": fixture_id, "chave": chave}
    _se_tem(s, jogo=jogo, liga=liga, inicio=inicio)
    # A mesma ordem de chaves de quem monta: a de antes do jogo poe os
    # escudos antes do mercado; a ao vivo, depois da chance.
    escudos = [escudo_casa, escudo_fora] if escudo_casa or escudo_fora else None
    if escudos and not ao_vivo:
        s["escudos"] = escudos
    _se_tem(s, mercado=mercado, prob=prob)
    if aproximada is not None:
        s["partes"] = partes
        s["aproximada"] = bool(aproximada)
    if ao_vivo:
        if escudos:
            s["escudos"] = escudos
        s["ao_vivo"] = {"minuto": minuto, "placar": [placar_casa, placar_fora]}
        if momento is not None:
            s["ao_vivo"]["momento"] = momento
    # Por ultimo, como a multipla poe (multiplas._com_roteiro).
    _se_tem(s, roteiro=roteiro)
    return s


def bilhetes_gravados(db_path: Caminho,
                      dia: str | None = None) -> list[tuple[str, Dado]]:
    """[(dia, bilhete)] de um dia (ou de todos), na ordem em que foram gravados."""
    if not Path(db_path).exists():
        return []
    conn = _abrir(db_path)
    try:
        filtro, parametros = ("WHERE dia = ?", (dia,)) if dia else ("", ())
        bilhetes = conn.execute(
            f"SELECT dia, ordem, {', '.join(CAMPOS_DO_BILHETE)} FROM bilhetes "
            f"{filtro} ORDER BY dia, ordem", parametros).fetchall()
        selecoes: dict = {}
        for d, b, *linha in conn.execute(
                "SELECT dia, bilhete, fixture_id, chave, jogo, liga, inicio, mercado, "
                "prob, escudo_casa, escudo_fora, ao_vivo, minuto, placar_casa, "
                "placar_fora, momento, aproximada, roteiro, ordem "
                f"FROM bilhete_selecoes {filtro} ORDER BY dia, bilhete, ordem",
                parametros):
            selecoes.setdefault((d, b), []).append((linha[-1], linha[:-1]))
        partes: dict = {}
        for d, b, s, chave, mercado in conn.execute(
                "SELECT dia, bilhete, selecao, chave, mercado FROM bilhete_partes "
                f"{filtro} ORDER BY dia, bilhete, selecao, ordem", parametros):
            partes.setdefault((d, b, s), []).append(
                {"chave": chave, "mercado": mercado})
    finally:
        conn.close()
    return [
        (d, {**{c: v for c, v in zip(CAMPOS_DO_BILHETE, campos, strict=True)
                if v is not None},
             "selecoes": [_selecao(linha, partes.get((d, ordem, i), []))
                          for i, linha in selecoes.get((d, ordem), [])]})
        for d, ordem, *campos in bilhetes
    ]


def gravar_bilhetes(db_path: Caminho, dia: str, bilhetes: list[Dado],
                    acrescentar: bool = False) -> None:
    """Grava os bilhetes do dia; `acrescentar` poe depois dos que ja estao la."""
    conn = _abrir(db_path)
    try:
        inicio = 0
        with conn:
            # Reserva a vez antes de ler a ordem: o pipeline e a tela (o bilhete
            # do dono) gravam de processos diferentes no mesmo dia.
            conn.execute("BEGIN IMMEDIATE")
            if acrescentar:
                # Depois do maior, nao da contagem: com um buraco na ordem
                # (bilhete apagado), a contagem caia em cima de um que existe.
                inicio = conn.execute(
                    "SELECT COALESCE(MAX(ordem) + 1, 0) FROM bilhetes "
                    "WHERE dia = ?", (dia,)).fetchone()[0]
            for ordem, b in enumerate(bilhetes, start=inicio):
                _inserir(conn, dia, ordem, b)
    finally:
        conn.close()


def apagar_bilhete_a_mao(db_path: Caminho, dia: str, criado_em: str,
                         nome: str) -> None:
    """Apaga um bilhete feito a mao, com as selecoes; os automaticos, nunca."""
    conn = _abrir(db_path)
    try:
        with conn:
            for (ordem,) in conn.execute(
                    "SELECT ordem FROM bilhetes WHERE dia = ? AND criado_em = ? "
                    "AND nome = ? AND origem = 'manual'",
                    (dia, criado_em, nome)).fetchall():
                for tabela, coluna in (("bilhete_partes", "bilhete"),
                                       ("bilhete_selecoes", "bilhete"),
                                       ("bilhetes", "ordem")):
                    conn.execute(f"DELETE FROM {tabela} WHERE dia = ? "
                                 f"AND {coluna} = ?", (dia, ordem))
    finally:
        conn.close()
