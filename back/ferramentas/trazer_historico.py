"""
Traz para esta maquina o historico que o GitHub Actions deixou no ramo
`dados` (o banco, os dados das abas, a calibracao e o detalhe dos jogos do
FotMob). Roda uma vez, na instalacao:

    python back/ferramentas/trazer_historico.py

So troca o banco daqui se o do ramo for mais novo, e guarda o de antes em
backups/ - nada e apagado. O ramo `dados` fica como esta.
"""

import io
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def mais_recente(banco):
    """Quando o banco foi mexido pela ultima vez (texto ISO), ou '' sem banco."""
    if not Path(banco).exists():
        return ""
    conn = sqlite3.connect(banco)
    try:
        linha = conn.execute("SELECT MAX(atualizado_em) FROM previsoes").fetchone()
        return linha[0] or ""
    except sqlite3.DatabaseError:
        return ""
    finally:
        conn.close()


def _completar(origem, raiz):
    """O que falta em `raiz`, sem tocar no que ja esta la."""
    for nome in ("calibracao_ajustada.json", "dados"):
        if (origem / nome).exists() and not (raiz / nome).exists():
            shutil.move(origem / nome, raiz / nome)
    detalhes, cache = origem / "detalhes_fotmob.tar.gz", raiz / "cache" / "fotmob"
    if detalhes.exists() and not (cache / "detalhes").exists():
        cache.mkdir(parents=True, exist_ok=True)
        with tarfile.open(detalhes) as tar:
            tar.extractall(cache, filter="data")


def instalar(origem, raiz, agora=None):
    """Poe em `raiz` o que ha em `origem` (o ramo aberto). Trocou o banco?"""
    origem, raiz = Path(origem), Path(raiz)
    daqui, de_la = mais_recente(raiz / "historico.db"), mais_recente(
        origem / "historico.db")
    if daqui and daqui >= de_la:
        _completar(origem, raiz)
        return False
    marca = (agora or datetime.now()).strftime("%Y-%m-%d-%H%M%S")
    guardados = raiz / "backups" / f"antes-de-trazer-{marca}"
    for nome in ("historico.db", "calibracao_ajustada.json", "dados"):
        if (raiz / nome).exists():
            guardados.mkdir(parents=True, exist_ok=True)
            shutil.move(raiz / nome, guardados / nome)
    _completar(origem, raiz)
    # O banco por ultimo: se parar no meio, rodar de novo termina o servico.
    shutil.move(origem / "historico.db", raiz / "historico.db")
    return True


def main():
    print("Trazendo o histórico do ramo dados...")
    subprocess.run(["git", "fetch", "--depth", "1", "origin", "dados"],
                   cwd=RAIZ, check=True)
    pacote = subprocess.run(["git", "archive", "FETCH_HEAD"], cwd=RAIZ, check=True,
                            stdout=subprocess.PIPE).stdout
    with tempfile.TemporaryDirectory() as temporaria:
        with tarfile.open(fileobj=io.BytesIO(pacote)) as tar:
            tar.extractall(temporaria, filter="data")
        trocou = instalar(temporaria, RAIZ)
    print("Histórico no lugar." if trocou
          else "O banco daqui já é o mais novo: ficou como estava.")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
