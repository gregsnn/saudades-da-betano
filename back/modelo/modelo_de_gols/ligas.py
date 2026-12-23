"""
Cada campeonato: o ambiente de gols (a base de casa e de fora), as medias
reais de cada mercado, e qual linha descreve cada time - a da liga dele ou
a da competicao do jogo (copas continentais, sul-americanas).
"""

from modelo.gols.conferencia import RESULTADO_DO_1T
from modelo.gols.probabilidades import (
    _num,
    sample_size,
)


def league_bases(teams):
    """
    Media de gols do mandante e do visitante, liga a liga: a dos JOGOS, com
    cada time pesando pelo que jogou. Ate a v9 era a media dos times, e o
    rebaixado de dois anos atras (ou o time de fase previa numa copa) contava
    igual a quem esta jogando: na Eredivisie dava 2,81 gols por jogo onde
    saiam 3,13, nas copas europeias, 2,78 onde saiam 3,20.
    """
    bases = {}
    for league, group in teams.groupby("league"):
        linhas = group.to_dict("records")
        bases[league] = tuple(
            _media_dos_jogos(linhas, lado) or padrao
            for lado, padrao in (("home", 1.35), ("away", 1.15)))
    return bases


def _media_dos_jogos(linhas, lado):
    """Gols por jogo dos times como `lado`, pesados pelos jogos de cada um."""
    com_numero = [(sample_size(linha, lado), gols) for linha in linhas
                  if (gols := _num(linha.get(f"{lado}_gf_per_game"))) is not None]
    jogos = sum(n for n, _ in com_numero)
    return sum(n * gols for n, gols in com_numero) / jogos if jogos else None


# Quantos jogos a linha da propria competicao precisa ter para ser usada em
# vez da linha do campeonato nacional do time.
MIN_AMOSTRA_PROPRIA = 8

# Competicoes que juntam times de campeonatos nacionais diferentes. Sao os
# jogos delas que ensinam quanto vale cada liga (nucleo.forca_entre_ligas) e
# os unicos onde esse fator e aplicado - numa liga nacional todo mundo ja e
# medido na mesma regua.
COMPETICOES_CONTINENTAIS = frozenset({
    "UEFA Champions League",
    "Copa Libertadores",
    # As da BSD (C em config/ligas_bsd.txt): o nome tem que ser este la.
    "Europa League",
    "Conference League",
    "Copa Sul-Americana",
    # Nao sao continentais, mas e o mesmo caso: a primeira divisao contra a
    # segunda e a terceira.
    "Copa do Brasil",
    "Copa da Inglaterra",
    "Copa da Liga Inglesa",
    "Copa do Rei",
    "Copa da Itália",
    "Copa da Alemanha",
    "Copa da França",
    "Copa da Turquia",
    "Taça de Portugal",
    "Taça da Liga",
})


# Copas em que o chaveamento decide o mando. Na Copa do Brasil, as primeiras
# fases sao na casa do time menor: a media de gols de mandante e visitante
# da propria copa mistura mando com forca, e o modelo, que ja mede a forca,
# descontava duas vezes - previa 42,9% de vitoria do mandante onde saiu
# 50,7%. Nelas, o nivel de gols e o da copa, mas a divisao entre casa e fora
# e a das ligas nacionais dos dois times. Medido andando no tempo em cinco
# temporadas (ferramentas/backtest_mando_copas.py): +1,5% de log loss no 1X2
# em 225 jogos, intervalo de 90% [+0,1%, +2,8%]; nas continentais, onde o
# mando do chaveamento e mais equilibrado (ida e volta), ficou no ruido
# (+0,1% [-0,2%, +0,5%]) e nao foi ligado.
COPAS_COM_MANDO_DAS_LIGAS = frozenset({"Copa do Brasil"})


def bases_do_jogo(bases, competicao, liga_casa, liga_fora):
    """
    (media de gols do mandante, do visitante) para um jogo: as da
    competicao, ou da liga do mandante se a competicao nao tem amostra -
    com o mando das ligas nas COPAS_COM_MANDO_DAS_LIGAS.
    """
    base = bases.get(competicao, bases.get(liga_casa, (1.35, 1.15)))
    if competicao not in COPAS_COM_MANDO_DAS_LIGAS:
        return base
    ligas = [
        bases[liga] for liga in (liga_casa, liga_fora)
        if liga in bases and liga != competicao
    ]
    if not ligas:
        return base
    razao = (sum(b[0] for b in ligas) / len(ligas)) / (
        sum(b[1] for b in ligas) / len(ligas)
    )
    total = base[0] + base[1]
    return total * razao / (1 + razao), total / (1 + razao)


def league_baselines(fixture_rows):
    """
    Com que frequencia cada coisa acontece, de fato, em cada liga.

    Usa o mesmo peso por idade do modelo: se a liga ficou mais aberta nesta
    temporada, a referencia acompanha em vez de ficar presa ao passado.
    """
    por_liga: dict = {}
    for f in fixture_rows:
        gc, gf = f.get("home_goals"), f.get("away_goals")
        if gc is None or gf is None:
            continue
        peso = f.get("weight", 1.0)
        por_liga.setdefault(f["league"], []).append(
            (gc, gf, peso, f.get("home_goals_ht"), f.get("away_goals_ht"))
        )

    baselines = {}
    for liga, jogos in por_liga.items():
        total = sum(j[2] for j in jogos) or 1.0

        def taxa(condicao, jogos=jogos, total=total):
            return sum(j[2] for j in jogos if condicao(j[0], j[1])) / total

        base = {
            "matches": len(jogos),
            "matches_eff": round(total, 1),
            "avg_goals": sum((j[0] + j[1]) * j[2] for j in jogos) / total,
            "over_0_5": taxa(lambda gc, gf: gc + gf >= 1),
            "over_1_5": taxa(lambda gc, gf: gc + gf >= 2),
            "over_2_5": taxa(lambda gc, gf: gc + gf >= 3),
            "over_3_5": taxa(lambda gc, gf: gc + gf >= 4),
            "over_4_5": taxa(lambda gc, gf: gc + gf >= 5),
            "btts": taxa(lambda gc, gf: gc >= 1 and gf >= 1),
            "home_scores": taxa(lambda gc, _gf: gc >= 1),
            "away_scores": taxa(lambda _gc, gf: gf >= 1),
            "home_win": taxa(lambda gc, gf: gc > gf),
            "draw": taxa(lambda gc, gf: gc == gf),
            "away_win": taxa(lambda gc, gf: gc < gf),
        }
        baselines[liga] = {**base, **_derivadas(base), **_por_tempo(jogos)}

    return baselines


def _por_tempo(jogos):
    """Taxas de primeiro e segundo tempo, so com os jogos que trazem o placar
    do intervalo."""
    com_ht = [j for j in jogos if j[3] is not None and j[4] is not None]
    if not com_ht:
        return {}

    total = sum(j[2] for j in com_ht) or 1.0

    def taxa(condicao):
        return sum(
            peso for gc, gf, peso, gc_ht, gf_ht in com_ht
            if condicao(gc_ht + gf_ht, (gc - gc_ht) + (gf - gf_ht))
        ) / total

    return {
        "ht_over_0_5": taxa(lambda primeiro, _segundo: primeiro >= 1),
        "ht_over_1_5": taxa(lambda primeiro, _segundo: primeiro >= 2),
        "ht_under_0_5": taxa(lambda primeiro, _segundo: primeiro == 0),
        "ht_under_1_5": taxa(lambda primeiro, _segundo: primeiro <= 1),
        **{chave: sum(peso for _, _, peso, gc_ht, gf_ht in com_ht
                      if condicao(gc_ht, gf_ht)) / total
           for chave, condicao in RESULTADO_DO_1T.items()},
        "sh_over_0_5": taxa(lambda _primeiro, segundo: segundo >= 1),
        "sh_over_1_5": taxa(lambda _primeiro, segundo: segundo >= 2),
        "gol_nos_dois_tempos": taxa(
            lambda primeiro, segundo: primeiro >= 1 and segundo >= 1
        ),
    }


def _derivadas(base):
    """
    O que e so o complemento de outra coisa.

    Under 2.5 e nao-over 2.5; nao sofrer gol e o adversario nao marcar. Medir
    de novo daria o mesmo numero, entao aqui e subtracao.
    """
    return {
        "under_1_5": 1 - base["over_1_5"],
        "under_2_5": 1 - base["over_2_5"],
        "under_3_5": 1 - base["over_3_5"],
        "under_4_5": 1 - base["over_4_5"],
        "btts_nao": 1 - base["btts"],
        "home_clean_sheet": 1 - base["away_scores"],
        "away_clean_sheet": 1 - base["home_scores"],
        "home_or_draw": base["home_win"] + base["draw"],
        "no_draw": base["home_win"] + base["away_win"],
        "draw_or_away": base["draw"] + base["away_win"],
    }


def melhor_linha(linhas, competicao):
    """
    Qual das linhas do time usar para prever este jogo.

    Prefere a da propria competicao quando ela ja tem amostra; senao pega a
    de maior amostra, que e a do campeonato nacional. Um time com quatro
    jogos de Libertadores e trinta de Brasileirao e melhor descrito pelos
    trinta.

    Em torneio continental, a linha nacional vale sempre, com qualquer
    amostra. Medido em walk-forward nos 175 jogos cruzados da Champions
    (ferramentas/backtest_entre_ligas.py): a campanha do proprio time na
    competicao nunca melhorou o 1X2 - so ela, -3,9% de log loss; misturada
    por amostra, de -0,1% a -0,6%. E a linha nacional e a unica em que o
    fator entre ligas se aplica.
    """
    if competicao in COMPETICOES_CONTINENTAIS:
        nacional = _linha_nacional(linhas, competicao)
        if nacional:
            return nacional

    propria = [linha for linha in linhas if linha.get("league") == competicao]
    if propria and sample_size(propria[0], "home") >= MIN_AMOSTRA_PROPRIA:
        return propria[0]
    return max(linhas, key=lambda linha: _num(linha.get("games_eff"), 0) or 0)


# O mesmo nome em dois continentes: "Liverpool FC" e o ingles e o
# uruguaio, e na football-data.org os dois se chamam assim. Numa copa
# sul-americana so vale a liga sul-americana do time; numa europeia, a
# europeia. Ate 27/09/2026 valia a de maior amostra, e o Liverpool ingles
# jogava a Champions com a forca do uruguaio.
LIGAS_SUL_AMERICANAS = frozenset({
    "Campeonato Brasileiro Série A", "Brasileirão Série B", "Brasileirão Série C",
    "Campeonato Argentino", "Campeonato Uruguaio", "Campeonato Colombiano",
    "Campeonato Chileno", "Campeonato Paraguaio", "Campeonato Equatoriano",
    "Campeonato Peruano", "Campeonato Boliviano", "Campeonato Venezuelano",
})
COPAS_SUL_AMERICANAS = frozenset({"Copa Libertadores", "Copa Sul-Americana",
                                  "Copa do Brasil"})


def _sul_americana(liga):
    return liga in LIGAS_SUL_AMERICANAS or liga in COPAS_SUL_AMERICANAS


def _linha_nacional(linhas, competicao=None):
    """
    A linha do campeonato nacional do time: a de maior amostra fora dos
    torneios continentais - e, com a `competicao`, so entre as ligas do
    continente dela. None se ele so aparece em torneio continental.
    """
    nacionais = [
        linha for linha in linhas
        if linha.get("league") not in COMPETICOES_CONTINENTAIS
        and (competicao is None
             or _sul_americana(linha.get("league")) == _sul_americana(competicao))
    ]
    if not nacionais:
        return None
    return max(nacionais, key=lambda linha: _num(linha.get("games_eff"), 0) or 0)
