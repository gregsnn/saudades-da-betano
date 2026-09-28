"""
A tabela bilhetes_automaticos: os bilhetes que o pipeline monta sozinho
(modelo/bilhetes_automaticos), um por linha, em JSON, na ordem do dia. O
que eles querem dizer (nomes, conferencia, banca) mora em modelo/bilhetes.py;
aqui, so guardar e ler.
"""

import json
import sqlite3
from pathlib import Path

ESTRUTURA_DOS_BILHETES = """
CREATE TABLE IF NOT EXISTS bilhetes_automaticos (
    dia     TEXT NOT NULL,
    ordem   INTEGER NOT NULL,
    bilhete TEXT NOT NULL,
    PRIMARY KEY (dia, ordem)
);
"""


def _conectar(db_path):
    conn = sqlite3.connect(db_path)
    conn.executescript(ESTRUTURA_DOS_BILHETES)
    return conn


def bilhetes_gravados(db_path, dia=None):
    """[(dia, bilhete)] de um dia (ou de todos), na ordem em que foram gravados."""
    if not Path(db_path).exists():
        return []
    conn = _conectar(db_path)
    try:
        if dia:
            linhas = conn.execute(
                "SELECT dia, bilhete FROM bilhetes_automaticos WHERE dia = ? "
                "ORDER BY ordem", (dia,),
            )
        else:
            linhas = conn.execute(
                "SELECT dia, bilhete FROM bilhetes_automaticos ORDER BY dia, ordem"
            )
        return [(d, json.loads(b)) for d, b in linhas]
    finally:
        conn.close()


def gravar_bilhetes(db_path, dia, bilhetes, acrescentar=False):
    """Grava os bilhetes do dia; `acrescentar` poe depois dos que ja estao la."""
    conn = _conectar(db_path)
    inicio = 0
    if acrescentar:
        inicio = conn.execute(
            "SELECT COUNT(*) FROM bilhetes_automaticos WHERE dia = ?", (dia,)
        ).fetchone()[0]
    with conn:
        for ordem, b in enumerate(bilhetes, start=inicio):
            conn.execute(
                "INSERT OR REPLACE INTO bilhetes_automaticos VALUES (?, ?, ?)",
                (dia, ordem, json.dumps(b, ensure_ascii=False)),
            )
    conn.close()
