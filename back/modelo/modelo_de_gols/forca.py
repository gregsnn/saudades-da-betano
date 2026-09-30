"""
A forca dos times: os gols esperados pela razao (ataque x defesa sobre a
base da liga), a forca por maxima verossimilhanca (corrige pelo adversario)
e o fator de cada liga frente as outras, dos jogos continentais.
"""

import pandas as pd

from modelo.gols.probabilidades import (
    sample_size,
)
from modelo.modelo_de_gols.ligas import (
    COMPETICOES_CONTINENTAIS,
    _linha_nacional,
    bases_do_jogo,
)
from nucleo import opcoes
from nucleo.forca_dos_times import encolher
from nucleo.forca_entre_ligas import ForcaEntreLigas
from nucleo.forca_mle import ForcaPorMaximaVerossimilhanca

# Quantos jogos "ficticios" de media da liga entram na conta de cada time.
# Com 4 rodadas, a forca bruta de um time e quase ruido; isso puxa o numero
# para 1.00 enquanto a amostra nao cresce. Com 30 jogos o efeito some.
SHRINK_K = opcoes.ENCOLHIMENTO_DOS_GOLS


def expected_goals(home, away, base_home, base_away):
    """Os dois lambdas: gols esperados de cada lado neste confronto."""
    jogos_casa = sample_size(home, "home")
    jogos_fora = sample_size(away, "away")

    lambda_home = (
        encolher(home.get("home_attack_strength"), jogos_casa)
        * encolher(away.get("away_defense_strength"), jogos_fora)
        * base_home
    )
    lambda_away = (
        encolher(away.get("away_attack_strength"), jogos_fora)
        * encolher(home.get("home_defense_strength"), jogos_casa)
        * base_away
    )
    return lambda_home, lambda_away


def _partidas_por_liga(games):
    """
    Uma linha por PARTIDA (nao por time), reconstruida do quadro via
    fixture_id - o MLE precisa saber quem jogou contra quem, nao so o que
    cada time fez isolado, que e a unidade que `games` traz.
    """
    casa = games[games["venue"] == "Home"][
        ["fixture_id", "league", "date", "team", "gf", "ga"]
    ].rename(columns={"team": "casa", "gf": "gols_casa", "ga": "gols_fora"})
    fora = games[games["venue"] == "Away"][["fixture_id", "team"]].rename(
        columns={"team": "fora"}
    )
    return casa.merge(fora, on="fixture_id", how="inner")


def ajustar_forcas_mle(games, bases):
    """
    Um ForcaPorMaximaVerossimilhanca por liga, ja ajustado - so entram as
    que tiverem amostra suficiente (ver JOGOS_MINIMOS_PARA_AJUSTAR em
    nucleo.forca_mle). Onde nao entrar, a razao simples que `teams` ja traz
    continua valendo: nunca fica sem numero.
    """
    partidas = _partidas_por_liga(games)
    agora = pd.Timestamp.now(tz="UTC")
    saida = {}
    for liga, grupo in partidas.groupby("league"):
        base_home, base_away = bases.get(liga, (1.35, 1.15))
        dias_atras = (agora - grupo["date"]).dt.total_seconds() / 86400
        lista = [
            {"casa": casa, "fora": fora, "gols_casa": int(gc), "gols_fora": int(gf),
             "base_casa": base_home, "base_fora": base_away, "dias_atras": max(d, 0.0)}
            for casa, fora, gc, gf, d in zip(
                grupo["casa"], grupo["fora"], grupo["gols_casa"],
                grupo["gols_fora"], dias_atras, strict=True,
            )
        ]
        ajuste = ForcaPorMaximaVerossimilhanca()
        if ajuste.ajustar(lista):
            saida[liga] = ajuste
    return saida


def _com_forca_mle(linha, forcas_mle, prefixo):
    """
    Copia de `linha` com attack_strength/defense_strength de `prefixo`
    ("home" ou "away") trocados pelo ajuste de MLE da liga do time, quando
    ha um ajustado e o time estava na amostra dele. Sem os dois, devolve
    `linha` como veio - a razao simples continua valendo.
    """
    ajuste = forcas_mle.get(linha.get("league"))
    if not ajuste:
        return linha
    forca = ajuste.forca(linha["team"])
    if not forca:
        return linha
    ataque, defesa = forca
    linha = dict(linha)
    linha[f"{prefixo}_attack_strength"] = ataque
    linha[f"{prefixo}_defense_strength"] = defesa
    return linha


def ajustar_forca_entre_ligas(games, por_nome, bases, forcas_mle):
    """
    O fator de cada liga, tirado dos jogos continentais ja disputados.

    Cada jogo entra com os gols esperados que `montar_previsoes` daria a
    ele sem o fator: a forca de cada time na liga NACIONAL dele (com o MLE
    onde houver) e o ambiente de gols da competicao continental. Usa a forca
    de hoje, nao a da vespera de cada jogo - aceitavel para prever, e por
    isso a medicao honesta mora em ferramentas/backtest_entre_ligas.py, que
    anda no tempo.

    None quando nao ha jogo cruzado suficiente: nada muda nas previsoes.
    """
    partidas = _partidas_por_liga(games)
    partidas = partidas[partidas["league"].isin(COMPETICOES_CONTINENTAIS)]
    if partidas.empty:
        return None

    agora = pd.Timestamp.now(tz="UTC")
    lista = []
    for linha in partidas.itertuples(index=False):
        nacional_casa = _linha_nacional(por_nome.get(linha.casa, []), linha.league)
        nacional_fora = _linha_nacional(por_nome.get(linha.fora, []), linha.league)
        if not nacional_casa or not nacional_fora:
            continue
        base_home, base_away = bases_do_jogo(
            bases, linha.league, nacional_casa["league"], nacional_fora["league"]
        )
        lambda_casa, lambda_fora = expected_goals(
            _com_forca_mle(nacional_casa, forcas_mle, "home"),
            _com_forca_mle(nacional_fora, forcas_mle, "away"),
            base_home, base_away,
        )
        lista.append({
            "liga_casa": nacional_casa["league"],
            "liga_fora": nacional_fora["league"],
            "lambda_casa": lambda_casa,
            "lambda_fora": lambda_fora,
            "gols_casa": int(linha.gols_casa),
            "gols_fora": int(linha.gols_fora),
            "dias_atras": max((agora - linha.date).total_seconds() / 86400, 0.0),
        })

    ajuste = ForcaEntreLigas()
    return ajuste if ajuste.ajustar(lista) else None
