"""
De uma lista de jogos para uma linha por time.

E a peca que transforma placar em estatistica: quantos gols cada time faz e
sofre, dentro e fora de casa, no primeiro e no segundo tempo, com jogo
antigo pesando menos. Dessa tabela sai tudo - a planilha, a forca que
alimenta a previsao e os indices que aparecem na tela.

Aqui se usa pandas porque sao dezenas de milhares de linhas e a conta e a
mesma para todas. O resto do projeto trabalha com dicionarios, que sao mais
faceis de ler quando o volume e pequeno.

Duas colunas merecem atencao porque parecem redundantes e nao sao:

  * `gf_per_game` e o gol que saiu mesmo. E o que aparece escrito na tela e
    o que sustenta toda contagem ("marcou em 8 dos 10 jogos").
  * `gf_modelo_per_game` e o que alimenta a forca do time no modelo. Nos
    seis campeonatos com xG, e a mistura meio a meio de gol com xG; nos
    outros, e identico ao de cima.

Separar as duas foi deliberado: misturar xG na coluna que vai para a tela
faria o painel dizer "marca 2,3 gols por jogo" sobre um numero que nao e
gol nenhum.
"""

import pandas as pd

from fontes import fonte_understat as fonte_de_xg
from nucleo import nomes_de_times as nomes
from nucleo import opcoes

# --------------------------------------------------------------------------
# Transformacao
# --------------------------------------------------------------------------


def arbitro_do_jogo(fixture):
    """O arbitro central do jogo. A lista traz tambem bandeiras e o quarto."""
    for pessoa in fixture.get("referees") or []:
        if pessoa.get("type") == "REFEREE":
            return pessoa.get("name")
    return None


def uma_linha_por_time(fixtures):
    """Transforma cada jogo em duas linhas: uma por time, com mando."""
    games = []

    for f in fixtures:
        hg = f["score"]["fullTime"]["home"]
        ag = f["score"]["fullTime"]["away"]
        if hg is None or ag is None:
            continue

        # O placar do intervalo vem junto e permite separar os dois tempos.
        # Quando falta, as colunas ficam vazias e as metricas de tempo
        # simplesmente ignoram o jogo, em vez de contar como 0 a 0.
        intervalo = f["score"].get("halfTime") or {}
        hg_ht, ag_ht = intervalo.get("home"), intervalo.get("away")
        home = f["homeTeam"]
        away = f["awayTeam"]
        common = {
            "fixture_id": f["id"],
            "date": f["utcDate"],
            "total": hg + ag,
            "total_ht": (hg_ht + ag_ht
                         if hg_ht is not None and ag_ht is not None else None),
        }

        games.append({**common, "team_id": home["id"], "team": home["name"],
                      "venue": "Home", "gf": hg, "ga": ag,
                      "gf_ht": hg_ht, "ga_ht": ag_ht})
        games.append({**common, "team_id": away["id"], "team": away["name"],
                      "venue": "Away", "gf": ag, "ga": hg,
                      "gf_ht": ag_ht, "ga_ht": hg_ht})

    return games


COLUNAS_DE_METRICA = [
    "games",
    "games_eff",
    "ht_games",
    "ht_gf_per_game",
    "ht_ga_per_game",
    "ht_total_goals_per_game",
    "over_0_5_ht_pct",
    "over_1_5_ht_pct",
    "gf_share_ht",
    "ga_share_ht",
    "gf_per_game",
    "ga_per_game",
    "total_goals_per_game",
    "scored_pct",
    "conceded_pct",
    "over_1_5_pct",
    "over_2_5_pct",
    "over_3_5_pct",
    "btts_pct",
]


def pesos_de(x):
    """Peso de cada jogo. Sem a coluna, todos valem igual."""
    if "w" in x.columns:
        return x["w"]
    return pd.Series(1.0, index=x.index)


def media_ponderada(values, w):
    """Media ponderada. Aceita serie booleana, que vira proporcao."""
    total = w.sum()
    if not total:
        return float("nan")
    return (values.astype(float) * w).sum() / total


def metricas_do_primeiro_tempo(x):
    """
    O que acontece antes do intervalo.

    So entram os jogos que trazem o placar do primeiro tempo; o resto do
    calculo ignora esses jogos em vez de trata-los como 0 a 0.
    """
    vazio = {
        "ht_games": 0,
        "ht_gf_per_game": float("nan"),
        "ht_ga_per_game": float("nan"),
        "ht_total_goals_per_game": float("nan"),
        "over_0_5_ht_pct": float("nan"),
        "over_1_5_ht_pct": float("nan"),
        "gf_share_ht": float("nan"),
        "ga_share_ht": float("nan"),
    }

    if "gf_ht" not in x.columns:
        return vazio

    com_ht = x[x["gf_ht"].notna() & x["ga_ht"].notna()]
    if com_ht.empty:
        return vazio

    w = pesos_de(com_ht)
    gf_total = (com_ht["gf"] * w).sum()
    ga_total = (com_ht["ga"] * w).sum()

    return {
        "ht_games": len(com_ht),
        "ht_gf_per_game": media_ponderada(com_ht["gf_ht"], w),
        "ht_ga_per_game": media_ponderada(com_ht["ga_ht"], w),
        "ht_total_goals_per_game": media_ponderada(com_ht["total_ht"], w),
        "over_0_5_ht_pct": media_ponderada(com_ht["total_ht"] >= 1, w),
        "over_1_5_ht_pct": media_ponderada(com_ht["total_ht"] >= 2, w),
        # Que fatia dos gols do time sai antes do intervalo. E o numero que
        # diz se ele comeca ligado ou se cresce no segundo tempo.
        "gf_share_ht": (
            (com_ht["gf_ht"] * w).sum() / gf_total if gf_total else float("nan")
        ),
        "ga_share_ht": (
            (com_ht["ga_ht"] * w).sum() / ga_total if ga_total else float("nan")
        ),
    }


def metricas(x):
    if len(x) == 0:
        return {
            k: (0 if k in ("games", "games_eff") else float("nan"))
            for k in COLUNAS_DE_METRICA
        }

    w = pesos_de(x)
    return {
        "games": len(x),
        **metricas_do_primeiro_tempo(x),
        # Quanto a amostra pesa de fato: 20 jogos antigos valem menos que
        # 20 recentes, e e este numero que sustenta a previsao.
        "games_eff": round(float(w.sum()), 2),
        "gf_per_game": media_ponderada(x["gf"], w),
        "ga_per_game": media_ponderada(x["ga"], w),
        # O que alimenta a forca do time no modelo. Igual ao de cima onde
        # nao ha xG; misturado com xG onde ha. Sem a coluna - fonte fora do
        # ar, ou uma chamada que nao passou por misturar_xg_nos_jogos - cai no gol puro,
        # que e o comportamento que o projeto sempre teve.
        "gf_modelo_per_game": media_ponderada(
            x["gf_modelo"] if "gf_modelo" in x.columns else x["gf"], w
        ),
        "ga_modelo_per_game": media_ponderada(
            x["ga_modelo"] if "ga_modelo" in x.columns else x["ga"], w
        ),
        "total_goals_per_game": media_ponderada(x["total"], w),
        "scored_pct": media_ponderada(x["gf"] >= 1, w),
        "conceded_pct": media_ponderada(x["ga"] >= 1, w),
        "over_1_5_pct": media_ponderada(x["total"] >= 2, w),
        "over_2_5_pct": media_ponderada(x["total"] >= 3, w),
        "over_3_5_pct": media_ponderada(x["total"] >= 4, w),
        "btts_pct": media_ponderada((x["gf"] >= 1) & (x["ga"] >= 1), w),
    }


# Quanto do xG entra na mistura com o gol. Medido em 7.390 jogos das seis
# ligas que tem xG, prevendo cada um so com o que se sabia antes dele: o
# otimo fica entre 0,5 e 0,65, achatado, e meio a meio ganha nos cinco
# mercados e nas duas metades do periodo. xG puro (peso 1,0) ganha menos -
# o gol carrega informacao que o xG perde, como qualidade de finalizacao.
PESO_XG = opcoes.PESO_DO_XG


def misturar_xg_nos_jogos(games, partidas=None):
    """
    Mistura xG com gol na coluna que alimenta a forca de cada time.

    O gol e a chance criada mais a sorte de converte-la; o xG e a chance sem
    a sorte. Nenhum dos dois sozinho e o melhor previsor - a media dos dois
    e, e por pouco.

    As colunas originais `gf` e `ga` nao sao tocadas. Elas sustentam tudo que
    e contagem ("marcou em 8 dos 10 jogos") e tudo que aparece escrito na
    tela, e la o numero precisa ser o gol que saiu mesmo. Quem recebe a
    mistura e uma coluna nova, usada so no calculo da forca.

    Sao seis campeonatos com xG, de treze. Os outros seguem com gol puro, e
    a coluna nova simplesmente repete `gf` para eles.

    `partidas` aceita o resultado ja buscado de `fonte_understat.carregar()`
    - quem chama e `ajustes_de_estilo` (deep completions) precisam dos mesmos
    dados, e sem isto cada um buscaria e casaria nome por conta propria.
    Omitido, busca sozinho - mantido para quem so quer chamar esta funcao.
    """
    games["gf_modelo"] = games["gf"].astype(float)
    games["ga_modelo"] = games["ga"].astype(float)

    partidas = fonte_de_xg.carregar() if partidas is None else partidas
    if not partidas:
        return games, 0

    # Os nomes vem de fontes diferentes; o casamento e por competicao.
    por_liga_xg: dict = {}
    for p in partidas:
        por_liga_xg.setdefault(p["liga"], set()).update([p["casa"], p["fora"]])

    traducao = {}
    for liga, times in por_liga_xg.items():
        nossos = set(games.loc[games["league"] == liga, "team"])
        if nossos:
            traducao[liga] = nomes.mapear(times, nossos)[0]

    # Cada partida vira duas entradas, uma por time, que e o formato de
    # `games`: uma linha por time por jogo.
    indice = {}
    for p in partidas:
        mapa = traducao.get(p["liga"])
        if not mapa:
            continue
        casa, fora = mapa.get(p["casa"]), mapa.get(p["fora"])
        if not casa or not fora:
            continue
        indice[(p["data"], casa, "Home")] = (p["xg_casa"], p["xg_fora"])
        indice[(p["data"], fora, "Away")] = (p["xg_fora"], p["xg_casa"])

    datas = pd.to_datetime(games["date"]).dt.date
    chaves = list(zip(datas, games["team"], games["venue"], strict=True))
    achados = [indice.get(c) for c in chaves]

    casados = 0
    for i, achado in enumerate(achados):
        if achado is None:
            continue
        casados += 1
        games.iat[i, games.columns.get_loc("gf_modelo")] = (
            games["gf"].iat[i] * (1 - PESO_XG) + achado[0] * PESO_XG
        )
        games.iat[i, games.columns.get_loc("ga_modelo")] = (
            games["ga"].iat[i] * (1 - PESO_XG) + achado[1] * PESO_XG
        )
    return games, casados


def montar(games):
    """Uma linha por time, com metricas gerais, forma recente e casa/fora."""
    rows = []
    # A temporada nao entra no agrupamento: um time e uma linha so, com as
    # temporadas somadas por peso. Agrupar por temporada devolveria o mesmo
    # time tres vezes.
    group_cols = ["league_id", "league", "country", "team_id", "team"]

    for keys, x in games.groupby(group_cols, dropna=False):
        x = x.sort_values("date")
        row = dict(zip(group_cols, keys, strict=True))
        row["team_id"] = int(row["team_id"])
        row["season"] = int(x["season"].max())
        row.update(metricas(x))

        last5 = x.tail(5)
        row["last5_gf"] = last5["gf"].mean()
        row["last5_ga"] = last5["ga"].mean()
        row["last5_over_2_5_pct"] = (last5["total"] >= 3).mean()

        for venue, prefix in (("Home", "home"), ("Away", "away")):
            sub = x[x["venue"] == venue]
            m = metricas(sub)
            if len(sub) < opcoes.JOGOS_MINIMOS_POR_MANDO:
                # Amostra pequena demais: mantem a contagem, zera o resto.
                m = {
                    k: (m[k] if k in ("games", "games_eff") else float("nan"))
                    for k in m
                }
            for k, v in m.items():
                row[f"{prefix}_{k}"] = v

        rows.append(row)

    return pd.DataFrame(rows)


def acrescentar_forcas(teams, games):
    """
    Forca de ataque/defesa relativa a propria liga, no estilo dos modelos
    de Poisson. 1.00 = media da liga; 1.30 = 30% acima da media.
    Isso e o que permite comparar times de ligas diferentes de forma justa.
    """
    def media_por_liga(subset):
        """Media de gols da liga, com o mesmo peso por idade dos times."""
        w = pesos_de(subset)
        coluna = "gf_modelo" if "gf_modelo" in subset.columns else "gf"
        numerador = (subset[coluna] * w).groupby(subset["league_id"]).sum()
        denominador = w.groupby(subset["league_id"]).sum()
        return numerador / denominador

    league_avg = media_por_liga(games)
    home_avg = media_por_liga(games[games["venue"] == "Home"])
    away_avg = media_por_liga(games[games["venue"] == "Away"])

    base = teams["league_id"].map(league_avg)
    base_home = teams["league_id"].map(home_avg)
    base_away = teams["league_id"].map(away_avg)

    # A forca sai da coluna do modelo, e a base da liga tambem - as duas
    # precisam estar na mesma unidade, senao a razao entre elas fica torta.
    def coluna(nome):
        """A versao com xG quando existe; o gol puro quando nao."""
        misturada = nome.replace("_gf_", "_gf_modelo_").replace(
            "_ga_", "_ga_modelo_"
        )
        if nome.startswith(("gf_", "ga_")):
            misturada = nome.replace("gf_", "gf_modelo_", 1).replace(
                "ga_", "ga_modelo_", 1
            )
        return teams[misturada] if misturada in teams.columns else teams[nome]

    teams["attack_strength"] = coluna("gf_per_game") / base
    teams["defense_strength"] = coluna("ga_per_game") / base

    # Em casa o time marca contra a media de gols de visitante da liga.
    teams["home_attack_strength"] = coluna("home_gf_per_game") / base_home
    teams["home_defense_strength"] = coluna("home_ga_per_game") / base_away
    teams["away_attack_strength"] = coluna("away_gf_per_game") / base_away
    teams["away_defense_strength"] = coluna("away_ga_per_game") / base_home

    teams["league_goals_per_game"] = base * 2
    return teams


def normalizar(s):
    s = s.astype(float)
    lo, hi = s.min(), s.max()
    if pd.isna(lo) or pd.isna(hi) or hi == lo:
        return pd.Series(50.0, index=s.index)
    return 100 * (s - lo) / (hi - lo)


def normalizar_dentro_da_liga(df, col):
    """Normaliza dentro de cada liga, nao no conjunto todo."""
    return df.groupby("league_id")[col].transform(normalizar)


def acrescentar_notas(df):
    """
    Scores normalizados por liga (0 a 100), comparaveis dentro da mesma liga.
    attack_score e vulnerability_score nao compartilham mais componentes,
    entao um time caotico nao lidera as duas listas ao mesmo tempo.
    """
    if df.empty:
        return df

    def m(col):
        return normalizar_dentro_da_liga(df, col)

    df["attack_score"] = (
        0.50 * m("gf_per_game")
        + 0.30 * m("last5_gf")
        + 0.20 * m("scored_pct")
    )

    df["vulnerability_score"] = (
        0.50 * m("ga_per_game")
        + 0.30 * m("last5_ga")
        + 0.20 * m("conceded_pct")
    )

    # Aqui os mercados de over/BTTS fazem sentido: o objetivo e justamente
    # medir o ambiente de gols dos jogos do time.
    df["goal_environment_score"] = (
        0.30 * m("total_goals_per_game")
        + 0.15 * m("over_1_5_pct")
        + 0.25 * m("over_2_5_pct")
        + 0.15 * m("over_3_5_pct")
        + 0.15 * m("btts_pct")
    )

    return df
