"""
Do historico para a previsao.

A planilha descreve cada time isolado. Aqui os times finalmente se cruzam:
o ataque de um lado encontra a defesa do outro e vira gol esperado, e o gol
esperado vira probabilidade.

A conta e a de sempre em modelo de futebol:

    gols esperados do mandante = forca de ataque em casa (A)
                               x forca de defesa fora (B)
                               x media de gols do mandante na liga

Com os dois lambdas, Poisson da a distribuicao de placares, e dela sai tudo:
over, BTTS, cada time marcar, vitoria, empate, derrota.

Nada aqui usa odds. E previsao a partir do que os times fizeram, nao aposta
com vantagem sobre o mercado - para isso faltaria a odd e a margem da casa.
"""


from collections import namedtuple

import pandas as pd

from modelo import ajustes_de_estilo as ajustes_de_estilo_mod
from modelo.gols.arbitros import (  # noqa: F401 (reexportados)
    MIN_JOGOS_ARBITRO,
    SIGMAS,
    referee_stats,
)
from modelo.gols.calibracao import (  # noqa: F401 (reexportados)
    CALIBRACAO,
    aplicar_calibracao,
    calibrar,
)
from modelo.gols.combinadas import (  # noqa: F401 (reexportados)
    COMBINADAS,
    combined_baselines,
    combined_probabilities,
)
from modelo.gols.conferencia import (  # noqa: F401 (reexportados)
    VERIFICADORES,
    _com_ht,
    _sem_ht,
)
from modelo.gols.entradas import ENTRADAS  # noqa: F401 (reexportado)
from modelo.gols.incerteza import (  # noqa: F401 (reexportados)
    COM_INTERVALO,
    SEMENTE,
    SORTEIOS,
    _intervals_em_python_puro,
    _mercados_em_lote,
    intervals,
    relative_error,
)
from modelo.gols.nomes import (  # noqa: F401 (reexportados)
    NOMES_LIGA,
    nome_da_liga,
)

# As partes do modelo moram em modelo/gols/; os nomes continuam
# disponiveis aqui (previsao.probabilities, previsao.VERIFICADORES...).
from modelo.gols.probabilidades import (  # noqa: F401 (reexportados)
    MAX_GOALS,
    _num,
    probabilities,
    sample_size,
)
from modelo.gols.tempos import (  # noqa: F401 (reexportados)
    SHARE_HT_PADRAO,
    SHARE_K,
    _share,
    half_time_lambdas,
    half_time_probabilities,
)
from nucleo import opcoes, poisson
from nucleo.forca_dos_times import encolher
from nucleo.forca_entre_ligas import ForcaEntreLigas
from nucleo.forca_mle import ForcaPorMaximaVerossimilhanca

# Quantos jogos "ficticios" de media da liga entram na conta de cada time.
# Com 4 rodadas, a forca bruta de um time e quase ruido; isso puxa o numero
# para 1.00 enquanto a amostra nao cresce. Com 30 jogos o efeito some.
SHRINK_K = opcoes.ENCOLHIMENTO_DOS_GOLS


# Etiqueta gravada junto de cada previsao. Quando o modelo muda, as previsoes
# antigas continuam identificaveis e a comparacao entre versoes fica possivel.
MODEL_VERSION = "poisson-calibrado-v8"









def league_bases(teams):
    """Media de gols do mandante e do visitante, liga a liga."""
    bases = {}
    for league, group in teams.groupby("league"):
        home = group["home_gf_per_game"].mean()
        away = group["away_gf_per_game"].mean()
        bases[league] = (
            _num(home, 1.35) or 1.35,
            _num(away, 1.15) or 1.15,
        )
    return bases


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







# --------------------------------------------------------------------------
# Leitura: a probabilidade sozinha nao diz se o jogo foge do normal
# --------------------------------------------------------------------------

# Um jogo com 55% de over 2.5 e banal numa liga que bate 54% e notavel numa
# que bate 40%. O que informa e a distancia entre os dois, nao o numero solto.
#
# As quatro linhas de gol (0.5, 1.5, 2.5, 3.5, 4.5) formam a escada que
# qualquer casa de apostas usa - e o motivo de over_0_5 e over_4_5 estarem
# aqui e nao so nos verificadores de entrada: sem eles no MERCADOS, as duas
# pontas da escada apareceriam na tela sem "comparado ao normal", que e a
# unica coisa que diz se o numero e chance ou e so o obvio do campeonato.
MERCADOS = [
    ("over_0_5", "Mais de 0.5 gols"),
    ("over_1_5", "Mais de 1.5 gols"),
    ("over_2_5", "Mais de 2.5 gols"),
    ("over_3_5", "Mais de 3.5 gols"),
    ("over_4_5", "Mais de 4.5 gols"),
    ("btts", "Ambas equipes marcam"),
    ("home_scores", "{casa} marca"),
    ("away_scores", "{fora} marca"),
]

# Diferenca, em pontos percentuais, a partir da qual o jogo deixa de ser
# rotina. Abaixo disso o modelo esta so repetindo a media da liga.
LEITURA_FORTE = 0.07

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
    # As do FotMob (C em config/ligas_fotmob.txt): o nome tem que ser este la.
    "Europa League",
    "Conference League",
    "Copa Sul-Americana",
    # Nao e continental, mas e o mesmo caso: Serie A contra Serie B e C.
    "Copa do Brasil",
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
    por_liga = {}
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


def confidence(home_games, away_games, matches_na_liga):
    """Quanta amostra sustenta o numero. Dois jogos nao sao uma tendencia."""
    jogos = min(home_games or 0, away_games or 0)
    texto = f"baseado em {jogos:.0f} jogos parecidos com este"

    if jogos >= 10 and matches_na_liga >= 80:
        return "alta", texto
    if jogos >= 6:
        return "media", texto
    return "baixa", f"{texto} — é pouco para confiar"


def _drivers(home, away, base_home, base_away, home_nome, away_nome):
    """
    Frases curtas dizendo de onde vem o numero, com o dado na mao.

    Entra na lista so o que destoa da liga em pelo menos 25% para cima ou
    para baixo. Dizer que um time marca exatamente a media nao ajuda ninguem
    a decidir nada.
    """
    candidatos = [
        (home, "home_gf_per_game", base_home, home_nome, "marca", "em casa"),
        (home, "home_ga_per_game", base_away, home_nome, "sofre", "em casa"),
        (away, "away_gf_per_game", base_away, away_nome, "marca", "fora"),
        (away, "away_ga_per_game", base_home, away_nome, "sofre", "fora"),
    ]

    frases = []
    for time, coluna, referencia, nome, verbo, mando in candidatos:
        valor = _num(time.get(coluna))
        if valor is None or not referencia:
            continue

        razao = valor / referencia
        if razao >= 1.25:
            comparacao = f"{(razao - 1) * 100:.0f}% acima da liga"
        elif razao <= 0.75:
            comparacao = f"{(1 - razao) * 100:.0f}% abaixo da liga"
        else:
            continue

        frases.append((
            abs(razao - 1),
            f"{nome} {verbo} {valor:.1f} por jogo {mando} - {comparacao}",
        ))

    frases.sort(reverse=True)
    return [texto for _, texto in frases[:3]]


def assess(probs, base, home, away, bases_liga, home_nome, away_nome):
    """Transforma as probabilidades em leitura: o que dizer sobre o jogo."""
    base_home, base_away = bases_liga

    deltas = {
        chave: probs[chave] - base.get(chave, probs[chave])
        for chave, _ in MERCADOS
    }

    # O mercado que mais foge do padrao da liga e o unico que vale destacar.
    chave, rotulo = max(MERCADOS, key=lambda m: abs(deltas[m[0]]))
    delta = deltas[chave]

    delta_gols = deltas["over_2_5"]
    if delta_gols >= LEITURA_FORTE:
        tag, tag_label = "gols", "Jogo com cara de muitos gols"
    elif delta_gols <= -LEITURA_FORTE:
        tag, tag_label = "poucos", "Jogo com cara de poucos gols"
    else:
        tag, tag_label = "neutro", "Jogo dentro do normal do campeonato"

    nivel, nivel_texto = confidence(
        sample_size(home, "home"),
        sample_size(away, "away"),
        base.get("matches", 0),
    )

    return {
        "base": {chave: base.get(chave) for chave, _ in MERCADOS},
        # A liga inteira, para a tela de entradas cruzar qualquer planilhas_publicas.
        "base_completa": {k: v for k, v in base.items() if k != "matches"},
        "deltas": deltas,
        "tag": tag,
        "tag_label": tag_label,
        "confidence": nivel,
        "confidence_text": nivel_texto,
        "highlight": {
            "market": rotulo.format(casa=home_nome, fora=away_nome),
            "chave": chave,
            "prob": probs[chave],
            "delta": delta,
            "base": base.get(chave),
        },
        "why": _drivers(home, away, base_home, base_away, home_nome, away_nome),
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


def ajustar_forca_entre_ligas(games, por_nome, bases, forcas_mle):
    """
    O fator de cada liga, tirado dos jogos continentais ja disputados.

    Cada jogo entra com os gols esperados que `build_predictions` daria a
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


def _linha_de_modelo_externo(nome, competicao):
    """
    Uma linha de time para jogo cujos gols esperados vem de outro modelo.
    Sem estatistica de gols: as frases "marca X% acima da liga" ficam de
    fora em vez de inventadas, e a faixa de incerteza vem pronta.
    """
    return {"team": nome, "league": competicao, "games_eff": 0,
            "home_games": 0, "away_games": 0}


# Os gols esperados de um jogo e o que explica de onde vieram.
GolsDoJogo = namedtuple(
    "GolsDoJogo",
    "home away misturado base_home base_away lambda_home lambda_away "
    "fator_casa fator_fora",
)


def _gols_de_modelo_externo(home_name, away_name, competicao, externo):
    """
    Gols esperados prontos (selecoes, pelo Elo): nada de forca de clube,
    fator de liga ou ajuste de estilo, que falam de clube.
    """
    base_home, base_away = externo["base"]
    lambda_home, lambda_away = externo["lambdas"]
    return GolsDoJogo(
        _linha_de_modelo_externo(home_name, competicao),
        _linha_de_modelo_externo(away_name, competicao),
        False, base_home, base_away, lambda_home, lambda_away, None, None,
    )


def _gols_de_clube(home_name, away_name, competicao, por_nome, bases, forcas_mle,
                   forca_entre_ligas, ajustes_de_estilo):
    """
    Os gols esperados de um jogo de clubes, ou None se um dos times nao esta
    na base: a forca de cada um (a MLE, quando ha), o ambiente de gols da
    competicao, o fator de liga nos torneios continentais e os ajustes de
    estilo.
    """
    linhas_casa = por_nome.get(home_name)
    linhas_fora = por_nome.get(away_name)
    if not linhas_casa or not linhas_fora:
        return None

    home = melhor_linha(linhas_casa, competicao)
    away = melhor_linha(linhas_fora, competicao)

    # Jogo em que pelo menos um dos times e descrito por outra
    # competicao: a comparacao entre ligas e so aproximada.
    misturado = competicao not in (home.get("league"), away.get("league"))

    # O ambiente de gols e o da competicao onde o jogo acontece; a forca
    # dos times vem da competicao que melhor os descreve.
    base_home, base_away = bases_do_jogo(
        bases, competicao, home["league"], away["league"]
    )
    home_com_mle = _com_forca_mle(home, forcas_mle, "home")
    away_com_mle = _com_forca_mle(away, forcas_mle, "away")
    lambda_home, lambda_away = expected_goals(
        home_com_mle, away_com_mle, base_home, base_away
    )
    # Times de ligas nacionais diferentes num torneio continental: a
    # forca de cada um esta na regua da propria liga, e o fator de liga
    # traz as duas para a mesma regua - so a diferenca muda, a soma de
    # gols esperados fica.
    fator_casa = fator_fora = None
    if (
        forca_entre_ligas is not None
        and competicao in COMPETICOES_CONTINENTAIS
        and home["league"] != away["league"]
    ):
        ajustado = forca_entre_ligas.aplicar(
            lambda_home, lambda_away, home["league"], away["league"]
        )
        if ajustado != (lambda_home, lambda_away):
            lambda_home, lambda_away = ajustado
            fator_casa = forca_entre_ligas.fator(home["league"])
            fator_fora = forca_entre_ligas.fator(away["league"])
    # Chute a gol e profundidade de construcao nao mudam a soma de gols
    # esperada, so refinam a diferenca entre os dois lados - ver
    # ajustes_de_estilo para a medicao que justifica isto.
    lambda_home, lambda_away = ajustes_de_estilo_mod.aplicar_todos(
        ajustes_de_estilo, competicao or home["league"],
        home_name, away_name, lambda_home, lambda_away,
    )
    return GolsDoJogo(home, away, misturado, base_home, base_away,
                      lambda_home, lambda_away, fator_casa, fator_fora)


def _arbitro(match):
    """O arbitro, quando ja foi escalado (costuma ser poucos dias antes)."""
    return next(
        (
            pessoa.get("name")
            for pessoa in (match.get("referees") or [])
            if pessoa.get("type") == "REFEREE"
        ),
        None,
    )


def _probabilidades(gols, baseline, fatores_de_calibracao, erro):
    """
    Todas as chances do jogo a partir do par de lambdas: as do placar, com
    a calibracao (a conviccao reduzida onde o backtest mostrou que ela nao
    se sustenta - feito aqui, vale para o card, as entradas e o banco), os
    dois tempos, as combinadas e a faixa de incerteza.
    """
    lambda_home, lambda_away = gols.lambda_home, gols.lambda_away
    probs = aplicar_calibracao(
        probabilities(lambda_home, lambda_away), baseline, fatores_de_calibracao,
    )
    ht_casa, ht_fora = half_time_lambdas(lambda_home, lambda_away, gols.home, gols.away)
    probs.update(
        half_time_probabilities(lambda_home, lambda_away, ht_casa, ht_fora)
    )
    probs["combinadas"] = combined_probabilities(
        poisson.matriz_de_placares(lambda_home, lambda_away)
    )
    probs["intervals"] = intervals(lambda_home, lambda_away, *erro)
    return probs


def _ajustar_confianca(leitura, externo, gols):
    """
    O modelo externo tem a confianca dele; jogo de times de campeonatos
    diferentes perde um degrau: forca de ataque e sempre relativa a propria
    liga, e cruzar duas acrescenta uma incerteza que a contagem de jogos nao
    captura.
    """
    if externo:
        leitura["confidence"] = "media"
        leitura["confidence_text"] = externo["texto"]
    elif gols.misturado and leitura["confidence"] != "baixa":
        leitura["confidence"] = (
            "media" if leitura["confidence"] == "alta" else "baixa"
        )
        leitura["confidence_text"] += " (times de campeonatos diferentes"
        leitura["confidence_text"] += (
            ", ajustado pela força de cada liga)" if gols.fator_casa else ")"
        )
    return leitura


def _versao(ajuste_de_calibracao):
    """A versao que marca cada previsao: a do modelo, e a recalibracao se houve."""
    return (
        f"{MODEL_VERSION}+recal-{ajuste_de_calibracao['quando']}"
        if ajuste_de_calibracao.get("quando") else MODEL_VERSION
    )


def build_predictions(teams, fixtures, baselines=None, arbitros=None,
                      ajustes_de_estilo=None, games=None,
                      forca_entre_ligas=None, ajuste_de_calibracao=None,
                      lambdas_externos=None):
    """
    Uma previsao por jogo agendado cujos dois times estao na base.

    `lambdas_externos`: fixture_id -> gols esperados vindos de outro modelo
    (o de selecoes, pelo Elo - modelo.selecoes), com o nome do modelo. Esses
    jogos pulam a forca de clube e seguem o mesmo caminho dali em diante:
    probabilidades, tempos, combinadas, card, banco.
    """
    lambdas_externos = lambdas_externos or {}
    bases = league_bases(teams)
    baselines = baselines or {}
    arbitros = arbitros or {}
    ajustes_de_estilo = ajustes_de_estilo or []
    # O ajuste da recalibracao automatica, se houver: fatores sobre os k do
    # backtest, e a versao que marca cada previsao feita com eles.
    ajuste_de_calibracao = ajuste_de_calibracao or {}
    fatores_de_calibracao = ajuste_de_calibracao.get("fatores") or {}
    versao = _versao(ajuste_de_calibracao)
    # games=None (por exemplo, em teste que nao monta um quadro completo)
    # deixa forcas_mle vazio, e todo mundo segue na razao simples.
    forcas_mle = ajustar_forcas_mle(games, bases) if games is not None else {}

    por_nome = {}
    for row in teams.to_dict("records"):
        por_nome.setdefault(row["team"], []).append(row)

    # Quanto vale cada liga, tirado dos jogos continentais. Quem chama pode
    # passar um ja ajustado (os testes fazem isso); sem quadro, fica sem.
    if forca_entre_ligas is None and games is not None:
        forca_entre_ligas = ajustar_forca_entre_ligas(
            games, por_nome, bases, forcas_mle
        )

    previsoes = []
    ignorados = []
    for match in fixtures:
        home_name = match["homeTeam"]["name"]
        away_name = match["awayTeam"]["name"]
        competicao = (match.get("competition") or {}).get("name") or ""

        externo = lambdas_externos.get(match["id"])
        if externo:
            gols = _gols_de_modelo_externo(home_name, away_name, competicao, externo)
        else:
            gols = _gols_de_clube(home_name, away_name, competicao, por_nome, bases,
                                  forcas_mle, forca_entre_ligas, ajustes_de_estilo)
            if gols is None:
                ignorados.append(f"{home_name} x {away_name}")
                continue
        home, away = gols.home, gols.away
        codigo = (match.get("competition") or {}).get("code", "")
        curto, completo = nome_da_liga(codigo, competicao or home["league"])
        arbitro = _arbitro(match)
        baseline = baselines.get(competicao, baselines.get(home["league"], {}))

        probs = _probabilidades(
            gols, baseline, fatores_de_calibracao,
            externo["erro"] if externo else relative_error(home, away),
        )
        leitura = _ajustar_confianca(assess(
            probs,
            baseline,
            home,
            away,
            (gols.base_home, gols.base_away),
            match["homeTeam"].get("shortName") or home_name,
            match["awayTeam"].get("shortName") or away_name,
        ), externo, gols)
        probs = {**probs, **leitura}

        previsoes.append({
            "fixture_id": match["id"],
            "utc_date": match["utcDate"],
            "league": competicao or home["league"],
            "league_code": codigo,
            "competicao_mista": gols.misturado,
            "liga_da_casa": home.get("league"),
            "liga_do_visitante": away.get("league"),
            # Quanto cada liga vale frente as outras, quando o fator entrou.
            "fator_liga_casa": gols.fator_casa,
            "fator_liga_visitante": gols.fator_fora,
            "league_curto": curto,
            "league_nome": completo,
            "home": home_name,
            "away": away_name,
            "home_short": match["homeTeam"].get("shortName") or home_name,
            "away_short": match["awayTeam"].get("shortName") or away_name,
            "home_crest": match["homeTeam"].get("crest") or "",
            "away_crest": match["awayTeam"].get("crest") or "",
            # A amostra que sustenta o numero: 2 jogos e 20 jogos nao valem
            # a mesma coisa, e quem le precisa ver isso.
            "home_games": int(_num(home.get("home_games"), 0) or 0),
            "away_games": int(_num(away.get("away_games"), 0) or 0),
            "home_games_eff": round(sample_size(home, "home"), 1),
            "away_games_eff": round(sample_size(away, "away"), 1),
            "versao": versao,
            "referee": arbitro,
            "referee_stats": arbitros.get(arbitro) if arbitro else None,
            # Da pagina do jogo no FotMob, quando ha (coleta.do_fotmob.
            # anotar_antes_do_jogo). So para mostrar e guardar: o modelo nao
            # usa, porque nao ha historico de desfalques para medir o efeito.
            "desfalques": match.get("desfalques"),
            "escalacao": match.get("escalacao"),
            **probs,
        })

    previsoes.sort(key=lambda p: p["utc_date"])
    return previsoes, ignorados
