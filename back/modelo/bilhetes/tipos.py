"""
Os tipos dos bilhetes, para o mypy conferir cada campo: o bilhete guardado
(o que o gerador monta e o banco e a pasta bilhetes/ guardam) e o conferido
(o que a tela recebe - saida/contrato/bilhetes.py e o mesmo formato, visto
de fora).

Continuam dicionarios - o banco e o JSON guardam dicionarios, e o formato
nao muda -, mas agora com nome e campos combinados.
"""

from typing import Literal, NotRequired, TypedDict

SituacaoDaSelecao = Literal["aguardando", "bateu", "nao_bateu", "anulada"]
SituacaoDoBilhete = Literal["aguardando", "bateu", "nao_bateu", "anulado"]
TipoDoMotivo = Literal["azar", "leitura", "indefinido", "sem_xg"]


class Parte(TypedDict):
    chave: str
    mercado: str


class Selecao(TypedDict):
    """Uma selecao como e guardada: o jogo, o mercado e a chance de quando entrou."""

    fixture_id: int
    chave: str
    jogo: str
    liga: str
    inicio: str
    mercado: str
    prob: float
    partes: NotRequired[list[Parte]]
    aproximada: NotRequired[bool]
    roteiro: NotRequired[str | None]
    escudos: NotRequired[list[str | None] | None]
    ao_vivo: NotRequired[dict]
    linha: NotRequired[str]


class SelecaoConferida(Selecao):
    situacao: SituacaoDaSelecao
    placar_final: NotRequired[list[int]]
    motivo_tipo: NotRequired[TipoDoMotivo]
    motivo: NotRequired[str]
    odd_final: NotRequired[float]


class Bilhete(TypedDict):
    """Um bilhete guardado, lido com o dia (e a origem, os feitos a mao)."""

    nome: str
    criado_em: str
    dia: str
    selecoes: list[Selecao]
    estrategia: NotRequired[str | None]
    tipo: NotRequired[str | None]
    origem: NotRequired[str]
    valor: NotRequired[float]
    comentario: NotRequired[str | None]
    chance: NotRequired[float]


class BilheteConferido(TypedDict):
    nome: str
    estrategia: str | None
    tipo: str | None
    origem: str
    valor: float
    dia: str
    criado_em: str
    comentario: str | None
    selecoes: list[SelecaoConferida]
    chance: float | None
    situacao: SituacaoDoBilhete
    falharam: int
    pontos: float | None
    titulo: NotRequired[str | None]
    aposta: NotRequired[float | None]
    movimento: NotRequired[float | None]
    odd_final: NotRequired[dict]


# O que o banco responde a conferencia: (fixture_id, chave) -> bateu
# (banco.bateu_de_cada) e fixture_id -> (placar, xg) (banco.placar_e_xg).
Resultados = dict[tuple[int, str], bool | None]
Jogos = dict[int, tuple[tuple[int | None, int | None] | None, list[float] | None]]
