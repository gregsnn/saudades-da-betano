"""Os tres utilitarios que os passos usam: comandos SQL um a um, rodar e colunas."""

import sqlite3
from collections.abc import Iterator


def comandos(sql: str) -> Iterator[str]:
    """Os comandos de um texto SQL, um a um (o ; de comentario nao corta)."""
    inicio = 0
    for i, letra in enumerate(sql):
        if letra == ";" and sqlite3.complete_statement(sql[inicio:i + 1]):
            yield sql[inicio:i + 1]
            inicio = i + 1


def rodar(conn: sqlite3.Connection, sql: str) -> None:
    # Um por um, e nao executescript: esse faz COMMIT antes, e o passo
    # deixaria de ser uma transacao so.
    for comando in comandos(sql):
        conn.execute(comando)


def colunas(conn: sqlite3.Connection, tabela: str) -> set[str]:
    return {linha[1] for linha in conn.execute(f"PRAGMA table_info({tabela})")}
