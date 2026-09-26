r"""
Exporta o banco (historico.db) em CSV, para olhar o historico sem abrir o
SQLite - numa planilha, por exemplo.

Ate 26/09/2026 isto rodava a cada execucao do pipeline, sem ninguem ler.
Agora e sob demanda. No PC, traga o banco mais novo antes
(baixar_do_github.bat) e rode:
    .venv\Scripts\python.exe ferramentas\exportar_banco.py
Grava em exportacoes/.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modelo import banco
from nucleo import opcoes


def main():
    banco.exportar_csv(opcoes.BANCO, opcoes.PASTA_EXPORTACOES)
    print(f"Banco exportado em: {opcoes.PASTA_EXPORTACOES.resolve()}")


if __name__ == "__main__":
    main()
