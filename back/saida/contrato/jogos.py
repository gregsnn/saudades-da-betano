"""
jogos.json: os proximos jogos com todos os mercados, e a lista que o card
fechado mostra (JogoDaLista, CAMPOS_DA_LISTA).
"""

from typing import Literal

from pydantic import create_model

from saida.contrato.base import Confianca, Modelo


class Destaque(Modelo):
    market: str
    chave: str
    prob: float
    delta: float | None = None
    base: float | None = None


class Intervalo(Modelo):
    lo: float
    hi: float
    largura: float


class JogoDaForma(Modelo):
    resultado: Literal["V", "E", "D"]
    adversario: str
    mando: Literal["casa", "fora"]
    gols_time: int
    gols_adversario: int
    data: str
    colocacao_adversario: int | None = None


class Sequencia(Modelo):
    tipo: str
    contagem: int


class Arbitro(Modelo):
    nome: str
    jogos: int
    fator: float


class Extra(Modelo):
    casa: float
    fora: float
    total: float
    linhas: dict[str, float]
    arbitro: Arbitro | None = None


class Extras(Modelo):
    escanteios: Extra | None = None
    cartoes: Extra | None = None


class Desfalque(Modelo):
    jogador: str
    motivo: Literal["lesao", "suspensao", "outro"]
    volta: str | None = None


class Desfalques(Modelo):
    casa: list[Desfalque]
    fora: list[Desfalque]


class TimeEscalado(Modelo):
    formacao: str | None = None
    titulares: list[str]


class Escalacao(Modelo):
    """A da BSD: provavel (prevista), ultima (a do jogo anterior) ou confirmada."""

    tipo: Literal["provavel", "ultima", "confirmada"]
    casa: TimeEscalado
    fora: TimeEscalado


class PlacarProvavel(Modelo):
    casa: int
    fora: int
    p: float


class Mercado(Modelo):
    """A media das odds das casas, sem a margem, e os placares que saem dela."""

    casas: int
    visto_em: str
    home_win: float
    draw: float
    away_win: float
    over_2_5: float
    gols_casa: float
    gols_fora: float
    placares: list[PlacarProvavel]
    placares_do_modelo: list[PlacarProvavel]


class Jogo(Modelo):
    fixture_id: int
    utc_date: str
    league: str
    league_code: str
    league_curto: str
    league_nome: str
    home: str
    away: str
    home_short: str
    away_short: str
    home_crest: str | None = None
    away_crest: str | None = None

    lambda_home: float
    lambda_away: float
    expected_total: float
    gols_normais: float | None = None
    ht_expected: float
    sh_expected: float

    home_win: float
    draw: float
    away_win: float
    over_0_5: float
    over_1_5: float
    over_2_5: float
    over_3_5: float
    over_4_5: float
    under_2_5: float
    btts: float
    home_scores: float
    away_scores: float
    home_clean_sheet: float
    away_clean_sheet: float
    ht_over_0_5: float
    gol_nos_dois_tempos: float

    highlight: Destaque | None = None
    deltas: dict[str, float | None] | None = None
    intervals: dict[str, Intervalo] | None = None
    extras: Extras | None = None
    why: list[str] | None = None

    tag: str
    tag_label: str
    confidence: Confianca
    confidence_text: str | None = None

    home_games: int
    away_games: int
    home_games_eff: float
    away_games_eff: float

    home_colocacao: int | None = None
    away_colocacao: int | None = None
    home_forma: list[JogoDaForma] | None = None
    away_forma: list[JogoDaForma] | None = None
    home_sequencia: Sequencia | None = None
    away_sequencia: Sequencia | None = None
    home_saldo_recente: int | None = None
    away_saldo_recente: int | None = None

    desfalques: Desfalques | None = None
    escalacao: Escalacao | None = None
    mercado: Mercado | None = None


# O que a lista da aba Jogos mostra com o card fechado: o servidor entrega
# so isto em /api/jogos (de 6 MB para ~1,5 MB, antes da compressao), e o
# jogo inteiro em /api/jogos/<id> quando o card abre. Os campos e os tipos
# sao os do Jogo - a lista nunca diverge dele.
CAMPOS_DA_LISTA = (
    "fixture_id", "utc_date", "league", "league_code", "league_curto",
    "league_nome", "home", "away", "home_short", "away_short", "home_crest",
    "away_crest", "expected_total", "gols_normais", "home_win", "draw", "away_win",
    "over_2_5", "under_2_5", "btts", "highlight", "tag", "tag_label",
    "confidence", "home_colocacao", "away_colocacao", "home_forma",
    "away_forma", "home_sequencia", "away_sequencia", "home_saldo_recente",
    "away_saldo_recente",
)
# (O pydantic tipa create_model campo a campo; montado de um dict, o
# verificador de tipos nao acha a variante - a de verdade e a com __base__.)
JogoDaLista = create_model(  # type: ignore[call-overload]
    "JogoDaLista", __base__=Modelo,
    **{c: (Jogo.model_fields[c].annotation, Jogo.model_fields[c])
       for c in CAMPOS_DA_LISTA},
)
