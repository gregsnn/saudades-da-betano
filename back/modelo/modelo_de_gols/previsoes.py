"""
A previsao de cada jogo agendado: os gols esperados (os da media das odds;
sem odds, os de clube ou de outro modelo, como o das selecoes), as chances, a
calibracao, a confianca e o dicionario que vai para o banco e para a tela.
"""

from collections import namedtuple

from modelo import mercado
from modelo.gols.calibracao import (
    aplicar_calibracao,
)
from modelo.gols.combinadas import (
    combined_probabilities,
)
from modelo.gols.incerteza import (
    intervals,
    relative_error,
)
from modelo.gols.nomes import (
    nome_da_liga,
)
from modelo.gols.probabilidades import (
    _num,
    probabilities,
    sample_size,
)
from modelo.gols.tempos import (
    half_time_lambdas,
    half_time_probabilities,
)
from modelo.modelo_de_gols.forca import (
    _com_forca_mle,
    ajustar_forca_entre_ligas,
    ajustar_forcas_mle,
    expected_goals,
)
from modelo.modelo_de_gols.leitura import assess
from modelo.modelo_de_gols.ligas import (
    COMPETICOES_CONTINENTAIS,
    bases_do_jogo,
    league_bases,
    melhor_linha,
)
from modelo.modelo_de_gols.na_liga import (
    ajustar_forcas_dos_chutes,
    gols_na_liga,
    nivel_do_momento,
)
from nucleo import poisson

# Etiqueta gravada junto de cada previsao. Quando o modelo muda, as previsoes
# antigas continuam identificaveis e a comparacao entre versoes fica possivel.
MODEL_VERSION = "poisson-calibrado-v10"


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
    nem fator de liga, que falam de clube.
    """
    base_home, base_away = externo["base"]
    lambda_home, lambda_away = externo["lambdas"]
    return GolsDoJogo(
        _linha_de_modelo_externo(home_name, competicao),
        _linha_de_modelo_externo(away_name, competicao),
        False, base_home, base_away, lambda_home, lambda_away, None, None,
    )


# O que se tira de todos os jogos antes de prever: as forcas de cada liga (dos
# gols e dos chutes a gol), o nivel de gols do momento e o fator entre ligas.
Forcas = namedtuple("Forcas", "gols chutes nivel entre_ligas")


def _gols_de_clube(home_name, away_name, competicao, por_nome, bases, forcas):
    """
    Os gols esperados de um jogo de clubes, ou None se um dos times nao esta
    na base: a forca de cada um (a MLE, quando ha), o ambiente de gols da
    competicao e o fator de liga nos torneios continentais. No jogo de liga
    com amostra, a conta e a de modelo_de_gols.na_liga.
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
    if not misturado and home["league"] == away["league"] and (
            competicao not in COMPETICOES_CONTINENTAIS):
        da_liga = gols_na_liga(
            home_name, away_name, (base_home, base_away), forcas.gols.get(competicao),
            forcas.chutes.get(competicao), forcas.nivel)
        if da_liga:
            return GolsDoJogo(home, away, False, base_home, base_away,
                              da_liga[0], da_liga[1], None, None)
    home_com_mle = _com_forca_mle(home, forcas.gols, "home")
    away_com_mle = _com_forca_mle(away, forcas.gols, "away")
    lambda_home, lambda_away = expected_goals(
        home_com_mle, away_com_mle, base_home, base_away
    )
    # Times de ligas nacionais diferentes num torneio continental: a
    # forca de cada um esta na regua da propria liga, e o fator de liga
    # traz as duas para a mesma regua - so a diferenca muda, a soma de
    # gols esperados fica.
    fator_casa = fator_fora = None
    if (
        forcas.entre_ligas is not None
        and competicao in COMPETICOES_CONTINENTAIS
        and home["league"] != away["league"]
    ):
        ajustado = forcas.entre_ligas.aplicar(
            lambda_home, lambda_away, home["league"], away["league"]
        )
        if ajustado != (lambda_home, lambda_away):
            lambda_home, lambda_away = ajustado
            fator_casa = forcas.entre_ligas.fator(home["league"])
            fator_fora = forcas.entre_ligas.fator(away["league"])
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
    dois tempos, as combinadas e a faixa de incerteza. `fatores_de_calibracao`
    None: sem calibracao (os gols das odds, ver modelo/mercado.py).
    """
    lambda_home, lambda_away = gols.lambda_home, gols.lambda_away
    probs = probabilities(lambda_home, lambda_away)
    if fatores_de_calibracao is not None:
        probs = aplicar_calibracao(probs, baseline, fatores_de_calibracao)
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
        leitura["confidence"] = externo.get("confianca", "media")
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


def _com_o_mercado(gols, do_mercado):
    """
    O jogo com os gols esperados das odds no lugar dos do app, e o que o resto
    do caminho precisa saber de um modelo externo (a duvida e a confianca).
    """
    return gols._replace(
        lambda_home=do_mercado["gols_casa"], lambda_away=do_mercado["gols_fora"],
        misturado=False, fator_casa=None, fator_fora=None,
    ), {
        "erro": (mercado.ERRO_DOS_GOLS, mercado.ERRO_DOS_GOLS),
        "confianca": "alta",
        "texto": (f"média das odds de {do_mercado['casas']} casas"
                  if do_mercado["casas"] > 1 else "odds de 1 casa"),
        "chances": mercado.resultado_do_jogo(
            do_mercado["home_win"], do_mercado["draw"], do_mercado["away_win"]),
    }


def _versao(ajuste_de_calibracao):
    """A versao que marca cada previsao: a do modelo, e a recalibracao se houve."""
    return (
        f"{MODEL_VERSION}+recal-{ajuste_de_calibracao['quando']}"
        if ajuste_de_calibracao.get("quando") else MODEL_VERSION
    )


def _competicao(match):
    return (match.get("competition") or {}).get("name") or ""


def _chances_e_leitura(match, gols, externo, baseline, fatores_de_calibracao):
    """As chances do jogo e a leitura dele (confianca, o que chama atencao)."""
    home, away = gols.home, gols.away
    probs = _probabilidades(
        gols, baseline, fatores_de_calibracao,
        externo["erro"] if externo else relative_error(home, away),
    )
    if externo:
        probs.update(externo.get("chances") or {})
    leitura = _ajustar_confianca(assess(
        probs,
        baseline,
        home,
        away,
        (gols.base_home, gols.base_away),
        match["homeTeam"].get("shortName") or match["homeTeam"]["name"],
        match["awayTeam"].get("shortName") or match["awayTeam"]["name"],
    ), externo, gols)
    return {**probs, **leitura}


def _como_previsao(match, gols, versao, arbitros, chances):
    """O dicionario da previsao de um jogo: o que vai para o banco e a tela."""
    home, away = gols.home, gols.away
    home_name = match["homeTeam"]["name"]
    away_name = match["awayTeam"]["name"]
    competicao = _competicao(match)
    codigo = (match.get("competition") or {}).get("code", "")
    curto, completo = nome_da_liga(codigo, competicao or home["league"])
    arbitro = _arbitro(match)
    return {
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
        # Da pagina do jogo na BSD, quando ha (coleta.da_bsd.
        # anotar_antes_do_jogo). So para mostrar e guardar: o modelo nao
        # usa, porque nao ha historico de desfalques para medir o efeito.
        "desfalques": match.get("desfalques"),
        "escalacao": match.get("escalacao"),
        **chances,
    }


def montar_previsoes(teams, fixtures, baselines=None, arbitros=None,
                     historico=None, games=None,
                     forca_entre_ligas=None, ajuste_de_calibracao=None,
                     lambdas_externos=None, odds=None):
    """
    Uma previsao por jogo agendado cujos dois times estao na base.

    `lambdas_externos`: fixture_id -> gols esperados vindos de outro modelo
    (o de selecoes, pelo Elo - modelo.selecoes), com o nome do modelo. Esses
    jogos pulam a forca de clube e seguem o mesmo caminho dali em diante:
    probabilidades, tempos, combinadas, card, banco.

    `historico`: as estatisticas jogo a jogo (planilhas e BSD), para a forca
    dos chutes a gol.

    `odds`: fixture_id -> a media das odds das casas (banco/odds.py). O jogo
    que tem usa os gols esperados dela (modelo/mercado.py); os do app ficam ao
    lado, em `mercado`, para comparar.
    """
    odds = odds or {}
    lambdas_externos = lambdas_externos or {}
    bases = league_bases(teams)
    baselines = baselines or {}
    arbitros = arbitros or {}
    # O ajuste da recalibracao automatica, se houver: fatores sobre os k do
    # backtest, e a versao que marca cada previsao feita com eles.
    ajuste_de_calibracao = ajuste_de_calibracao or {}
    fatores_de_calibracao = ajuste_de_calibracao.get("fatores") or {}
    versao = _versao(ajuste_de_calibracao)
    # games=None (por exemplo, em teste que nao monta um quadro completo)
    # deixa forcas_mle vazio, e todo mundo segue na razao simples.
    forcas_mle = ajustar_forcas_mle(games, bases) if games is not None else {}

    por_nome: dict[str, list] = {}
    for row in teams.to_dict("records"):
        por_nome.setdefault(row["team"], []).append(row)

    # Quanto vale cada liga, tirado dos jogos continentais. Quem chama pode
    # passar um ja ajustado (os testes fazem isso); sem quadro, fica sem.
    if forca_entre_ligas is None and games is not None:
        forca_entre_ligas = ajustar_forca_entre_ligas(
            games, por_nome, bases, forcas_mle
        )

    forcas = Forcas(
        forcas_mle,
        ajustar_forcas_dos_chutes(historico, {
            liga: set(grupo["team"]) for liga, grupo in teams.groupby("league")
            if liga in forcas_mle}),
        nivel_do_momento(games, {liga: bases[liga] for liga in forcas_mle})
        if forcas_mle else 1.0,
        forca_entre_ligas)

    previsoes, ignorados = [], []
    for match in fixtures:
        home_name = match["homeTeam"]["name"]
        away_name = match["awayTeam"]["name"]
        competicao = _competicao(match)
        externo = lambdas_externos.get(match["id"])
        gols = (_gols_de_modelo_externo(home_name, away_name, competicao, externo)
                if externo else
                _gols_de_clube(home_name, away_name, competicao, por_nome, bases,
                               forcas))
        if gols is None:
            ignorados.append(f"{home_name} x {away_name}")
            continue
        baseline = baselines.get(competicao, baselines.get(gols.home["league"], {}))
        do_mercado = mercado.comparar(odds.get(match["id"]),
                                      (gols.lambda_home, gols.lambda_away))
        if do_mercado:
            gols, externo = _com_o_mercado(gols, do_mercado)
        chances = _chances_e_leitura(match, gols, externo, baseline,
                                     None if do_mercado else fatores_de_calibracao)
        previsoes.append({
            **_como_previsao(match, gols, mercado.VERSAO if do_mercado else versao,
                             arbitros, chances),
            "mercado": do_mercado,
        })

    previsoes.sort(key=lambda p: p["utc_date"])
    return previsoes, ignorados
