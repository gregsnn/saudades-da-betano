"""
O ajuste da calibracao que vale: um arquivo ao lado do banco, lido a cada
execucao e regravado quando a recalibracao (modelo/recalibracao.py) pede.
"""

import json
from pathlib import Path

from banco.conexao import Caminho, Dado


def ler_ajuste(caminho: Caminho) -> Dado:
    """
    {"quando": "2026-11-02", "fatores": {"over_2_5": 0.88, ...}} ou vazio.
    Os fatores multiplicam os k de CALIBRACAO.
    """
    caminho = Path(caminho)
    if not caminho.exists():
        return {"quando": None, "fatores": {}}
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"quando": None, "fatores": {}}
    return {"quando": dados.get("quando"), "fatores": dados.get("fatores") or {}}


def gravar_ajuste(caminho: Caminho, ajuste: Dado) -> None:
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(
        json.dumps(ajuste, ensure_ascii=False, indent=2), encoding="utf-8"
    )
