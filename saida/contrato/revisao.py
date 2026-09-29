"""
revisao.json: previsto contra o que aconteceu, por liga e rodada.
"""

from saida.contrato.base import Modelo


class GolsRevisados(Modelo):
    por_jogo_esperado: float
    por_jogo_saiu: float
    veredito: str


class SurpresaRevisada(Modelo):
    real: float
    esperada: float
    veredito: str


class MercadoRevisado(Modelo):
    mercado: str
    jogos: int
    previsto: float
    aconteceu: float
    veredito: str


class ResumoRevisado(Modelo):
    jogos: int
    gols: GolsRevisados | None = None
    surpresa_1x2: SurpresaRevisada | None = None
    mercados: list[MercadoRevisado]


class JogoRevisado(Modelo):
    fixture_id: int | None = None
    data: str
    casa: str
    fora: str
    gols_casa: int
    gols_fora: int
    gols_esperados: float | None = None
    chance_do_resultado: float | None = None
    rotulo: str | None = None


class RodadaRevisada(Modelo):
    de: str
    ate: str
    resumo: ResumoRevisado
    jogos: list[JogoRevisado]


class LigaRevisada(Modelo):
    liga: str
    ultimo_jogo: str
    competicoes: list[str] | None = None
    acumulado: ResumoRevisado
    rodadas: list[RodadaRevisada]


class Revisao(Modelo):
    ligas: list[LigaRevisada]
    jogos: int
