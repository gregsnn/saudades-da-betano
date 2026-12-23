"""
desempenho.json: acerto, calibracao, recalibracao e a regua do mercado.
"""

from saida.contrato.base import Modelo


class Metrica(Modelo):
    mercado: str
    jogos: int
    brier: float
    log_loss: float
    ganho: float


class MetricasPorOrigem(Modelo):
    """As previsoes da media das odds e as do calculo do app, separadas."""

    odds: list[Metrica]
    app: list[Metrica]


class FaixaDeCalibracao(Modelo):
    faixa: str
    jogos: int
    previsto: float
    observado: float


class MercadoConferido(Modelo):
    chave: str | None = None
    rotulo: str | None = None
    faixa: str | None = None
    jogos: int
    previsto: float
    aconteceu: float
    veredito: str


class TodosOsMercados(Modelo):
    conferidos: int
    pendentes: int
    faixas: list[MercadoConferido]
    mercados: list[MercadoConferido]


class MedicaoDeCalibracao(Modelo):
    mercado: str
    jogos: int
    previsto: float | None = None
    aconteceu: float | None = None
    inclinacao: float | None = None
    veredito: str


class AjusteDeCalibracao(Modelo):
    quando: str | None = None


class AjusteNovo(Modelo):
    mercados: list[str]


class Recalibracao(Modelo):
    medicao: list[MedicaoDeCalibracao]
    ajuste: AjusteDeCalibracao | None = None
    novo: AjusteNovo | None = None


class LinhaDaRegua(Modelo):
    mercado: str
    jogos: int
    modelo: float
    fechamento: float
    diferenca: float
    lo: float | None = None
    hi: float | None = None


class Regua(Modelo):
    """O modelo contra o preco de fechamento (modelo/regua.py)."""

    jogos: int
    linhas: list[LinhaDaRegua]


class Desempenho(Modelo):
    metricas: list[Metrica] | None = None
    metricas_por_origem: MetricasPorOrigem | None = None
    calibracao: list[FaixaDeCalibracao] | None = None
    mercados: TodosOsMercados | None = None
    recalibracao: Recalibracao | None = None
    regua: Regua | None = None
