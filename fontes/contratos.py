"""
Os contratos de entrada: o formato que cada fonte promete entregar ao resto
do projeto, conferido na saida da fonte.

Uma fonte de fora muda o formato sem avisar (campo renomeado, numero que
vira texto). Sem contrato, isso aparece longe dali - uma conta que da
TypeError no meio do pipeline, ou pior, um numero errado na tela. Com ele,
o registro fora do formato para na porta, com um aviso dizendo qual fonte
e qual campo.

Os modelos so conferem: quem chama recebe os mesmos dicionarios de antes,
menos os que nao passaram. Campo a mais e aceito (as fontes mandam muito
mais do que usamos).
"""

import logging
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

log = logging.getLogger(__name__)


class _Contrato(BaseModel):
    model_config = ConfigDict(extra="allow")


# --------------------------------------------------------------------------
# Partidas no formato da football-data.org (ela e o FotMob, traduzido)
# --------------------------------------------------------------------------


class TimeDaPartida(_Contrato):
    id: int | None = None
    # null no mata-mata cujo time ainda nao foi decidido.
    name: str | None
    shortName: str | None = None
    crest: str | None = None


class Gols(_Contrato):
    home: int | None = None
    away: int | None = None


class PlacarDaPartida(_Contrato):
    fullTime: Gols
    halfTime: Gols | None = None


class Competicao(_Contrato):
    name: str
    code: str | None = None


class Partida(_Contrato):
    id: int
    utcDate: datetime
    status: str
    matchday: int | None = None
    competition: Competicao
    homeTeam: TimeDaPartida
    awayTeam: TimeDaPartida
    score: PlacarDaPartida


# --------------------------------------------------------------------------
# As outras fontes, ja no nosso formato
# --------------------------------------------------------------------------


class LinhaDaPlanilha(_Contrato):
    """Uma linha das planilhas da football-data.co.uk (fonte_football_data_uk)."""

    liga: str
    data: date | None
    casa: str
    fora: str
    gols_casa: int
    gols_fora: int
    gols_casa_ht: int | None
    gols_fora_ht: int | None
    odd_casa: float | None
    odd_empate: float | None
    odd_fora: float | None
    fechamento: bool
    arbitro: str | None


class PartidaComXg(_Contrato):
    """Uma partida do Understat (fonte_understat)."""

    liga: str
    data: date
    casa: str
    fora: str
    gols_casa: int
    gols_fora: int
    xg_casa: float
    xg_fora: float
    com_penalti: bool
    deep_casa: float | None
    deep_fora: float | None


class JogoDoFlashscore(_Contrato):
    """Um jogo encerrado do Flashscore (fonte_flashscore)."""

    id: str
    inicio: datetime
    casa: str
    fora: str
    gols: tuple[int, int]


class JogoDeSelecao(_Contrato):
    """Um jogo do eloratings, com o Elo de antes (fonte_eloratings)."""

    data: date
    casa: str
    fora: str
    gols_casa: int
    gols_fora: int
    torneio: str
    local: Literal["casa", "fora", "neutro"]
    elo_casa: float
    elo_fora: float


def _onde(erro):
    primeiro = erro.errors()[0]
    campo = ".".join(str(parte) for parte in primeiro["loc"]) or "(registro)"
    return f"{campo}: {primeiro['msg']}"


def validos(registros, contrato, fonte):
    """
    Os registros que cumprem o `contrato`, na mesma ordem e sem mudar nada;
    os outros saem, com um aviso so por fonte (quantos e o primeiro campo).
    """
    bons = []
    fora = 0
    exemplo = None
    for registro in registros:
        try:
            contrato.model_validate(registro)
        except ValidationError as erro:
            fora += 1
            exemplo = exemplo or _onde(erro)
        else:
            bons.append(registro)
    if fora:
        log.warning(f"  [AVISO] {fonte}: {fora} de {fora + len(bons)} registros "
                    f"fora do formato combinado ({exemplo}) - a fonte mudou?")
    return bons
