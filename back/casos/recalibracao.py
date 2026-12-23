"""
O ajuste da calibracao que vale: um arquivo ao lado do banco, lido a cada
execucao e regravado quando a recalibracao (modelo/recalibracao.py) pede.
"""

import json
from pathlib import Path

from banco.conexao import Caminho, Dado


def ler_ajuste(caminho: Caminho) -> Dado:
    """
    {"quando": "2026-11-02", "fatores": {"over_2_5": 0.88, ...},
    "deslocamentos": {"over_2_5": 0.12, ...}} ou vazio. Os fatores multiplicam
    os k de CALIBRACAO; os deslocamentos somam ao logit da chance.
    """
    caminho = Path(caminho)
    vazio: Dado = {"quando": None, "fatores": {}, "deslocamentos": {}}
    if not caminho.exists():
        return vazio
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return vazio
    return {chave: dados.get(chave) or padrao for chave, padrao in vazio.items()}


def gravar_ajuste(caminho: Caminho, ajuste: Dado) -> None:
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(
        json.dumps(ajuste, ensure_ascii=False, indent=2), encoding="utf-8"
    )
