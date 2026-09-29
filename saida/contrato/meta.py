"""
meta.json: quando o pipeline rodou, quantos jogos e ligas, e os campeonatos
de cada aba prontos para o menu.
"""

from saida.contrato.base import Modelo


class CampeonatoDoMenu(Modelo):
    liga: str
    curto: str | None = None
    n: int


class CampeonatosDoMenu(Modelo):
    jogos: list[CampeonatoDoMenu]
    resultados: list[CampeonatoDoMenu]
    revisao: list[CampeonatoDoMenu]


class Meta(Modelo):
    formato: int
    atualizado_em: str
    jogos: int
    ligas: int
    ignorados: int
    # Os campeonatos de cada aba, prontos para o menu: sem eles, o menu (que
    # esta em toda tela) baixava o jogos.json inteiro (6 MB) so para conta-los.
    campeonatos: CampeonatosDoMenu | None = None
