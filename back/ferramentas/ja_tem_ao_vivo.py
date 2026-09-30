"""
O workflow leve tem o que fazer? Imprime "sim" (nada a fazer) quando o dia
(de Brasilia) ja tem todos os bilhetes ao vivo (MAXIMO, o mesmo de
bilhetes_automaticos.ao_vivo.MAXIMO_AO_VIVO) e nao falta montar os bilhetes do dia
(faltam depois das 6h, se o pipeline completo ainda nao montou); senao,
"nao".

So biblioteca padrao, de proposito: o workflow do ao vivo
(.github/workflows/ao_vivo.yml) pergunta isto antes de instalar as
bibliotecas do projeto - com o bilhete do dia ja montado, as outras
execucoes do dia acabam aqui, em segundos.

    python back/ferramentas/ja_tem_ao_vivo.py [historico.db]
"""

import json
import sqlite3
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

# Brasilia e UTC-3 o ano todo (sem horario de verao desde 2019).
BRASILIA = timedelta(hours=-3)
MAXIMO = 80
HORA_DE_MONTAR = 6  # a mesma de bilhetes_automaticos


def _em_brasilia(agora):
    """O horario de Brasilia, venha `agora` em UTC ou em qualquer fuso."""
    return (agora or datetime.now(UTC)).astimezone(UTC).replace(tzinfo=None) + BRASILIA


def _tipos_do_dia(banco, agora):
    dia = _em_brasilia(agora).date().isoformat()
    if not Path(banco).exists():
        return []
    conn = sqlite3.connect(banco)
    try:
        try:
            return [t for (t,) in conn.execute(
                "SELECT tipo FROM bilhetes WHERE dia = ?", (dia,))]
        except sqlite3.OperationalError:
            pass
        # O banco ainda de antes da migracao 4 (30/09/2026): um JSON por linha.
        try:
            linhas = conn.execute(
                "SELECT bilhete FROM bilhetes_automaticos WHERE dia = ?", (dia,)
            ).fetchall()
        except sqlite3.OperationalError:
            return []
        return [json.loads(b).get("tipo") for (b,) in linhas]
    finally:
        conn.close()


def ja_tem(banco, agora=None, maximo=MAXIMO):
    """O dia ja tem todos os bilhetes ao vivo."""
    return _tipos_do_dia(banco, agora).count("ao_vivo") >= maximo


def faltam_os_do_dia(banco, agora=None):
    """Passou das 6h (Brasilia) e o dia nao tem os bilhetes de antes do jogo."""
    if _em_brasilia(agora).hour < HORA_DE_MONTAR:
        return False
    return not any(t != "ao_vivo" for t in _tipos_do_dia(banco, agora))


if __name__ == "__main__":
    banco = sys.argv[1] if len(sys.argv) > 1 else "historico.db"
    print("sim" if ja_tem(banco) and not faltam_os_do_dia(banco) else "nao")
