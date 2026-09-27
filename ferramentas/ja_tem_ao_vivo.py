"""
O dia (de Brasilia) ja tem bilhete ao vivo? Imprime "sim" ou "nao".

So biblioteca padrao, de proposito: o workflow do ao vivo
(.github/workflows/ao_vivo.yml) pergunta isto antes de instalar as
bibliotecas do projeto - com o bilhete do dia ja montado, as outras
execucoes do dia acabam aqui, em segundos.

    python ferramentas/ja_tem_ao_vivo.py [historico.db]
"""

import json
import sqlite3
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

# Brasilia e UTC-3 o ano todo (sem horario de verao desde 2019).
BRASILIA = timedelta(hours=-3)


def ja_tem(banco, agora=None):
    dia = ((agora or datetime.now(UTC)) + BRASILIA).date().isoformat()
    if not Path(banco).exists():
        return False
    conn = sqlite3.connect(banco)
    try:
        linhas = conn.execute(
            "SELECT bilhete FROM bilhetes_automaticos WHERE dia = ?", (dia,)
        ).fetchall()
    except sqlite3.OperationalError:
        return False
    finally:
        conn.close()
    return any(json.loads(b).get("tipo") == "ao_vivo" for (b,) in linhas)


if __name__ == "__main__":
    print("sim" if ja_tem(sys.argv[1] if len(sys.argv) > 1 else "historico.db")
          else "nao")
