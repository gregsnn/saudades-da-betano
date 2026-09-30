"""
Abrir o banco: `_abrir` para quem grava (poe a estrutura em dia antes,
migracoes.py); `_so_leitura` e `_uma` para quem so le (a tela, os
bilhetes).
"""

import os
import sqlite3
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from banco import migracoes

# O caminho do banco, como chega de todo lado: texto (opcoes, testes) ou Path.
Caminho = str | os.PathLike[str]
# Uma linha do SQLite: os valores na ordem do SELECT.
Linha = tuple[Any, ...]
# Um registro como dicionario (a previsao, o bilhete, o jogo): o formato
# dos JSON do projeto, que o banco recebe e devolve.
Dado = dict[str, Any]


def _abrir(db_path: Caminho) -> sqlite3.Connection:
    """O banco aberto para ler e gravar, com a estrutura em dia (migracoes.py)."""
    conn = sqlite3.connect(db_path)
    migracoes.migrar(conn)
    return conn


def enxugar_arquivo(db_path: Caminho, fracao_vazia: float = 0.2) -> bool:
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


def _so_leitura(db_path: Caminho) -> sqlite3.Connection:
    """O banco aberto so para ler (quem so le nunca trava quem grava)."""
    return sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)


def _uma(conn: sqlite3.Connection, sql: str,
         parametros: Sequence[Any]) -> Linha | None:
    """Uma linha, ou None se nao ha ou a tabela ainda nao existe (banco velho)."""
    try:
        return conn.execute(sql, parametros).fetchone()
    except sqlite3.OperationalError:
        return None
