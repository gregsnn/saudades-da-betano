"""
O que o servidor calcula na hora: /api/ao-vivo e /api/jogo/<id>.
"""

from typing import Literal

from saida.contrato.base import Modelo
from saida.contrato.jogos import Desfalques, Escalacao

Fase = Literal["antes", "1t", "intervalo", "2t", "fim", "adiado"]


class Avaliacao(Modelo):
    """
    Um mercado com o jogo como esta (modelo/conferencia_ao_vivo.py): bateu e
    caiu sao definitivos; batendo e faltando mudam com o jogo.
    """

    estado: Literal["bateu", "caiu", "batendo", "faltando"]
    texto: str


class Passo(Modelo):
    """
    Um mercado como passo de bilhete (modelo/passos.py): a linha em destaque
    ("Menos de 4.5") e o mercado embaixo ("Total de gols"). Nos de numero, o
    que a contagem ao vivo precisa: a familia, de quem, o alvo (o numero que
    decide), o sentido e a palavra da conta ("5 de 6 escanteios").
    """

    chave: str
    linha: str
    mercado: str
    familia: str | None = None
    quem: Literal["total", "casa", "fora"] | None = None
    alvo: int | None = None
    mais: bool | None = None
    conta: str | None = None


class EstadoDoBilhete(Modelo):
    """Em que pe o bilhete esta (modelo/bilhetes/agora.py)."""

    resultado: Literal["bateu", "caiu", "anulado", "rolando", "esperando"]
    fase: Literal["decidido", "rolando", "esperando"]
    # Decidido pelo ao vivo, antes da conferencia oficial.
    provisorio: Literal["bateu", "caiu", "anulado"] | None = None
    decidido_em: str | None = None
    # A banca deste bilhete, pronta (so conta o que bateu ou caiu): a tela soma.
    colocado: float
    voltou: float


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
    # Pronto no servidor (modelo.acompanhamento.FASES_ROLANDO): a tela so desenha.
    rolando: bool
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
    # Pronto no servidor (casos/ao_vivo.py): cada mercado conferido com o jogo
    # como esta (so os que da para dizer), o que ja saiu de cada familia
    # (escanteios, cartoes...) e os passos dos mercados do card.
    conferencia: dict[str, Avaliacao]
    contagens: dict[str, tuple[int, int]]
    passos: dict[str, Passo]


class MercadoDoJogo(Modelo):
    chave: str
    rotulo: str
    familia: str
    prob: float
    bateu: bool | None = None
    passo: Passo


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
    # id do bilhete -> o estado de agora, dos que aguardam a conferencia oficial.
    bilhetes: dict[str, EstadoDoBilhete]
