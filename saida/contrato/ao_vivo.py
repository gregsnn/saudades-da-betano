"""
O que o servidor calcula na hora: /api/ao-vivo e /api/jogo/<id>.
"""

from typing import Literal

from saida.contrato.base import Modelo
from saida.contrato.jogos import Desfalques, Escalacao

Fase = Literal["antes", "1t", "intervalo", "2t", "fim", "adiado"]


class EventoAoVivo(Modelo):
    tipo: str
    texto: str
    minuto: str
    placar: tuple[int, int]
    quando: str
    chances: dict[str, float]


class Lance(Modelo):
    """Um gol ou cartao do jogo, do FotMob (servidor/ao_vivo.py)."""

    tipo: Literal["gol", "gol_contra", "amarelo", "vermelho"]
    lado: Literal["casa", "fora"]
    minuto: str
    jogador: str
    placar: tuple[int, int]


class EstatisticasAoVivo(Modelo):
    """[casa, fora] de cada numero do jogo agora; so os que o FotMob tem."""

    escanteios: tuple[int, int] | None = None
    amarelos: tuple[int, int] | None = None
    vermelhos: tuple[int, int] | None = None
    chutes: tuple[int, int] | None = None
    chutes_no_gol: tuple[int, int] | None = None
    grandes_chances: tuple[int, int] | None = None
    posse: tuple[int, int] | None = None
    xg: tuple[float, float] | None = None
    faltas: tuple[int, int] | None = None
    impedimentos: tuple[int, int] | None = None
    defesas: tuple[int, int] | None = None


class JogoAoVivo(Modelo):
    id: int
    liga: str
    casa: str
    fora: str
    inicio: str
    fase: Fase
    minuto: str
    placar: tuple[int, int]
    placar_1t: tuple[int, int] | None = None
    antes: dict[str, float]
    agora: dict[str, float]
    eventos: list[EventoAoVivo]
    lances: list[Lance] | None = None
    estatisticas: EstatisticasAoVivo | None = None
    escudos: tuple[str | None, str | None] | None = None
    # Os mercados do card, escolhidos jogo a jogo (acompanhamento.mercados_do_card).
    mercados: list[str] = []


class MercadoDoJogo(Modelo):
    chave: str
    rotulo: str
    familia: str
    prob: float
    bateu: bool | None = None


class ChancesDoJogo(Modelo):
    casa: float | None = None
    empate: float | None = None
    fora: float | None = None


class JogoDetalhado(Modelo):
    """/api/jogo/<id> (servidor/jogo.py): um jogo inteiro, do banco."""

    fixture_id: int
    liga: str | None = None
    data: str
    casa: str | None = None
    fora: str | None = None
    placar: tuple[int, int] | None = None
    gols_esperados: tuple[float | None, float | None]
    chances: ChancesDoJogo
    versao: str | None = None
    arbitro: str | None = None
    escudos: tuple[str | None, str | None] | None = None
    mercados: list[MercadoDoJogo]
    # As chaves dos mercados mais provaveis, na ordem do modal.
    destaques: list[str] = []
    desfalques: Desfalques | None = None
    escalacao_prevista: Escalacao | None = None
    lances: list[Lance] | None = None
    estatisticas: EstatisticasAoVivo | None = None
    escalacao: Escalacao | None = None


class AoVivo(Modelo):
    atualizado_em: str | None = None
    proxima_leitura: str | None = None
    encerrado: bool | None = None
    jogos: list[JogoAoVivo]
    erro: str | None = None
