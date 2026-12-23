"""
Cada arquivo de dados/ com o seu modelo (o pipeline confere antes de
gravar) e os tipos que viram TypeScript (ferramentas/contrato.py).
"""

from typing import Any

from saida.contrato.ao_vivo import AoVivo, JogoDetalhado
from saida.contrato.bilhetes import (
    BilheteGuardado,
    Bilhetes,
    CotacaoDaCasa,
    PalpitesDoJogo,
    PedidoDeBilhete,
    PreviaDoBilhete,
)
from saida.contrato.desempenho import Desempenho
from saida.contrato.jogos import Jogo, JogoDaLista
from saida.contrato.meta import Meta
from saida.contrato.resultados import Resultados
from saida.contrato.revisao import Revisao

# O que cada arquivo de dados/ tem: e o que o pipeline confere antes de gravar.
# `Any`: os valores misturam classes e `list[Jogo]`, e o mypy 2.x (que a CI
# instala sem teto) nao aceita a juncao deles como tipo do TypeAdapter.
ARQUIVOS: dict[str, Any] = {
    "meta": Meta,
    "jogos": list[Jogo],
    "resultados": Resultados,
    "revisao": Revisao,
    "desempenho": Desempenho,
    "bilhetes": Bilhetes,
}

# Os tipos que a tela recebe (os de cima e o do ao vivo): e o que vira
# TypeScript.
PARA_A_TELA = [
    Meta, Jogo, JogoDaLista, Resultados, Revisao, Desempenho, AoVivo, JogoDetalhado,
    Bilhetes, CotacaoDaCasa,
    PalpitesDoJogo, PedidoDeBilhete, PreviaDoBilhete, BilheteGuardado,
]
