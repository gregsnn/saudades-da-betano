"""
resultados.json: as ultimas rodadas de cada campeonato.
"""

from saida.contrato.base import Modelo


class ResumoDaRodada(Modelo):
    jogos: int
    gols: int
    gols_por_jogo: float
    over_2_5: float
    btts: float
    casa_venceu: float
    empates: float


class Previsao(Modelo):
    gols_esperados: float


class JogoEncerrado(Modelo):
    fixture_id: int
    casa: str
    fora: str
    gols_casa: int
    gols_fora: int
    total: int
    previmos: Previsao | None = None


class RodadaEncerrada(Modelo):
    numero: int | None = None
    numero_exato: bool
    fase: str | None = None
    de: str
    ate: str
    resumo: ResumoDaRodada
    diferenca_de_gols: float | None = None
    jogos: list[JogoEncerrado]


class Campeonato(Modelo):
    liga: str
    temporada: ResumoDaRodada | None = None
    rodadas: list[RodadaEncerrada]
    ultimo_jogo: str


class Resultados(Modelo):
    campeonatos: list[Campeonato]
