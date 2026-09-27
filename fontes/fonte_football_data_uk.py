"""
O que o mercado achou de cada jogo.

A football-data.org nos da o placar; ela nao da preco. E preco e a unica coisa
que separa "essa entrada e provavel" de "essa entrada esta mal paga".

Este modulo busca os CSV publicos da football-data.co.uk, que trazem, de
graca e sem autenticacao:

  - odds de abertura e de FECHAMENTO, de varias casas e a media do mercado
  - odds de over/under 2.5
  - escanteios, faltas, cartoes, chutes e chutes a gol
  - arbitro e placar do intervalo

A odd de fechamento e a mais valiosa: e o preco depois que todo o dinheiro
entrou, e o melhor palpite publico que existe sobre a probabilidade real.
Bater a linha de fechamento e o teste que separa quem tem vantagem de quem
teve sorte.

Os arquivos de temporada encerrada sao estaticos e nao mudam mais, entao
ficam em cache local para sempre. A temporada EM ANDAMENTO e diferente: ganha
jogo novo toda rodada, e cache eterno nela deixaria escanteio, cartao, chute
a gol e deep completions cada vez mais desatualizados - mesmo rodando o
schtasks todo dia. Por isso ela e revalidada se o arquivo em disco tiver mais
de `IDADE_MAXIMA_TEMPORADA_ATUAL`.
"""

import collections
import csv
import hashlib
import io
import os
from datetime import datetime, timedelta
from pathlib import Path

import requests

from nucleo import nomes_de_times as nomes
from nucleo import opcoes

CACHE = Path(os.getenv("CACHE_MERCADO", "cache_mercado"))
TEMPO_LIMITE = 30

# Quanto a temporada em andamento vale em cache: um pouco menos que o
# intervalo entre execucoes (opcoes.VALIDADE_DO_CACHE), para cada execucao
# ver os jogos novos.
IDADE_MAXIMA_TEMPORADA_ATUAL = opcoes.VALIDADE_DO_CACHE

# Nome da competicao na nossa base -> arquivo la. As principais tem um CSV
# por temporada; as extras vem num arquivo unico com todas.
LIGAS_PRINCIPAIS = {
    "Premier League": "E0",
    "Championship": "E1",
    "Primera Division": "SP1",
    "Serie A": "I1",
    "Bundesliga": "D1",
    "Ligue 1": "F1",
    "Eredivisie": "N1",
    "Primeira Liga": "P1",
}

LIGAS_EXTRAS = {
    "Campeonato Brasileiro Série A": "BRA",
}

# Ano de inicio da temporada -> codigo do arquivo (2024 -> 2425).
def codigo_temporada(ano):
    return f"{str(ano)[-2:]}{str(ano + 1)[-2:]}"


def _velho(destino, idade_maxima):
    modificado = datetime.fromtimestamp(destino.stat().st_mtime)
    return datetime.now() - modificado > idade_maxima


def _baixar(url, destino, revalidar=False):
    """
    Busca uma vez e guarda - exceto quando `revalidar` pede para conferir de
    novo e o arquivo em disco ja passou da idade maxima. `revalidar=True` e
    para a temporada em andamento; temporada encerrada nunca revalida.
    """
    if destino.exists() and not (
        revalidar and _velho(destino, IDADE_MAXIMA_TEMPORADA_ATUAL)
    ):
        return destino.read_text(encoding="latin-1"), True

    resposta = requests.get(url, timeout=TEMPO_LIMITE)
    resposta.raise_for_status()
    texto = resposta.content.decode("latin-1")

    CACHE.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto, encoding="latin-1")
    return texto, False


def _numero(valor):
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def _inteiro(valor):
    try:
        return int(float(valor))
    except (TypeError, ValueError):
        return None


def _data(texto, formatos=("%d/%m/%Y", "%d/%m/%y")):
    for formato in formatos:
        try:
            return datetime.strptime(texto.strip(), formato).date()
        except (ValueError, AttributeError):
            continue
    return None


def _primeira(linha, *colunas):
    """O primeiro valor presente entre varias colunas equivalentes."""
    for coluna in colunas:
        valor = _numero(linha.get(coluna))
        if valor:
            return valor
    return None


def _normalizar(linha, liga, principal):
    """Uma linha do CSV vira o nosso formato, venha ela de onde vier."""
    if principal:
        casa, fora = linha.get("HomeTeam"), linha.get("AwayTeam")
        gols_casa, gols_fora = _inteiro(linha.get("FTHG")), _inteiro(linha.get("FTAG"))
        ht_casa, ht_fora = _inteiro(linha.get("HTHG")), _inteiro(linha.get("HTAG"))
    else:
        casa, fora = linha.get("Home"), linha.get("Away")
        gols_casa, gols_fora = _inteiro(linha.get("HG")), _inteiro(linha.get("AG"))
        ht_casa = ht_fora = None

    if not casa or not fora or gols_casa is None or gols_fora is None:
        return None

    return {
        "liga": liga,
        "data": _data(linha.get("Date", "")),
        "casa": casa.strip(),
        "fora": fora.strip(),
        "gols_casa": gols_casa,
        "gols_fora": gols_fora,
        "gols_casa_ht": ht_casa,
        "gols_fora_ht": ht_fora,
        # Preferimos a media do mercado no fechamento; depois uma casa
        # especifica; por ultimo a abertura, que e um palpite mais cru.
        "odd_casa": _primeira(linha, "AvgCH", "B365CH", "PSCH", "AvgH", "B365H"),
        "odd_empate": _primeira(linha, "AvgCD", "B365CD", "PSCD", "AvgD", "B365D"),
        "odd_fora": _primeira(linha, "AvgCA", "B365CA", "PSCA", "AvgA", "B365A"),
        "odd_over_2_5": _primeira(
            linha, "AvgC>2.5", "B365C>2.5", "Avg>2.5", "B365>2.5"
        ),
        "odd_under_2_5": _primeira(
            linha, "AvgC<2.5", "B365C<2.5", "Avg<2.5", "B365<2.5"
        ),
        "fechamento": bool(_primeira(linha, "AvgCH", "B365CH", "PSCH")),
        "escanteios_casa": _inteiro(linha.get("HC")),
        "escanteios_fora": _inteiro(linha.get("AC")),
        "faltas_casa": _inteiro(linha.get("HF")),
        "faltas_fora": _inteiro(linha.get("AF")),
        "chutes_casa": _inteiro(linha.get("HS")),
        "chutes_fora": _inteiro(linha.get("AS")),
        "chutes_gol_casa": _inteiro(linha.get("HST")),
        "chutes_gol_fora": _inteiro(linha.get("AST")),
        "amarelos_casa": _inteiro(linha.get("HY")),
        "amarelos_fora": _inteiro(linha.get("AY")),
        "vermelhos_casa": _inteiro(linha.get("HR")),
        "vermelhos_fora": _inteiro(linha.get("AR")),
        "arbitro": (linha.get("Referee") or "").strip() or None,
    }


NOVAS_LIGAS = {
    "B1": ("Campeonato Belga", "Bélgica"),
    "D2": ("Segunda Divisão Alemã", "Alemanha"),
    "E2": ("Terceira Divisão Inglesa", "Inglaterra"),
    "E3": ("Quarta Divisão Inglesa", "Inglaterra"),
    "EC": ("Quinta Divisão Inglesa", "Inglaterra"),
    "F2": ("Segunda Divisão Francesa", "França"),
    "G1": ("Campeonato Grego", "Grécia"),
    "I2": ("Segunda Divisão Italiana", "Itália"),
    "SC0": ("Campeonato Escocês", "Escócia"),
    "SC1": ("Segunda Divisão Escocesa", "Escócia"),
    "SC2": ("Terceira Divisão Escocesa", "Escócia"),
    "SC3": ("Quarta Divisão Escocesa", "Escócia"),
    "SP2": ("Segunda Divisão Espanhola", "Espanha"),
    "T1": ("Campeonato Turco", "Turquia"),
}


def _temporadas_padrao():
    """A atual e as `TEMPORADAS_ANTERIORES` anteriores - mesma regra da
    football-data.org, para as duas fontes andarem juntas ano a ano sem
    precisar editar um numero magico aqui de novo."""
    return tuple(
        opcoes.TEMPORADA_ATUAL - passado
        for passado in range(opcoes.TEMPORADAS_ANTERIORES + 1)
    )


def carregar(temporadas=None):
    """Todos os jogos com preco que conseguirmos, de todas as ligas."""
    temporadas = temporadas or _temporadas_padrao()
    linhas = []

    # As oito que a outra fonte tambem cobre, mais as catorze que so
    # existem aqui: para escanteio e cartao nao faz diferenca de onde o
    # calendario do jogo vem, e as catorze tem as mesmas colunas.
    todas = dict(LIGAS_PRINCIPAIS)
    todas.update({nome: codigo for codigo, (nome, _) in NOVAS_LIGAS.items()})

    for liga, codigo in todas.items():
        for ano in temporadas:
            temporada = codigo_temporada(ano)
            url = f"https://www.football-data.co.uk/mmz4281/{temporada}/{codigo}.csv"
            try:
                texto, _ = _baixar(
                    url, CACHE / f"{codigo}_{temporada}.csv",
                    revalidar=(ano == opcoes.TEMPORADA_ATUAL),
                )
            except requests.RequestException:
                continue
            for bruta in csv.DictReader(io.StringIO(texto)):
                normal = _normalizar(bruta, liga, principal=True)
                if normal and normal["data"]:
                    linhas.append(normal)

    for liga, codigo in LIGAS_EXTRAS.items():
        url = f"https://www.football-data.co.uk/new/{codigo}.csv"
        try:
            # Sem separacao por temporada nesta fonte extra: o mesmo arquivo
            # sempre representa a rodada mais recente, entao revalida sempre.
            texto, _ = _baixar(url, CACHE / f"{codigo}.csv", revalidar=True)
        except requests.RequestException:
            continue
        for bruta in csv.DictReader(io.StringIO(texto)):
            normal = _normalizar(bruta, liga, principal=False)
            if normal and normal["data"] and normal["data"].year in temporadas:
                linhas.append(normal)

    return linhas


URL_PROXIMOS = "https://www.football-data.co.uk/fixtures.csv"

POR_CODIGO = {codigo: liga for liga, codigo in LIGAS_PRINCIPAIS.items()}


def proximos():
    """
    Jogos marcados com o preco que o mercado esta pedindo agora.

    Perto de uma parada de selecao o arquivo pode trazer so a rodada que
    acabou de passar; nesse caso a lista volta vazia e o painel segue sem a
    coluna de mercado, em vez de inventar preco.
    """
    try:
        resposta = requests.get(URL_PROXIMOS, timeout=TEMPO_LIMITE)
        resposta.raise_for_status()
    except requests.RequestException:
        return []

    hoje = datetime.now().date()
    linhas = []

    for bruta in csv.DictReader(io.StringIO(resposta.content.decode("latin-1"))):
        # A primeira coluna vem com marca de ordem de bytes em alguns dias.
        codigo = next(
            (v for k, v in bruta.items() if k.endswith("Div")), None
        )
        liga = POR_CODIGO.get(codigo)
        quando = _data(bruta.get("Date", ""))
        if not liga or not quando or quando < hoje:
            continue

        casa, fora = bruta.get("HomeTeam"), bruta.get("AwayTeam")
        if not casa or not fora:
            continue

        linhas.append({
            "liga": liga,
            "data": quando,
            "hora": (bruta.get("Time") or "").strip() or None,
            "casa": casa.strip(),
            "fora": fora.strip(),
            "arbitro": (bruta.get("Referee") or "").strip() or None,
            # Preferimos a melhor odd disponivel: e a que voce conseguiria
            # de verdade se procurasse.
            "odd_casa": _primeira(bruta, "MaxH", "AvgH", "B365H"),
            "odd_empate": _primeira(bruta, "MaxD", "AvgD", "B365D"),
            "odd_fora": _primeira(bruta, "MaxA", "AvgA", "B365A"),
            "odd_over_2_5": _primeira(bruta, "Max>2.5", "Avg>2.5", "B365>2.5"),
            "odd_under_2_5": _primeira(bruta, "Max<2.5", "Avg<2.5", "B365<2.5"),
        })

    return linhas


# Mercado nosso -> coluna de odd na fonte. So estes tem preco publicado.
ODDS_POR_MERCADO = {
    "home_win": "odd_casa",
    "draw": "odd_empate",
    "away_win": "odd_fora",
    "over_2_5": "odd_over_2_5",
    "under_2_5": "odd_under_2_5",
}


def valor(probabilidade, odd):
    """
    Quanto se ganha, em media, por real apostado.

    Positivo quer dizer que a casa esta pagando mais do que o risco pede -
    segundo o nosso modelo, que ja perdeu para a linha de fechamento no
    teste historico. Trate como pista, nao como certeza.
    """
    if not odd or not probabilidade:
        return None
    return probabilidade * odd - 1


def chances_do_mercado(linha):
    """
    A chance que o preco de fechamento da a cada resultado, sem a margem da
    casa (1/odd de cada um, normalizado para somar 1): {home_win, draw,
    away_win, over_2_5}, ou None sem as tres odds do 1X2. E a regua do
    modelo (modelo.regua), nao conselho de aposta.
    """
    odds = [linha.get("odd_casa"), linha.get("odd_empate"), linha.get("odd_fora")]
    if not all(odds):
        return None
    inversas = [1 / o for o in odds]
    soma = sum(inversas)
    saida = dict(zip(("home_win", "draw", "away_win"),
                     (i / soma for i in inversas), strict=True))
    mais, menos = linha.get("odd_over_2_5"), linha.get("odd_under_2_5")
    if mais and menos:
        saida["over_2_5"] = (1 / mais) / (1 / mais + 1 / menos)
    return saida


def casar_com_previsoes(previsoes, linhas_de_mercado):
    """
    Liga cada jogo previsto ao preco que o mercado esta pedindo.

    O casamento e por competicao, data e nomes dos dois times - e os nomes
    vem de fontes diferentes, entao passam pelo modulo `nomes`. Uma folga de
    um dia cobre jogos que viram a noite em fusos diferentes.
    """
    if not linhas_de_mercado:
        return {}

    por_liga_mercado = collections.defaultdict(set)
    for linha in linhas_de_mercado:
        por_liga_mercado[linha["liga"]].update([linha["casa"], linha["fora"]])

    por_liga_nosso = collections.defaultdict(set)
    for p in previsoes:
        por_liga_nosso[p["league"]].update([p["home"], p["away"]])

    mapas = {
        liga: nomes.mapear(times, por_liga_nosso[liga])[0]
        for liga, times in por_liga_mercado.items()
        if liga in por_liga_nosso
    }

    indice = {}
    for linha in linhas_de_mercado:
        mapa = mapas.get(linha["liga"], {})
        casa, fora = mapa.get(linha["casa"]), mapa.get(linha["fora"])
        if not casa or not fora:
            continue
        for folga in (0, -1, 1):
            indice[(linha["liga"], linha["data"] + timedelta(days=folga),
                    casa, fora)] = linha

    achados = {}
    for p in previsoes:
        quando = datetime.fromisoformat(
            p["utc_date"].replace("Z", "+00:00")
        ).date()
        linha = indice.get((p["league"], quando, p["home"], p["away"]))
        if linha:
            achados[p["fixture_id"]] = linha
    return achados


def anexar_odds(entradas, por_jogo):
    """
    Poe a odd do mercado e o valor esperado em cada entrada que tiver preco.

    Entrada sem preco publicado fica com os campos vazios - a maioria dos
    nossos mercados nao tem odd nesta fonte, e inventar seria pior.
    """
    for entrada in entradas:
        linha = por_jogo.get(entrada["fixture_id"])
        coluna = ODDS_POR_MERCADO.get(entrada.get("chave"))
        odd = linha.get(coluna) if linha and coluna else None
        entrada["odd_mercado"] = odd
        entrada["valor"] = valor(entrada["prob"], odd)
    return entradas


# --------------------------------------------------------------------------
# Campeonatos que so existem nesta fonte
# --------------------------------------------------------------------------
#
# A football-data.org do plano gratuito da treze competicoes. Esta fonte aqui
# publica vinte e duas divisoes europeias, e catorze delas nao estao la -
# segundas divisoes, Belgica, Grecia, Turquia, Escocia inteira.
#
# Para essas catorze nao ha outra fonte, entao a historia E o calendario saem
# daqui. As outras oito continuam vindo da football-data.org, que tem placar
# do intervalo e identificador proprio de time; trazer as mesmas ligas pelos
# dois caminhos so criaria time duplicado.


# Identificadores proprios comecam aqui. Os da football-data.org sao da
# ordem de centenas de milhares, entao este piso mantem os dois mundos
# separados sem chance de um jogo virar outro no banco.
BASE_ID = 900_000_000


def _identificador(*partes):
    """
    Numero estavel para um jogo ou um time, a partir do nome.

    Precisa ser o mesmo em toda execucao - e o que liga a previsao de hoje
    ao resultado de amanha no banco. hash() do Python nao serve: ele muda a
    cada processo.
    """
    digest = hashlib.sha1("|".join(partes).encode("utf-8")).hexdigest()
    return BASE_ID + int(digest[:12], 16) % 90_000_000


def _como_partida(bruta, codigo, encerrada):
    """
    Converte uma linha desta fonte no formato da football-data.org.

    Toda a maquina do projeto - tabela de times, previsao, painel, banco -
    fala esse formato. Traduzir na entrada custa esta funcao; nao traduzir
    custaria um segundo caminho paralelo em cada uma dessas etapas.
    """
    nome, pais = NOVAS_LIGAS[codigo]
    casa = (bruta.get("HomeTeam") or "").strip()
    fora = (bruta.get("AwayTeam") or "").strip()
    data = _data(bruta.get("Date"))
    if not casa or not fora or not data:
        return None

    quando = f"{data.isoformat()}T{(bruta.get('Time') or '00:00').strip()}:00Z"
    arbitro = (bruta.get("Referee") or "").strip()

    partida = {
        "id": _identificador(codigo, data.isoformat(), casa, fora),
        "utcDate": quando,
        "status": "FINISHED" if encerrada else "TIMED",
        "competition": {"name": nome, "code": codigo},
        "area": {"name": pais},
        "homeTeam": {"id": _identificador(codigo, casa), "name": casa},
        "awayTeam": {"id": _identificador(codigo, fora), "name": fora},
        "score": {
            "fullTime": {
                "home": _inteiro(bruta.get("FTHG")),
                "away": _inteiro(bruta.get("FTAG")),
            },
            "halfTime": {
                "home": _inteiro(bruta.get("HTHG")),
                "away": _inteiro(bruta.get("HTAG")),
            },
        },
        # Esta fonte publica o arbitro ANTES do jogo, ao contrario da outra.
        # Fica guardado; o backtest mostrou que usa-lo para prever piora, mas
        # o dado existir e o que permite refazer a conta quando houver mais.
        "referees": [{"type": "REFEREE", "name": arbitro}] if arbitro else [],
    }
    if encerrada and partida["score"]["fullTime"]["home"] is None:
        return None
    return partida


def temporadas_novas(codigo, temporadas=None):
    """Historico de uma divisao que so existe nesta fonte."""
    temporadas = temporadas or _temporadas_padrao()
    partidas = []
    for ano in temporadas:
        temporada = codigo_temporada(ano)
        url = f"https://www.football-data.co.uk/mmz4281/{temporada}/{codigo}.csv"
        try:
            texto, _ = _baixar(
                url, CACHE / f"{codigo}_{temporada}.csv",
                revalidar=(ano == opcoes.TEMPORADA_ATUAL),
            )
        except requests.RequestException:
            continue
        for bruta in csv.DictReader(io.StringIO(texto)):
            partida = _como_partida(bruta, codigo, encerrada=True)
            if partida:
                partidas.append(partida)
    return partidas


def proximos_novos():
    """
    Jogos marcados das divisoes que so existem nesta fonte.

    Sai do mesmo arquivo de proximos jogos das odds, filtrado pelas catorze
    divisoes novas. Fora de temporada o arquivo vem vazio, e ai nao ha jogo
    nenhum para prever nelas - o que e a resposta certa, nao um erro.
    """
    try:
        resposta = requests.get(URL_PROXIMOS, timeout=TEMPO_LIMITE)
        resposta.raise_for_status()
    except requests.RequestException:
        return []
    linhas = csv.DictReader(io.StringIO(resposta.content.decode("latin-1")))

    hoje = datetime.now().date()
    partidas = []
    for bruta in linhas:
        codigo = next(
            (v.strip() for k, v in bruta.items()
             if k and k.strip().lstrip("﻿") == "Div" and v),
            "",
        )
        if codigo not in NOVAS_LIGAS:
            continue
        partida = _como_partida(bruta, codigo, encerrada=False)
        if partida and _data(bruta.get("Date")) >= hoje:
            partidas.append(partida)
    return partidas
