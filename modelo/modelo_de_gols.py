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

import math
import random

import numpy as np
import pandas as pd

from modelo import ajustes_de_estilo as ajustes_de_estilo_mod
from nucleo import opcoes, poisson
from nucleo.forca_dos_times import encolher
from nucleo.forca_entre_ligas import ForcaEntreLigas
from nucleo.forca_mle import ForcaPorMaximaVerossimilhanca

# Quantos jogos "ficticios" de media da liga entram na conta de cada time.
# Com 4 rodadas, a forca bruta de um time e quase ruido; isso puxa o numero
# para 1.00 enquanto a amostra nao cresce. Com 30 jogos o efeito some.
SHRINK_K = opcoes.ENCOLHIMENTO_DOS_GOLS

# Ate quantos gols por time a matriz de placares vai.
MAX_GOALS = poisson.TETO_PADRAO

# Etiqueta gravada junto de cada previsao. Quando o modelo muda, as previsoes
# antigas continuam identificaveis e a comparacao entre versoes fica possivel.
MODEL_VERSION = "poisson-calibrado-v7"


def _num(value, default=None):
    """None e NaN viram o padrao: a planilha tem buracos onde faltou jogo."""
    if value is None:
        return default
    try:
        if math.isnan(value):
            return default
    except TypeError:
        return default
    return value





def sample_size(time, prefixo):
    """
    Quantos jogos sustentam o numero, ja descontada a idade deles.

    Com varias temporadas na base, a contagem crua engana: 19 jogos do ano
    passado nao valem 19 jogos deste ano. games_eff e a soma dos pesos.
    """
    efetiva = _num(time.get(f"{prefixo}_games_eff"))
    if efetiva is not None:
        return efetiva
    return _num(time.get(f"{prefixo}_games"), 0) or 0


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





def probabilities(lambda_home, lambda_away, max_goals=MAX_GOALS):
    """Tudo o que se pode perguntar sobre o jogo, a partir dos dois lambdas."""
    grid = poisson.matriz_de_placares(lambda_home, lambda_away, max_goals)
    n = len(grid)

    home_win = sum(grid[i][j] for i in range(n) for j in range(n) if i > j)
    draw = sum(grid[i][i] for i in range(n))
    away_win = sum(grid[i][j] for i in range(n) for j in range(n) if i < j)

    def over(line):
        """P(total de gols acima da linha). over(2.5) = 3 gols ou mais."""
        limite = math.floor(line)
        under = sum(
            grid[i][j] for i in range(n) for j in range(n) if i + j <= limite
        )
        return 1 - under

    # Marcar pelo menos um gol e o complemento de nao marcar nenhum.
    home_scores = 1 - math.exp(-lambda_home)
    away_scores = 1 - math.exp(-lambda_away)

    placares = sorted(
        (
            (grid[i][j], i, j)
            for i in range(min(n, 6))
            for j in range(min(n, 6))
        ),
        reverse=True,
    )[:3]

    btts = home_scores * away_scores

    return {
        "lambda_home": lambda_home,
        "lambda_away": lambda_away,
        "expected_total": lambda_home + lambda_away,
        "home_win": home_win,
        "draw": draw,
        "away_win": away_win,
        # Dupla chance: onde moram as probabilidades altas do 1X2.
        "home_or_draw": home_win + draw,
        "no_draw": home_win + away_win,
        "draw_or_away": draw + away_win,
        "over_0_5": over(0.5),
        "over_1_5": over(1.5),
        "over_2_5": over(2.5),
        "over_3_5": over(3.5),
        "over_4_5": over(4.5),
        "under_1_5": 1 - over(1.5),
        "under_2_5": 1 - over(2.5),
        "under_3_5": 1 - over(3.5),
        "under_4_5": 1 - over(4.5),
        "btts": btts,
        "btts_nao": 1 - btts,
        "home_scores": home_scores,
        "away_scores": away_scores,
        # Nao sofrer gol e o adversario marcar zero.
        "home_clean_sheet": math.exp(-lambda_away),
        "away_clean_sheet": math.exp(-lambda_home),
        "top_scores": [
            {"home": i, "away": j, "p": p} for p, i, j in placares
        ],
    }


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
    # As do FotMob (C em ligas_fotmob.txt): o nome tem que ser este la.
    "Europa League",
    "Conference League",
    "Copa Sul-Americana",
    # Nao e continental, mas e o mesmo caso: Serie A contra Serie B e C.
    "Copa do Brasil",
})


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
        nacional = _linha_nacional(linhas)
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


def _linha_nacional(linhas):
    """
    A linha do campeonato nacional do time: a de maior amostra fora dos
    torneios continentais. None se ele so aparece em torneio continental.
    """
    nacionais = [
        linha for linha in linhas
        if linha.get("league") not in COMPETICOES_CONTINENTAIS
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
        nacional_casa = _linha_nacional(por_nome.get(linha.casa, []))
        nacional_fora = _linha_nacional(por_nome.get(linha.fora, []))
        if not nacional_casa or not nacional_fora:
            continue
        base_home, base_away = bases.get(linha.league, (1.35, 1.15))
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
    versao = (
        f"{MODEL_VERSION}+recal-{ajuste_de_calibracao['quando']}"
        if ajuste_de_calibracao.get("quando") else MODEL_VERSION
    )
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
            # Gols esperados prontos (selecoes, pelo Elo): nada de forca de
            # clube, fator de liga ou ajuste de estilo, que falam de clube.
            home = _linha_de_modelo_externo(home_name, competicao)
            away = _linha_de_modelo_externo(away_name, competicao)
            misturado = False
            base_home, base_away = externo["base"]
            lambda_home, lambda_away = externo["lambdas"]
            fator_casa = fator_fora = None
        else:
            linhas_casa = por_nome.get(home_name)
            linhas_fora = por_nome.get(away_name)
            if not linhas_casa or not linhas_fora:
                ignorados.append(f"{home_name} x {away_name}")
                continue

            home = melhor_linha(linhas_casa, competicao)
            away = melhor_linha(linhas_fora, competicao)

            # Jogo em que pelo menos um dos times e descrito por outra
            # competicao: a comparacao entre ligas e so aproximada.
            misturado = competicao not in (home.get("league"), away.get("league"))

            # O ambiente de gols e o da competicao onde o jogo acontece; a forca
            # dos times vem da competicao que melhor os descreve.
            base_home, base_away = bases.get(
                competicao, bases.get(home["league"], (1.35, 1.15))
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
        codigo = (match.get("competition") or {}).get("code", "")
        curto, completo = nome_da_liga(codigo, competicao or home["league"])

        # O arbitro so aparece quando ja foi escalado, o que costuma
        # acontecer poucos dias antes do jogo.
        arbitro = next(
            (
                pessoa.get("name")
                for pessoa in (match.get("referees") or [])
                if pessoa.get("type") == "REFEREE"
            ),
            None,
        )

        probs = probabilities(lambda_home, lambda_away)

        # A conviccao do modelo e reduzida onde o backtest mostrou que ela
        # nao se sustenta. Feito aqui, vale para o card, para as entradas e
        # para o que vai ao banco.
        probs = aplicar_calibracao(
            probs,
            baselines.get(competicao, baselines.get(home["league"], {})),
            fatores_de_calibracao,
        )

        # Os dois tempos, as combinadas e a faixa de incerteza saem todos do
        # mesmo par de lambdas.
        ht_casa, ht_fora = half_time_lambdas(lambda_home, lambda_away, home, away)
        probs.update(
            half_time_probabilities(lambda_home, lambda_away, ht_casa, ht_fora)
        )
        probs["combinadas"] = combined_probabilities(
            poisson.matriz_de_placares(lambda_home, lambda_away)
        )
        probs["intervals"] = intervals(
            lambda_home, lambda_away,
            *(externo["erro"] if externo else relative_error(home, away)),
        )

        leitura = assess(
            probs,
            baselines.get(competicao, baselines.get(home["league"], {})),
            home,
            away,
            (base_home, base_away),
            match["homeTeam"].get("shortName") or home_name,
            match["awayTeam"].get("shortName") or away_name,
        )
        if externo:
            leitura["confidence"] = "media"
            leitura["confidence_text"] = externo["texto"]
        elif misturado and leitura["confidence"] != "baixa":
            # Forca de ataque e sempre relativa a propria liga: cruzar duas
            # ligas diferentes acrescenta uma incerteza que a contagem de
            # jogos nao captura.
            leitura["confidence"] = (
                "media" if leitura["confidence"] == "alta" else "baixa"
            )
            leitura["confidence_text"] += " (times de campeonatos diferentes"
            leitura["confidence_text"] += (
                ", ajustado pela força de cada liga)" if fator_casa else ")"
            )

        probs = {**probs, **leitura}

        previsoes.append({
            "fixture_id": match["id"],
            "utc_date": match["utcDate"],
            "league": competicao or home["league"],
            "league_code": codigo,
            "competicao_mista": misturado,
            "liga_da_casa": home.get("league"),
            "liga_do_visitante": away.get("league"),
            # Quanto cada liga vale frente as outras, quando o fator entrou.
            "fator_liga_casa": fator_casa,
            "fator_liga_visitante": fator_fora,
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
            **probs,
        })

    previsoes.sort(key=lambda p: p["utc_date"])
    return previsoes, ignorados


# --------------------------------------------------------------------------
# Historico: sem guardar, nunca saberemos se o modelo presta


# --------------------------------------------------------------------------
# Entradas: todos os mercados de todos os jogos, em uma lista so
# --------------------------------------------------------------------------

# (grupo, frase, chave). {casa} e {fora} viram o nome do time.
#
# A frase usa o mesmo vocabulario da Betano - "Mais de 2.5 gols", "Criciuma
# ou Operario-PR" -, de proposito. Ate a versao anterior deste arquivo
# escrevia "saem 3 gols ou mais" achando isso mais natural; a pessoa que usa
# o projeto apontou o problema real: se o objetivo e montar a aposta aqui e
# replicar ela na casa, a frase precisa ser a MESMA que aparece na tela de
# la, nao uma traducao livre dela. Duas pessoas que conhecem apostas jogam
# fora tempo tentando decidir se "sai pelo menos 1 gol" e "mais de 0.5" sao
# a mesma coisa - e sao, mas a pessoa nao deveria precisar descobrir isso.
#
# Os nomes dos grupos tambem seguem a Betano onde ela separa: "Resultado
# Final" (1x2) e "Chance Dupla" (as combinacoes de dois) sao duas secoes
# distintas la, entao viram duas familias aqui - nao uma "Quem ganha" so.
ENTRADAS = [
    ("Total de Gols", "Mais de 0.5 gols", "over_0_5"),
    ("Total de Gols", "Mais de 1.5 gols", "over_1_5"),
    ("Total de Gols", "Mais de 2.5 gols", "over_2_5"),
    ("Total de Gols", "Mais de 3.5 gols", "over_3_5"),
    ("Total de Gols", "Mais de 4.5 gols", "over_4_5"),
    ("Total de Gols", "Menos de 1.5 gols", "under_1_5"),
    ("Total de Gols", "Menos de 2.5 gols", "under_2_5"),
    ("Total de Gols", "Menos de 3.5 gols", "under_3_5"),
    ("Total de Gols", "Menos de 4.5 gols", "under_4_5"),
    ("Quem marca", "Ambas equipes marcam", "btts"),
    ("Quem marca", "Pelo menos um time fica sem marcar", "btts_nao"),
    ("Quem marca", "{casa} marca pelo menos 1 gol", "home_scores"),
    ("Quem marca", "{fora} marca pelo menos 1 gol", "away_scores"),
    ("Quem marca", "{casa} não leva gol", "home_clean_sheet"),
    ("Quem marca", "{fora} não leva gol", "away_clean_sheet"),
    ("Resultado Final", "{casa} vence", "home_win"),
    ("Resultado Final", "Empate", "draw"),
    ("Resultado Final", "{fora} vence", "away_win"),
    ("Chance Dupla", "{casa} ou Empate", "home_or_draw"),
    ("Chance Dupla", "{casa} ou {fora}", "no_draw"),
    ("Chance Dupla", "{fora} ou Empate", "draw_or_away"),
    ("Total de Gols - 1º Tempo", "Mais de 0.5 gols no 1º tempo",
     "ht_over_0_5"),
    ("Total de Gols - 1º Tempo", "Mais de 1.5 gols no 1º tempo",
     "ht_over_1_5"),
    ("Total de Gols - 1º Tempo", "Menos de 0.5 gols no 1º tempo",
     "ht_under_0_5"),
    ("Total de Gols - 2º Tempo", "Mais de 0.5 gols no 2º tempo",
     "sh_over_0_5"),
    ("Total de Gols - 2º Tempo", "Mais de 1.5 gols no 2º tempo",
     "sh_over_1_5"),
    # Sem equivalente direto confirmado na Betano - fica em Combinadas por
    # ser, de fato, duas condicoes ao mesmo tempo (gol no 1º E no 2º tempo).
    ("Combinadas", "Sai gol nos dois tempos", "gol_nos_dois_tempos"),
]

# Abaixo disso a entrada nao interessa para quem procura o que costuma bater.
ENTRY_MIN_PROB = opcoes.CHANCE_MINIMA_DA_ENTRADA


def entries(previsoes, minimo=ENTRY_MIN_PROB):
    """
    Achata as previsoes numa lista de entradas acima do corte.

    Uma linha por mercado por jogo. A probabilidade manda na ordem, mas a
    diferenca para a media da liga vai junto: um over 0.5 de 93% aparece em
    todo jogo e nao e achado nenhum, enquanto um de 93% numa liga de 85% e.
    """
    base_vazia = {}
    linhas = []

    for p in previsoes:
        base = p.get("base_completa") or base_vazia
        casa = p["home_short"]
        fora = p["away_short"]

        faixas = p.get("intervals") or {}

        def entrada(familia, rotulo, prob, referencia, faixa, chave, p=p,
                    casa=casa, fora=fora):
            return {
                "fixture_id": p["fixture_id"],
                # A chave e o que permite conferir a entrada depois do jogo;
                # o rotulo tem nome de time dentro e nao serve para isso.
                "chave": chave,
                "utc_date": p["utc_date"],
                "league_code": p["league_code"] or p["league"],
                "league_curto": p.get("league_curto") or p["league"],
                "league_nome": p.get("league_nome") or p["league"],
                "league": p["league"],
                "jogo": f"{casa} x {fora}",
                "familia": familia,
                "mercado": rotulo.format(casa=casa, fora=fora),
                "prob": prob,
                "base": referencia,
                "delta": None if referencia is None else prob - referencia,
                "lo": (faixa or {}).get("lo"),
                "hi": (faixa or {}).get("hi"),
                "confidence": p.get("confidence", "baixa"),
                "confidence_text": p.get("confidence_text", ""),
                "expected_total": p["expected_total"],
            }

        for familia, modelo, chave in ENTRADAS:
            prob = p.get(chave)
            if prob is None or prob < minimo:
                continue
            linhas.append(entrada(
                familia, modelo, prob, base.get(chave), faixas.get(chave),
                chave,
            ))

        # As combinadas vem com o rotulo como chave, porque a condicao sobre
        # o placar e que as define - nao ha nome curto util para elas.
        for rotulo, prob in (p.get("combinadas") or {}).items():
            if prob < minimo:
                continue
            linhas.append(entrada(
                "Combinadas", rotulo, prob, base.get(rotulo), None, rotulo,
            ))

    # Mais provavel primeiro; empate na probabilidade, decide quem foge mais
    # do padrao da liga.
    linhas.sort(key=lambda linha: (-linha["prob"], -(linha["delta"] or 0)))
    return linhas


# --------------------------------------------------------------------------
# Os dois tempos
# --------------------------------------------------------------------------

# Fatia dos gols que costuma sair antes do intervalo. E notavelmente estavel
# entre ligas e temporadas: por volta de 43%, com o segundo tempo ficando com
# o resto. Serve de ancora quando o time tem poucos gols na amostra.
SHARE_HT_PADRAO = 0.44

# Quantos gols de "amostra ficticia" na media puxam a fatia de um time. Com 10
# gols marcados, a fatia propria do time ainda e quase ruido.
SHARE_K = 25.0


def _share(valor, gols, padrao=SHARE_HT_PADRAO, k=SHARE_K):
    """Fatia do time puxada para o padrao enquanto ele tem poucos gols."""
    valor = _num(valor)
    gols = _num(gols, 0) or 0
    if valor is None:
        return padrao
    return (gols * valor + k * padrao) / (gols + k)


def half_time_lambdas(lambda_home, lambda_away, home, away, prefixo=("home", "away")):
    """
    Divide os gols esperados entre primeiro e segundo tempo.

    Quem ataca tem um ritmo (marca cedo ou cresce depois) e quem defende
    tambem (segura o comeco ou cansa no fim). A fatia usada e a media das
    duas, cada uma ja puxada para o padrao da liga conforme a amostra.
    """
    casa, fora = prefixo
    # Gols observados = media por jogo x amostra. Quanto mais gols, mais a
    # fatia propria do time vale, e menos o padrao da liga puxa.
    gols_casa = (
        _num(home.get(f"{casa}_gf_per_game"), 0) or 0
    ) * sample_size(home, casa)
    gols_fora = (
        _num(away.get(f"{fora}_gf_per_game"), 0) or 0
    ) * sample_size(away, fora)

    ataque_casa = _share(home.get("gf_share_ht"), gols_casa)
    defesa_fora = _share(away.get("ga_share_ht"), gols_fora)
    ataque_fora = _share(away.get("gf_share_ht"), gols_fora)
    defesa_casa = _share(home.get("ga_share_ht"), gols_casa)

    fatia_casa = (ataque_casa + defesa_fora) / 2
    fatia_fora = (ataque_fora + defesa_casa) / 2

    return lambda_home * fatia_casa, lambda_away * fatia_fora


def half_time_probabilities(lambda_home, lambda_away, ht_home, ht_away):
    """Mercados de tempo, a partir dos gols esperados de cada metade."""
    primeiro = ht_home + ht_away
    segundo = max((lambda_home + lambda_away) - primeiro, 0.01)

    sem_gol_1t = math.exp(-primeiro)
    sem_gol_2t = math.exp(-segundo)

    return {
        "ht_expected": primeiro,
        "sh_expected": segundo,
        "ht_over_0_5": 1 - sem_gol_1t,
        "ht_over_1_5": 1 - sem_gol_1t * (1 + primeiro),
        "ht_under_0_5": sem_gol_1t,
        "sh_over_0_5": 1 - sem_gol_2t,
        "sh_over_1_5": 1 - sem_gol_2t * (1 + segundo),
        # Os dois tempos sao tratados como independentes. Ha uma correlacao
        # pequena na vida real (jogo aberto costuma seguir aberto), entao
        # este numero tende a ficar um tico abaixo do verdadeiro.
        "gol_nos_dois_tempos": (1 - sem_gol_1t) * (1 - sem_gol_2t),
    }


# --------------------------------------------------------------------------
# Combinadas: a matriz de placares sabe o que a multiplicacao nao sabe
# --------------------------------------------------------------------------

# (rotulo, condicao sobre o placar). A mesma condicao serve para somar celulas
# da matriz e para contar jogos reais da liga, entao previsao e referencia
# falam exatamente da mesma coisa.
# Mesmo ajuste de vocabulario da lista ENTRADAS: "mais de X.5 gols", nao
# "saem X gols ou mais" - para bater com o que aparece na Betano.
COMBINADAS = [
    ("Mais de 1.5 gols e ambas equipes marcam",
     lambda i, j: i + j >= 2 and i >= 1 and j >= 1),
    ("Mais de 2.5 gols e ambas equipes marcam",
     lambda i, j: i + j >= 3 and i >= 1 and j >= 1),
    ("Menos de 3.5 gols e ambas equipes marcam",
     lambda i, j: i + j <= 3 and i >= 1 and j >= 1),
    ("{casa} vence e mais de 1.5 gols",
     lambda i, j: i > j and i + j >= 2),
    ("{casa} vence e mais de 2.5 gols",
     lambda i, j: i > j and i + j >= 3),
    ("{fora} vence e mais de 2.5 gols",
     lambda i, j: i < j and i + j >= 3),
    ("{casa} vence sem levar gol", lambda i, j: i > j and j == 0),
    ("{fora} vence sem levar gol", lambda i, j: i < j and i == 0),
    ("{casa} não perde e mais de 1.5 gols",
     lambda i, j: i >= j and i + j >= 2),
    ("{casa} não perde e menos de 3.5 gols",
     lambda i, j: i >= j and i + j <= 3),
]


def combined_probabilities(grid):
    """P(A e B) somando as celulas certas, em vez de multiplicar P(A)xP(B)."""
    n = len(grid)
    return {
        rotulo: sum(
            grid[i][j] for i in range(n) for j in range(n) if condicao(i, j)
        )
        for rotulo, condicao in COMBINADAS
    }


def combined_baselines(fixture_rows):
    """A mesma pergunta feita aos jogos que ja aconteceram, liga a liga."""
    por_liga = {}
    for f in fixture_rows:
        gc, gf = f.get("home_goals"), f.get("away_goals")
        if gc is None or gf is None:
            continue
        por_liga.setdefault(f["league"], []).append((gc, gf, f.get("weight", 1.0)))

    saida = {}
    for liga, jogos in por_liga.items():
        total = sum(p for _, _, p in jogos) or 1.0
        saida[liga] = {
            rotulo: sum(p for gc, gf, p in jogos if condicao(gc, gf)) / total
            for rotulo, condicao in COMBINADAS
        }
    return saida


# --------------------------------------------------------------------------
# Incerteza: 58% com 4 jogos e 58% com 40 nao sao a mesma frase
# --------------------------------------------------------------------------

# Sorteios usados para propagar a incerteza dos lambdas ate a probabilidade.
# 400 ja da estabilidade suficiente nas pontas de 10% e 90%.
SORTEIOS = 400

# Semente fixa: rodar duas vezes seguidas tem que dar o mesmo intervalo,
# senao o numero parece se mexer sozinho entre execucoes.
SEMENTE = 20260920

# Mercados que ganham faixa. Nao vale gastar sorteio no que ninguem le.
COM_INTERVALO = [
    "over_1_5", "over_2_5", "over_3_5", "under_2_5", "under_3_5",
    "btts", "home_scores", "away_scores", "home_win", "draw", "away_win",
    "home_or_draw", "draw_or_away",
]


def relative_error(home, away):
    """
    Quanto os lambdas podem estar errados, em termos relativos.

    Gol e contagem: estimar uma media de gols a partir de N gols observados
    tem erro relativo da ordem de 1/raiz(N). Vinte gols de amostra ja e uma
    estimativa razoavel; tres gols nao e estimativa nenhuma.
    """
    def gols(time, prefixo, coluna):
        media = _num(time.get(f"{prefixo}_{coluna}"), 0) or 0
        return max(media * sample_size(time, prefixo), 1.0)

    ataque_casa = gols(home, "home", "gf_per_game")
    defesa_fora = gols(away, "away", "ga_per_game")
    ataque_fora = gols(away, "away", "gf_per_game")
    defesa_casa = gols(home, "home", "ga_per_game")

    # Dois parametros estimados entram em cada lambda, e os erros se somam
    # em quadratura.
    erro_casa = math.sqrt(1 / ataque_casa + 1 / defesa_fora)
    erro_fora = math.sqrt(1 / ataque_fora + 1 / defesa_casa)
    return erro_casa, erro_fora


def _mercados_em_lote(lh, la, teto=MAX_GOALS):
    """
    Os mercados de COM_INTERVALO para muitos pares de lambdas de uma vez -
    a mesma conta de `probabilities`, em numpy. Com 400 sorteios por jogo e
    quinhentos jogos, o laco em Python puro levava 38 dos 434 segundos do
    pipeline.
    """
    gols = np.arange(teto + 1)
    fatorial = np.array([math.factorial(k) for k in gols], dtype=float)
    pc = np.exp(-lh[:, None]) * lh[:, None] ** gols / fatorial
    pf = np.exp(-la[:, None]) * la[:, None] ** gols / fatorial
    grade = pc[:, :, None] * pf[:, None, :]
    grade /= grade.sum(axis=(1, 2), keepdims=True)
    i, j = np.meshgrid(gols, gols, indexing="ij")

    def soma(mascara):
        return (grade * mascara).sum(axis=(1, 2))

    home_win, draw, away_win = soma(i > j), soma(i == j), soma(i < j)
    home_scores, away_scores = 1 - np.exp(-lh), 1 - np.exp(-la)
    saida = {
        "home_win": home_win, "draw": draw, "away_win": away_win,
        "home_or_draw": home_win + draw, "draw_or_away": draw + away_win,
        "btts": home_scores * away_scores,
        "home_scores": home_scores, "away_scores": away_scores,
    }
    for linha in (1, 2, 3):
        abaixo = soma(i + j <= linha)
        saida[f"over_{linha}_5"] = 1 - abaixo
        saida[f"under_{linha}_5"] = abaixo
    return saida


def intervals(lambda_home, lambda_away, erro_casa, erro_fora,
              chaves=None, sorteios=SORTEIOS):
    """
    Faixa de 10% a 90% de cada probabilidade.

    Sorteia lambdas plausiveis em torno dos estimados (lognormal, que nunca
    devolve gol esperado negativo), recalcula tudo em cada sorteio e olha
    onde as pontas caem. Os sorteios sao os mesmos de sempre (random, com a
    semente fixa); so a conta de cada um e feita em lote.
    """
    chaves = chaves or COM_INTERVALO
    sorteio = random.Random(SEMENTE)
    lh, la = np.empty(sorteios), np.empty(sorteios)
    for k in range(sorteios):
        lh[k] = lambda_home * math.exp(sorteio.gauss(0, erro_casa) - erro_casa**2 / 2)
        la[k] = lambda_away * math.exp(sorteio.gauss(0, erro_fora) - erro_fora**2 / 2)
    lote = _mercados_em_lote(lh, la)

    saida = {}
    for chave in chaves:
        valores = np.sort(lote[chave])
        baixo = float(valores[int(0.10 * len(valores))])
        alto = float(valores[int(0.90 * len(valores)) - 1])
        saida[chave] = {"lo": baixo, "hi": alto, "largura": alto - baixo}
    return saida


def _intervals_em_python_puro(lambda_home, lambda_away, erro_casa, erro_fora,
                              chaves=None, sorteios=SORTEIOS):
    """
    A versao anterior, laco por laco. Fica para o teste provar que a em
    lote da exatamente o mesmo resultado.
    """
    chaves = chaves or COM_INTERVALO
    sorteio = random.Random(SEMENTE)
    coletado = {chave: [] for chave in chaves}
    for _ in range(sorteios):
        lh = lambda_home * math.exp(sorteio.gauss(0, erro_casa) - erro_casa**2 / 2)
        la = lambda_away * math.exp(sorteio.gauss(0, erro_fora) - erro_fora**2 / 2)
        amostra = probabilities(lh, la)
        for chave in chaves:
            coletado[chave].append(amostra[chave])
    saida = {}
    for chave, valores in coletado.items():
        valores.sort()
        baixo = valores[int(0.10 * len(valores))]
        alto = valores[int(0.90 * len(valores)) - 1]
        saida[chave] = {"lo": baixo, "hi": alto, "largura": alto - baixo}
    return saida


# --------------------------------------------------------------------------
# Nomes de campeonato
# --------------------------------------------------------------------------

# A API devolve "Primera Division" e "Campeonato Brasileiro Serie A"; o codigo
# devolve "PD" e "BSA". Nenhum dos dois e como as pessoas chamam a competicao.
NOMES_LIGA = {
    "PL": ("Premier League", "Premier League (Inglaterra)"),
    "ELC": ("Championship", "Championship (Inglaterra)"),
    "PD": ("La Liga", "La Liga (Espanha)"),
    "SA": ("Serie A", "Serie A (Itália)"),
    "BL1": ("Bundesliga", "Bundesliga (Alemanha)"),
    "FL1": ("Ligue 1", "Ligue 1 (França)"),
    "DED": ("Eredivisie", "Eredivisie (Holanda)"),
    "PPL": ("Primeira Liga", "Primeira Liga (Portugal)"),
    "BSA": ("Brasileirão", "Brasileirão Série A"),
    "CL": ("Champions", "Champions League"),
    "CLI": ("Libertadores", "Copa Libertadores"),
    "EC": ("Eurocopa", "Eurocopa"),
    "WC": ("Copa do Mundo", "Copa do Mundo"),
}


def nome_da_liga(codigo, padrao=""):
    """Nome curto (para filtro) e completo (para leitura) da competicao."""
    curto, completo = NOMES_LIGA.get(codigo, (None, None))
    return curto or padrao or codigo, completo or padrao or codigo


# --------------------------------------------------------------------------
# Arbitros
# --------------------------------------------------------------------------

# Abaixo disso a ficha do arbitro nao e mostrada: dez jogos nao dizem nada
# sobre ninguem.
MIN_JOGOS_ARBITRO = 10

# Quantos erros-padrao de distancia da media da liga um arbitro precisa estar
# para a diferenca merecer ser chamada de diferenca. Dois e o corte usual.
SIGMAS = 2.0


def referee_stats(fixture_rows, minimo=MIN_JOGOS_ARBITRO):
    """
    Ficha de cada arbitro, sempre comparada com o campeonato dele.

    Arbitro nao troca de campeonato, entao a media bruta dele e praticamente
    a media da liga onde trabalha: um italiano vai sempre parecer "de poucos
    gols" ao lado de um alemao. O que diz alguma coisa e a distancia entre o
    arbitro e a propria liga dele - e, mesmo assim, so quando essa distancia
    for maior do que o acaso produziria com aquele numero de jogos.
    """
    por_liga = {}
    por_arbitro = {}

    for f in fixture_rows:
        gc, gf = f.get("home_goals"), f.get("away_goals")
        if gc is None or gf is None:
            continue
        total = gc + gf
        por_liga.setdefault(f["league"], []).append(total)

        nome = f.get("referee")
        if nome:
            por_arbitro.setdefault(nome, []).append((f["league"], gc, gf))

    resumo_liga = {}
    for liga, totais in por_liga.items():
        n = len(totais)
        media = sum(totais) / n
        variancia = sum((t - media) ** 2 for t in totais) / n if n > 1 else 0.0
        resumo_liga[liga] = {
            "media": media,
            "desvio": math.sqrt(variancia),
            "over_2_5": sum(1 for t in totais if t >= 3) / n,
        }

    fichas = {}
    for nome, jogos in por_arbitro.items():
        if len(jogos) < minimo:
            continue

        # A liga onde ele mais apita e a referencia dele.
        contagem = {}
        for liga, _, _ in jogos:
            contagem[liga] = contagem.get(liga, 0) + 1
        liga = max(contagem, key=contagem.get)
        ref = resumo_liga.get(liga, {"media": 0, "desvio": 1, "over_2_5": 0})

        n = len(jogos)
        gols = sum(gc + gf for _, gc, gf in jogos) / n
        diferenca = gols - ref["media"]
        # Com n jogos, a media de qualquer sorteio ja varia isto aqui:
        erro = (ref["desvio"] / math.sqrt(n)) if n else 0.0

        fichas[nome] = {
            "nome": nome,
            "jogos": n,
            "liga": liga,
            "gols_por_jogo": gols,
            "over_2_5": sum(1 for _, gc, gf in jogos if gc + gf >= 3) / n,
            "btts": sum(1 for _, gc, gf in jogos if gc >= 1 and gf >= 1) / n,
            "media_liga": ref["media"],
            "over_2_5_liga": ref["over_2_5"],
            "diferenca": diferenca,
            "erro_padrao": erro,
            # So chamamos de diferenca o que o acaso dificilmente explicaria.
            "fora_do_normal": bool(erro and abs(diferenca) > SIGMAS * erro),
        }

    return fichas


# --------------------------------------------------------------------------
# Conferencia das entradas
# --------------------------------------------------------------------------

# Como saber se cada entrada bateu, dado o placar final e o do intervalo.
# A assinatura e sempre a mesma para o dicionario poder ser percorrido sem
# excecao; quem nao usa o primeiro tempo ignora os dois ultimos argumentos.
def _sem_ht(condicao):
    """Adapta uma condicao de placar final para a assinatura completa."""
    return lambda gc, gf, _gc_ht, _gf_ht: condicao(gc, gf)


def _com_ht(condicao):
    """Condicao que depende do primeiro tempo: sem ele, nao da para dizer."""
    def avaliar(gc, gf, gc_ht, gf_ht):
        if gc_ht is None or gf_ht is None:
            return None
        return condicao(gc_ht + gf_ht, (gc - gc_ht) + (gf - gf_ht))
    return avaliar


VERIFICADORES = {
    "over_0_5": _sem_ht(lambda gc, gf: gc + gf >= 1),
    "over_1_5": _sem_ht(lambda gc, gf: gc + gf >= 2),
    "over_2_5": _sem_ht(lambda gc, gf: gc + gf >= 3),
    "over_3_5": _sem_ht(lambda gc, gf: gc + gf >= 4),
    "over_4_5": _sem_ht(lambda gc, gf: gc + gf >= 5),
    "under_1_5": _sem_ht(lambda gc, gf: gc + gf <= 1),
    "under_2_5": _sem_ht(lambda gc, gf: gc + gf <= 2),
    "under_3_5": _sem_ht(lambda gc, gf: gc + gf <= 3),
    "under_4_5": _sem_ht(lambda gc, gf: gc + gf <= 4),
    "btts": _sem_ht(lambda gc, gf: gc >= 1 and gf >= 1),
    "btts_nao": _sem_ht(lambda gc, gf: gc == 0 or gf == 0),
    "home_scores": _sem_ht(lambda gc, _gf: gc >= 1),
    "away_scores": _sem_ht(lambda _gc, gf: gf >= 1),
    "home_clean_sheet": _sem_ht(lambda _gc, gf: gf == 0),
    "away_clean_sheet": _sem_ht(lambda gc, _gf: gc == 0),
    "home_win": _sem_ht(lambda gc, gf: gc > gf),
    "draw": _sem_ht(lambda gc, gf: gc == gf),
    "away_win": _sem_ht(lambda gc, gf: gc < gf),
    "home_or_draw": _sem_ht(lambda gc, gf: gc >= gf),
    "no_draw": _sem_ht(lambda gc, gf: gc != gf),
    "draw_or_away": _sem_ht(lambda gc, gf: gc <= gf),
    "ht_over_0_5": _com_ht(lambda primeiro, _segundo: primeiro >= 1),
    "ht_over_1_5": _com_ht(lambda primeiro, _segundo: primeiro >= 2),
    "ht_under_0_5": _com_ht(lambda primeiro, _segundo: primeiro == 0),
    "sh_over_0_5": _com_ht(lambda _primeiro, segundo: segundo >= 1),
    "sh_over_1_5": _com_ht(lambda _primeiro, segundo: segundo >= 2),
    "gol_nos_dois_tempos": _com_ht(
        lambda primeiro, segundo: primeiro >= 1 and segundo >= 1
    ),
}

# As combinadas se conferem pela mesma condicao que as gerou.
for _rotulo, _condicao in COMBINADAS:
    VERIFICADORES[_rotulo] = _sem_ht(_condicao)


# --------------------------------------------------------------------------
# Calibracao: o modelo tem mais conviccao do que merece em alguns mercados
# --------------------------------------------------------------------------

# Medido em backtest.py sobre 5.493 jogos do historico, prevendo cada um com
# o que se sabia antes dele. O k e quanto da conviccao do modelo sobrevive:
#
#     p_final = media_da_liga + k * (p_modelo - media_da_liga)
#
# Nos mercados de gols o k ideal ficou perto de 0,4 - ou seja, quase dois
# tercos da diferenca que o modelo apontava era exagero. Ja nos mercados de
# resultado o k ficou em 1, sinal de que ali a conviccao e legitima.
#
# Faz sentido: a DIFERENCA entre os dois ataques (que decide quem ganha) e
# mais estavel do que a SOMA deles (que decide o total de gols).
CALIBRACAO = {
    "over_0_5": 0.45,
    "over_1_5": 0.40,
    "over_2_5": 0.45,
    "over_3_5": 0.45,
    "over_4_5": 0.45,
    "under_1_5": 0.40,
    "under_2_5": 0.45,
    "under_3_5": 0.45,
    "under_4_5": 0.45,
    "btts": 0.35,
    "btts_nao": 0.35,
    "home_scores": 0.95,
    "away_scores": 0.80,
    # Nao levar gol e o adversario nao marcar: herda o k do adversario.
    "home_clean_sheet": 0.80,
    "away_clean_sheet": 0.95,
    # Os tres do 1X2 tem que ficar juntos em k=1 (o comentario acima ja
    # dizia isso, e o README documenta a mesma medicao) - com "draw" num k
    # diferente dos outros dois, a calibracao desloca so o empate e para de
    # devolver uma distribuicao que soma 1. Achado ao vivo: Barca x Getafe
    # saindo 80% + 17% + 5% = 102%, porque o empate cru (baixo, times muito
    # desiguais) era puxado para cima na direcao da media da liga (mais
    # alta) sem tirar nada de home_win/away_win para compensar.
    "home_win": 1.0,
    "draw": 1.0,
    "away_win": 1.0,
    "home_or_draw": 1.0,
    "no_draw": 0.75,
    "draw_or_away": 1.0,
}


def calibrar(chave, prob, base, fator=1.0):
    """
    Encolhe a conviccao do modelo na direcao da media da liga. `fator`
    multiplica o k medido no backtest - e o que a recalibracao automatica
    (modelo.recalibracao) muda quando as previsoes conferidas pedem.
    """
    k = CALIBRACAO.get(chave)
    if k is None or base is None or prob is None:
        return prob
    return min(max(base + k * fator * (prob - base), 0.0), 1.0)


def aplicar_calibracao(probs, base, fatores=None):
    """Versao calibrada de cada mercado que tenha referencia da liga."""
    if not base:
        return probs
    fatores = fatores or {}
    return {
        chave: (
            calibrar(chave, valor, base.get(chave), fatores.get(chave, 1.0))
            if chave in CALIBRACAO and isinstance(valor, float)
            else valor
        )
        for chave, valor in probs.items()
    }
