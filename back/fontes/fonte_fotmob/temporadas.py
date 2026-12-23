"""
A temporada de uma liga: as partidas, do disco quando ainda valem (a
encerrada para sempre; a atual por algumas horas), da rede senao.
"""

import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fontes.fonte_fotmob import rede
from nucleo import opcoes

log = logging.getLogger(__name__)

# A temporada corrente e baixada de novo depois disto; as encerradas, nunca.
IDADE_MAXIMA_TEMPORADA_ATUAL = opcoes.VALIDADE_DO_CACHE


# --------------------------------------------------------------------------
# Temporadas
# --------------------------------------------------------------------------


def _arquivo_de_cache(liga, temporada):
    nome = f"{liga}_{str(temporada).replace('/', '-')}.json"
    return Path(opcoes.CACHE_DO_FOTMOB) / nome


# O que o projeto usa da pagina de uma temporada. O resto (visao geral,
# estatisticas, tabela) era 75% dos 870 KB de cada arquivo em cache - 107 MB
# de cache/fotmob/ sem uso nenhum.
PARTES_USADAS = ("details", "allAvailableSeasons", "fixtures")

# Dentro de uma execucao, a temporada atual de uma liga e pedida por mais de
# um lugar (coleta, escudos, ligacao de jogos, reserva). Uma vez basta.
_nesta_execucao: dict = {}


def _enxugar(dados):
    return {chave: dados[chave] for chave in PARTES_USADAS if chave in dados}


# A temporada atual guardada vale no maximo isto, mesmo sem jogo: pega
# jogo remarcado e fase nova de copa.
REVALIDAR_A_TEMPORADA_ATUAL = timedelta(hours=24)


def temporada_atual_ainda_vale(dados, guardada_em, agora):
    """
    A copia da temporada atual serve, sem pedir de novo? Serve se tem menos
    de 24 horas e nenhum jogo dela comecou (ou deveria ter comecado) desde
    entao: nenhum jogo nao encerrado, nao cancelado, com horario ja passado.
    E a mesma regra da football-data.org (fonte_football_data_org): com o
    pipeline de 3 em 3 horas, poupa a maioria das ~30 paginas de liga por
    execucao.
    """
    if agora - guardada_em > REVALIDAR_A_TEMPORADA_ATUAL:
        return False
    for partida in ((dados.get("fixtures") or {}).get("allMatches")) or []:
        status = partida.get("status") or {}
        if any(status.get(chave) for chave in ("finished", "cancelled", "awarded")):
            continue
        quando = status.get("utcTime")
        if not quando:
            continue
        if datetime.fromisoformat(str(quando).replace("Z", "+00:00")) <= agora:
            return False
    return True


# As ligas que esta execucao serviu de uma copia antiga.
copias_antigas: list = []

# Jogo que devia ter acabado ha este tempo e segue "por jogar" numa copia
# antiga: nao e um proximo jogo, e so falta de noticia.
SEM_NOTICIA = timedelta(hours=3)


def _tem_noticia(partida, agora):
    status = partida.get("status") or {}
    if any(status.get(chave) for chave in ("finished", "cancelled", "awarded")):
        return True
    quando = status.get("utcTime")
    if not quando:
        return True
    inicio = datetime.fromisoformat(str(quando).replace("Z", "+00:00"))
    return inicio > agora - SEM_NOTICIA


def _copia_antiga(liga, qual):
    """A ultima copia boa da temporada, com qualquer idade, ou None."""
    arquivo = (Path(opcoes.CACHE_DO_FOTMOB) / f"{int(liga)}_atual.json"
               if qual is None else _arquivo_de_cache(liga, qual))
    try:
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    jogos = dados.get("fixtures") or {}
    agora = datetime.now(UTC)
    jogos["allMatches"] = [p for p in jogos.get("allMatches") or []
                           if _tem_noticia(p, agora)]
    copias_antigas.append(liga)
    return {**dados, "fixtures": jogos}


def temporada(liga, qual=None, encerrada=False):
    """
    O JSON de uma temporada da liga (a atual, se `qual` for None), so com as
    partes que o projeto usa. As encerradas ficam em cache para sempre; a
    atual e reaproveitada enquanto nenhum jogo dela pode ter mudado
    (temporada_atual_ainda_vale), e dentro de uma execucao e buscada uma vez
    so.
    """
    if (liga, qual) in _nesta_execucao:
        return _nesta_execucao[(liga, qual)]
    atual = Path(opcoes.CACHE_DO_FOTMOB) / f"{int(liga)}_atual.json"
    if qual is None and atual.exists():
        dados = json.loads(atual.read_text(encoding="utf-8"))
        guardada_em = datetime.fromtimestamp(atual.stat().st_mtime, UTC)
        if temporada_atual_ainda_vale(dados, guardada_em, datetime.now(UTC)):
            _nesta_execucao[(liga, qual)] = dados
            return dados
    if qual is not None:
        arquivo = _arquivo_de_cache(liga, qual)
        if arquivo.exists():
            idade = datetime.now() - datetime.fromtimestamp(arquivo.stat().st_mtime)
            if encerrada or idade < IDADE_MAXIMA_TEMPORADA_ATUAL:
                return json.loads(arquivo.read_text(encoding="utf-8"))

    filtros = {"id": liga}
    if qual is not None:
        filtros["season"] = qual
    try:
        dados = _enxugar(rede.buscar("/leagues", filtros))
    except rede.ErroDoFotmob as erro:
        guardada = _copia_antiga(liga, qual)
        if guardada is None:
            raise
        log.warning(f"  [AVISO] FotMob, liga {liga}: usando a ultima copia ({erro})")
        _nesta_execucao[(liga, qual)] = guardada
        return guardada
    escolhida = (dados.get("details") or {}).get("selectedSeason") or qual
    texto = json.dumps(dados, ensure_ascii=False)
    if escolhida:
        arquivo = _arquivo_de_cache(liga, escolhida)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(texto, encoding="utf-8")
    if qual is None:
        atual.parent.mkdir(parents=True, exist_ok=True)
        atual.write_text(texto, encoding="utf-8")
    _nesta_execucao[(liga, qual)] = dados
    return dados


def temporadas_disponiveis(dados):
    return list(dados.get("allAvailableSeasons") or [])
