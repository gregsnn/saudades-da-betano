"""
A terceira fonte: FotMob, para as ligas que as outras duas nao cobrem.

A football-data.org gratuita tem 13 competicoes; as planilhas da
football-data.co.uk, mais 14 divisoes europeias. Serie B, Serie C, MLS e
quase todo o resto do mundo nao estao em nenhuma das duas. O FotMob tem,
com calendario, placar e temporadas antigas, e responde ao Python sem chave.

A ressalva que importa: a API do FotMob **nao e oficial**. E a que o proprio
site usa, sem documentacao e sem promessa - pode mudar de formato ou passar
a bloquear sem aviso. Por isso ela e opcional em tudo: as ligas vem de um
arquivo (config/ligas_fotmob.txt) que pode ficar vazio; qualquer erro aqui vira
aviso, nunca queda do pipeline; e as temporadas encerradas ficam em cache,
para que um bloqueio futuro nao apague o historico ja baixado. E educada:
um segundo entre uma requisicao e outra, e poucas por dia (uma por liga,
mais as temporadas antigas na primeira vez).

Como a segunda fonte, tudo e traduzido na entrada para o formato da
football-data.org. Daqui para baixo, nada no projeto sabe que o FotMob
existe.
"""

import json
import re
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import requests

from nucleo import opcoes

ENDERECO = "https://www.fotmob.com/api/data"

# Os ids do FotMob viram ids do projeto somando isto: nao colidem com os da
# football-data.org (centenas de milhares) nem com os sinteticos da
# segunda fonte (a partir de 900 milhoes).
BASE_ID = 3_000_000_000

# Pausa entre duas requisicoes. A API nao e nossa; nao custa ser educado.
PAUSA = 1.0

# A temporada corrente e baixada de novo depois disto; as encerradas, nunca.
IDADE_MAXIMA_TEMPORADA_ATUAL = opcoes.VALIDADE_DO_CACHE

sessao = requests.Session()
sessao.headers["User-Agent"] = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) futebol-gols/1.0"
)
_ultima = 0.0


class ErroDoFotmob(RuntimeError):
    """Qualquer falha desta fonte. Quem chama transforma em aviso."""


URL_DO_ESCUDO = "https://images.fotmob.com/image_resources/logo/teamlogo/{}.png"


def escudo(id_do_time_no_fotmob):
    """O escudo de um time ou selecao do FotMob, pelo id dele la."""
    return URL_DO_ESCUDO.format(int(id_do_time_no_fotmob))


def id_do_projeto(id_fotmob):
    return BASE_ID + int(id_fotmob)


def e_do_fotmob(fixture_id):
    return int(fixture_id) >= BASE_ID


def _buscar(caminho, filtros=None):
    global _ultima
    espera = PAUSA - (time.monotonic() - _ultima)
    if espera > 0:
        time.sleep(espera)
    try:
        resposta = sessao.get(ENDERECO + caminho, params=filtros or {}, timeout=30)
    except requests.RequestException as erro:
        raise ErroDoFotmob(f"sem resposta do FotMob: {erro}") from erro
    finally:
        _ultima = time.monotonic()
    if resposta.status_code != 200:
        raise ErroDoFotmob(f"FotMob respondeu {resposta.status_code} em {caminho}")
    try:
        return resposta.json()
    except ValueError as erro:
        raise ErroDoFotmob(
            f"FotMob devolveu algo que nao e JSON em {caminho}"
        ) from erro


# --------------------------------------------------------------------------
# Quais ligas
# --------------------------------------------------------------------------


def _linhas_do_arquivo(caminho):
    """(prefixo, id, nome) de cada linha: prefixo "" (liga), "S" ou "C"."""
    caminho = Path(caminho or opcoes.ARQUIVO_LIGAS_FOTMOB)
    if not caminho.exists():
        return []
    saida = []
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.split("#", 1)[0].strip()
        if not linha:
            continue
        codigo, _, nome = linha.partition(" ")
        prefixo = codigo[:1].upper() if codigo[:1].isalpha() else ""
        numero = codigo[len(prefixo):]
        if numero.isdigit() and prefixo in ("", "S", "C"):
            saida.append((prefixo, int(numero), nome.strip() or f"FotMob {numero}"))
    return saida


def _ler_arquivo(caminho, de_selecoes):
    prefixos = ("S",) if de_selecoes else ("", "C")
    return [
        (numero, nome) for prefixo, numero, nome in _linhas_do_arquivo(caminho)
        if prefixo in prefixos
    ]


def ids_de_copas(caminho=None):
    """
    As competicoes de clube com C na frente do id (`C73  Europa League`):
    as que juntam times de ligas diferentes. Os nomes dos times delas sao
    traduzidos para os das nossas ligas (fontes.pares_fotmob), para cada
    time achar a linha da liga nacional dele.
    """
    return {n for prefixo, n, _ in _linhas_do_arquivo(caminho) if prefixo == "C"}


def ler_ligas_escolhidas(caminho=None):
    """
    [(id, nome)] das ligas de clube do arquivo. Formato: `ID  Nome da liga`,
    uma por linha; # comenta. Sem arquivo, nenhuma liga - a fonte fica
    desligada.
    """
    return _ler_arquivo(caminho, de_selecoes=False)


def ler_competicoes_de_selecoes(caminho=None):
    """
    [(id, nome)] das competicoes de selecao do mesmo arquivo: as linhas com
    S na frente do id (`S114  Amistosos`). Os gols esperados delas vem do
    Elo (modelo.selecoes), nao da forca de clube.
    """
    return _ler_arquivo(caminho, de_selecoes=True)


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
    dados = _enxugar(_buscar("/leagues", filtros))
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


# --------------------------------------------------------------------------
# Traducao para o formato da football-data.org
# --------------------------------------------------------------------------


def _instante(texto):
    """'2026-09-26T19:30:00.000Z' ou '...Z' -> o formato das outras fontes."""
    quando = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    return quando.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _placar(bruta):
    """Os gols, do scoreStr ('2 - 1') ou dos campos de cada time."""
    casa = (bruta.get("home") or {}).get("score")
    fora = (bruta.get("away") or {}).get("score")
    if casa is not None and fora is not None:
        return int(casa), int(fora)
    texto = (bruta.get("status") or {}).get("scoreStr") or ""
    partes = [p.strip() for p in texto.split("-")]
    if len(partes) == 2 and all(p.isdigit() for p in partes):
        return int(partes[0]), int(partes[1])
    return None, None


def _status(bruta):
    """Os status da football-data.org, a partir dos booleanos do FotMob."""
    status = bruta.get("status") or {}
    motivo = ((status.get("reason") or {}).get("short") or "").upper()
    if status.get("cancelled"):
        return "POSTPONED" if "PP" in motivo or "POST" in motivo else "CANCELLED"
    if status.get("finished") or status.get("awarded"):
        return "FINISHED"
    if status.get("started"):
        # O intervalo vem no relogio ao vivo (liveTime.short = "HT",
        # "Half-Time"); o `reason` fica como segunda via. Sem ler o liveTime,
        # o intervalo passava por primeiro tempo e o relogio seguia ate 45+15.
        relogio = ((status.get("liveTime") or {}).get("short") or "").upper()
        return "PAUSED" if "HT" in (relogio, motivo) else "IN_PLAY"
    return "TIMED"


def _minuto(bruta):
    """
    (minuto, acrescimo) do relogio ao vivo do FotMob ('34'', '45+2''), ou
    (None, None). E o que o acompanhamento ao vivo prefere ao proprio relogio.
    """
    relogio = (bruta.get("status") or {}).get("liveTime") or {}
    # O texto vem com marcas invisiveis de direcao (U+200E) em volta do "96’":
    # so os numeros interessam. Sem isto o minuto nao era lido, o relogio
    # proprio assumia e parava em 90+10.
    achado = re.search(r"(\d+)\s*(?:\+\s*(\d+))?", relogio.get("short") or "")
    if not achado:
        return None, None
    base = int(achado.group(1))
    extra = int(achado.group(2)) if achado.group(2) else None
    # Nos acrescimos o FotMob as vezes escreve 96 em vez de 90+6: com o fim
    # do tempo em maxTime (45 ou 90), vira 90 mais 6.
    limite = relogio.get("maxTime")
    if extra is None and isinstance(limite, int) and base > limite:
        base, extra = limite, base - limite
    return base, extra


def como_partida(bruta, codigo, nome, pais):
    """Uma partida do FotMob no formato da football-data.org."""
    casa, fora = bruta.get("home") or {}, bruta.get("away") or {}
    quando = (bruta.get("status") or {}).get("utcTime")
    if not quando or not casa.get("name") or not fora.get("name"):
        return None
    gols_casa, gols_fora = _placar(bruta)
    status = _status(bruta)
    if status == "FINISHED" and gols_casa is None:
        return None
    rodada = str(bruta.get("round") or "")
    partida = {
        "id": id_do_projeto(bruta["id"]),
        "utcDate": _instante(quando),
        "status": status,
        "matchday": int(rodada) if rodada.isdigit() else None,
        "competition": {"name": nome, "code": codigo},
        "area": {"name": pais},
        "homeTeam": {"id": id_do_projeto(casa.get("id") or 0), "name": casa["name"],
                     "shortName": casa.get("shortName") or casa["name"],
                     "crest": escudo(casa["id"]) if casa.get("id") else ""},
        "awayTeam": {"id": id_do_projeto(fora.get("id") or 0), "name": fora["name"],
                     "shortName": fora.get("shortName") or fora["name"],
                     "crest": escudo(fora["id"]) if fora.get("id") else ""},
        "score": {
            "fullTime": {"home": gols_casa, "away": gols_fora},
            # A lista da temporada nao traz o placar do intervalo; as
            # metricas de tempo simplesmente ignoram estes jogos.
            "halfTime": {"home": None, "away": None},
        },
        "referees": [],
    }
    minuto, acrescimo = _minuto(bruta)
    if minuto is not None:
        partida["minute"] = minuto
        partida["injuryTime"] = acrescimo
    return partida


def partidas(dados, codigo, nome):
    """Todas as partidas de uma temporada, ja traduzidas."""
    pais = (dados.get("details") or {}).get("country") or ""
    brutas = ((dados.get("fixtures") or {}).get("allMatches")) or []
    return [p for p in (como_partida(b, codigo, nome, pais) for b in brutas) if p]


def codigo(liga, de_selecoes=False):
    """O codigo da liga dentro do projeto, no lugar do PL/BSA das outras."""
    return f"FMS{liga}" if de_selecoes else f"FM{liga}"

# O amistoso de selecoes no FotMob: tem termo proprio no modelo de Elo.
AMISTOSOS_DE_SELECOES = 114


# --------------------------------------------------------------------------
# Ao vivo
# --------------------------------------------------------------------------


def jogos_do_dia(dia, ligas, selecoes=()):
    """
    As partidas de um dia (data UTC) das ligas escolhidas, traduzidas - com
    minuto e status ao vivo. E o que o acompanhar.py le para as ligas desta
    fonte, que a football-data.org nao conhece.
    """
    dados = _buscar("/matches", {"date": dia.strftime("%Y%m%d")})
    nomes = dict(ligas)
    de_selecoes = dict(selecoes)
    saida = []
    for bloco in dados.get("leagues") or []:
        liga = bloco.get("primaryId")
        if liga in nomes:
            nome, cod = nomes[liga], codigo(liga)
        elif liga in de_selecoes:
            nome, cod = de_selecoes[liga], codigo(liga, de_selecoes=True)
        else:
            continue
        for bruta in bloco.get("matches") or []:
            partida = como_partida(bruta, cod, nome, bloco.get("ccode") or "")
            if partida:
                saida.append(partida)
    return saida


def jogos_de_agora(agora, ligas, selecoes=()):
    """
    As partidas do dia de `agora` - e, de madrugada em UTC (antes das 6h), as
    do dia anterior tambem: jogo da noite no Brasil ja e o dia seguinte em
    UTC, e continua rolando depois da virada.
    """
    dias = {agora.date()}
    if agora.hour < 6:
        dias.add(agora.date() - timedelta(days=1))
    partidas = []
    for dia in sorted(dias):
        partidas += jogos_do_dia(dia, ligas, selecoes)
    return partidas


# --------------------------------------------------------------------------
# O detalhe de um jogo encerrado: intervalo, cartoes, escanteios, arbitro
# --------------------------------------------------------------------------
#
# A lista da temporada so traz o placar final. A pagina de cada jogo traz o
# resto - e dela sai o placar do intervalo (sem ele, os mercados de 1o e 2o
# tempo nao se conferem) e os cartoes de cada time por tempo. Uma requisicao
# por jogo, entao so e buscada para jogo encerrado, e fica em cache para
# sempre: e so um resumo pequeno, nao a pagina inteira.


def _por_time(pares):
    """[casa, fora] de uma estatistica do FotMob, ou None."""
    if isinstance(pares, list) and len(pares) == 2:
        try:
            return [int(pares[0]), int(pares[1])]
        except (TypeError, ValueError):
            return None
    return None


def _por_time_decimal(pares):
    """[casa, fora] de uma estatistica decimal (xG: "1.34"), ou None."""
    if isinstance(pares, list) and len(pares) == 2:
        try:
            return [round(float(pares[0]), 2), round(float(pares[1]), 2)]
        except (TypeError, ValueError):
            return None
    return None


def resumir_detalhes(dados):
    """O que interessa da pagina de um jogo, num dict pequeno."""
    fatos = (dados.get("content") or {}).get("matchFacts") or {}
    eventos = (fatos.get("events") or {}).get("events") or []

    intervalo = None
    cartoes = {lado: {"amarelos": 0, "vermelhos": 0, "amarelos_1t": 0,
                      "vermelhos_1t": 0} for lado in ("casa", "fora")}
    for evento in eventos:
        tipo = evento.get("type")
        if tipo == "Half" and evento.get("halfStrShort") == "HT":
            intervalo = [evento.get("homeScore"), evento.get("awayScore")]
        elif tipo == "Card" and evento.get("isHome") is not None:
            lado = cartoes["casa" if evento["isHome"] else "fora"]
            cor = (evento.get("card") or "").lower()
            # Segundo amarelo conta como vermelho, como nas casas e nas
            # planilhas da segunda fonte.
            chave = "vermelhos" if "red" in cor else "amarelos"
            lado[chave] += 1
            # Acrescimo do 1o tempo vem como minuto 45 (mais overloadTime).
            if (evento.get("time") or 0) <= 45:
                lado[f"{chave}_1t"] += 1
    if intervalo and any(g is None for g in intervalo):
        intervalo = None

    estatisticas = {}
    periodos = (((dados.get("content") or {}).get("stats") or {}).get("Periods")
                or {}).get("All") or {}
    for grupo in periodos.get("stats") or []:
        for item in grupo.get("stats") or []:
            estatisticas.setdefault(item.get("key") or item.get("title"),
                                    item.get("stats"))

    info = fatos.get("infoBox") or {}
    arbitro = (info.get("Referee") or {}).get("text")
    estadio = info.get("Stadium") or {}
    return {
        "intervalo": intervalo,
        "cartoes": cartoes,
        "escanteios": _por_time(estatisticas.get("corners")
                                or estatisticas.get("Corners")),
        "chutes_no_gol": _por_time(estatisticas.get("ShotsOnTarget")
                                   or estatisticas.get("Shots on target")),
        "defesas": _por_time(estatisticas.get("keeper_saves")
                             or estatisticas.get("Keeper saves")),
        # Gols esperados: o FotMob tem no Brasileirao A e B, Argentino,
        # Colombiano, copas europeias e ligas europeias - onde o Understat
        # nao chega. None onde a liga nao tem.
        "xg": _por_time_decimal(estatisticas.get("expected_goals")),
        "arbitro": arbitro,
        "estadio": {"nome": estadio.get("name"), "pais": estadio.get("country")},
        # Para rever o jogo depois (o modal da tela): os mesmos lances e
        # numeros da aba Ao vivo, e a escalacao que entrou em campo. Os
        # resumos guardados antes de 27/09/2026 nao tem.
        **resumir_ao_vivo(dados),
        "escalacao": resumir_antes_do_jogo(dados)["escalacao"],
        "versao": VERSAO_DO_RESUMO,
    }


def detalhes(id_fotmob, refazer=False):
    """
    O resumo de um jogo encerrado, do cache ou da rede. `refazer` ignora o
    cache: para resumos antigos, de antes de um campo novo (o xG).
    """
    arquivo = Path(opcoes.CACHE_DO_FOTMOB) / "detalhes" / f"{int(id_fotmob)}.json"
    if arquivo.exists() and not refazer:
        return json.loads(arquivo.read_text(encoding="utf-8"))
    dados = _buscar("/matchDetails", {"matchId": int(id_fotmob)})
    resumo = resumir_detalhes(dados)
    # Buscado de novo um jogo que a reserva (Flashscore) tinha completado: os
    # numeros de la continuam, o FotMob segue sem eles.
    if arquivo.exists() and resumo.get("escanteios") is None:
        velho = json.loads(arquivo.read_text(encoding="utf-8"))
        if velho.get("flashscore"):
            for chave in ("escanteios", "chutes_no_gol", "defesas", "xg", "flashscore"):
                if velho.get(chave) is not None:
                    resumo[chave] = velho[chave]
            resumo["estatisticas"] = {**(velho.get("estatisticas") or {}),
                                      **(resumo.get("estatisticas") or {})}
    status = ((dados.get("header") or {}).get("status") or {})
    if status.get("finished"):
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(json.dumps(resumo, ensure_ascii=False), encoding="utf-8")
    return resumo


def guardar_resumo(id_fotmob, resumo):
    """Regrava o resumo de um jogo no cache (completado por outra fonte)."""
    arquivo = Path(opcoes.CACHE_DO_FOTMOB) / "detalhes" / f"{int(id_fotmob)}.json"
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(resumo, ensure_ascii=False), encoding="utf-8")


def detalhes_em_cache(id_fotmob):
    """O resumo do jogo se ja estiver no cache, sem ir a rede; senao None."""
    arquivo = Path(opcoes.CACHE_DO_FOTMOB) / "detalhes" / f"{int(id_fotmob)}.json"
    if not arquivo.exists():
        return None
    return json.loads(arquivo.read_text(encoding="utf-8"))


def linha_de_mercado(resultado, resumo):
    """
    Um jogo encerrado com o detalhe dele, no formato das linhas da segunda
    fonte (fonte_football_data_uk): e o que o modelo de escanteios e
    cartoes consome. Assim a Serie B entra nele sem ele saber de onde veio.
    """
    cartoes = resumo.get("cartoes") or {}
    escanteios = resumo.get("escanteios") or [None, None]
    chutes = resumo.get("chutes_no_gol") or [None, None]
    defesas = resumo.get("defesas") or [None, None]
    # Chutes e faltas so nos resumos da versao 2 (desde 27/09/2026).
    numeros = resumo.get("estatisticas") or {}
    todos_os_chutes = numeros.get("chutes") or [None, None]
    faltas = numeros.get("faltas") or [None, None]
    casa, fora = cartoes.get("casa") or {}, cartoes.get("fora") or {}
    return {
        "liga": resultado["league"],
        "data": datetime.fromisoformat(
            str(resultado["date"]).replace("Z", "+00:00")
        ).date(),
        "casa": resultado["home"],
        "fora": resultado["away"],
        "gols_casa": resultado["home_goals"],
        "gols_fora": resultado["away_goals"],
        "escanteios_casa": escanteios[0],
        "escanteios_fora": escanteios[1],
        "chutes_gol_casa": chutes[0],
        "chutes_gol_fora": chutes[1],
        "defesas_casa": defesas[0],
        "defesas_fora": defesas[1],
        "chutes_casa": todos_os_chutes[0],
        "chutes_fora": todos_os_chutes[1],
        "faltas_casa": faltas[0],
        "faltas_fora": faltas[1],
        "amarelos_casa": casa.get("amarelos"),
        "amarelos_fora": fora.get("amarelos"),
        "vermelhos_casa": casa.get("vermelhos"),
        "vermelhos_fora": fora.get("vermelhos"),
        "arbitro": resumo.get("arbitro"),
    }


# --------------------------------------------------------------------------
# O que se sabe de um jogo que ainda vai acontecer: arbitro, estadio,
# desfalques e escalacao
# --------------------------------------------------------------------------

# O arbitro pode mudar ate a vespera; o estadio, nao. Seis horas: com o
# pipeline de 2 em 2 horas, cada jogo e conferido de novo a cada tres
# execucoes - o bastante para pegar troca de arbitro e desfalque novo sem
# repetir a mesma pagina doze vezes por dia.
VALIDADE_DO_PROXIMO = timedelta(hours=6)

# Perto do jogo a escalacao confirmada sai (cerca de uma hora antes): a
# pagina e lida de novo a cada execucao.
PERTO_DO_JOGO = timedelta(hours=3)
VALIDADE_PERTO_DO_JOGO = timedelta(minutes=50)

# Como o FotMob chama a escalacao que tem. "standard" com titulares e a
# oficial; sem titulares, ainda nao ha nenhuma.
TIPOS_DE_ESCALACAO = {
    "predicted": "provavel",
    "lastStarting11": "ultima",
    "standard": "confirmada",
}

MOTIVOS_DO_DESFALQUE = {"injury": "lesao", "suspension": "suspensao"}

_MESES = {
    "January": "janeiro", "February": "fevereiro", "March": "março",
    "April": "abril", "May": "maio", "June": "junho", "July": "julho",
    "August": "agosto", "September": "setembro", "October": "outubro",
    "November": "novembro", "December": "dezembro",
}
_QUANDO_NO_MES = {"Early": "início de", "Mid": "meados de", "Late": "fim de"}


# As frases prontas que o FotMob usa, antes da troca palavra a palavra.
_FRASES_DE_VOLTA = [
    ("Doubtful", "dúvida"), ("Unknown", "sem previsão"),
    ("Out for the season", "fora da temporada"),
    ("Out for season", "fora da temporada"),
    ("A few days", "alguns dias"), ("A few weeks", "algumas semanas"),
    ("A few months", "alguns meses"), ("About", "cerca de"),
]
_UNIDADES = {"day": "dia", "days": "dias", "week": "semana", "weeks": "semanas",
             "month": "mês", "months": "meses"}


def _previsao_de_volta(texto):
    """'Early October 2026' -> 'início de outubro 2026'; 'Doubtful' -> 'dúvida'."""
    if not texto:
        return None
    for ingles, portugues in _FRASES_DE_VOLTA:
        texto = texto.replace(ingles, portugues)
    palavras = [
        _QUANDO_NO_MES.get(p) or _MESES.get(p) or _UNIDADES.get(p) or p
        for p in texto.split()
    ]
    return " ".join(palavras)


def resumir_antes_do_jogo(dados):
    """
    Da pagina de um jogo que ainda nao comecou: arbitro, pais do estadio,
    desfalques e escalacao de cada lado.

    O FotMob so mostra os desfalques ANTES do jogo - depois do apito a
    lista some da pagina. Por isso o pipeline guarda o que viu
    (banco.gravar_antes_do_jogo): e o unico jeito de um dia medir o efeito
    de um desfalque no placar.
    """
    conteudo = dados.get("content") or {}
    info = (conteudo.get("matchFacts") or {}).get("infoBox") or {}
    escalacao = conteudo.get("lineup") or {}
    tipo = TIPOS_DE_ESCALACAO.get(escalacao.get("lineupType"))

    desfalques, times = {}, {}
    for lado, chave in (("casa", "homeTeam"), ("fora", "awayTeam")):
        time = escalacao.get(chave) or {}
        desfalques[lado] = [
            {
                "jogador": j.get("name") or "",
                "motivo": MOTIVOS_DO_DESFALQUE.get(
                    (j.get("unavailability") or {}).get("type"), "outro"
                ),
                "volta": _previsao_de_volta(
                    (j.get("unavailability") or {}).get("expectedReturn")
                ),
            }
            for j in time.get("unavailable") or []
        ]
        titulares = [j.get("name") or "" for j in time.get("starters") or []]
        if titulares:
            times[lado] = {"formacao": time.get("formation"), "titulares": titulares}

    return {
        "arbitro": (info.get("Referee") or {}).get("text"),
        "pais_do_estadio": (info.get("Stadium") or {}).get("country"),
        "desfalques": desfalques,
        "escalacao": (
            {"tipo": tipo, **times} if tipo and len(times) == 2 else None
        ),
    }


def proximo_jogo(id_fotmob, inicio=None):
    """
    O resumo de `resumir_antes_do_jogo` de um jogo que ainda nao comecou,
    da pagina dele. Uma requisicao, e em cache por algumas horas (menos
    perto do inicio, `inicio` em ISO, para pegar a escalacao confirmada).
    """
    validade = VALIDADE_DO_PROXIMO
    if inicio:
        comeca = datetime.fromisoformat(inicio.replace("Z", "+00:00"))
        if comeca - datetime.now(UTC) < PERTO_DO_JOGO:
            validade = VALIDADE_PERTO_DO_JOGO
    arquivo = Path(opcoes.CACHE_DO_FOTMOB) / "proximos" / f"{int(id_fotmob)}.json"
    if arquivo.exists():
        idade = datetime.now() - datetime.fromtimestamp(arquivo.stat().st_mtime)
        guardado = json.loads(arquivo.read_text(encoding="utf-8"))
        # Os guardados antes de 27/09/2026 nao tem desfalques: busca de novo.
        if idade < validade and "desfalques" in guardado:
            return guardado
    resumo = resumir_antes_do_jogo(
        _buscar("/matchDetails", {"matchId": int(id_fotmob)})
    )
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(resumo, ensure_ascii=False), encoding="utf-8")
    return resumo


# --------------------------------------------------------------------------
# O jogo ao vivo: lances e estatisticas, da pagina do jogo
# --------------------------------------------------------------------------
#
# A mesma pagina dos detalhes (/matchDetails), lida com o jogo rolando: traz
# cada gol e cartao com o minuto e o jogador, e as estatisticas do momento -
# escanteios, cartoes, chutes, posse. E o que deixa a aba Ao vivo mostrar a
# linha do tempo inteira, mesmo a parte em que ninguem estava olhando.

_CARTOES = {"yellow": "amarelo", "red": "vermelho", "yellowred": "vermelho"}

# (chave no FotMob, nome aqui, decimal?)
_ESTATISTICAS_AO_VIVO = (
    ("corners", "escanteios", False),
    ("yellow_cards", "amarelos", False),
    ("red_cards", "vermelhos", False),
    ("total_shots", "chutes", False),
    ("ShotsOnTarget", "chutes_no_gol", False),
    ("big_chance", "grandes_chances", False),
    ("BallPossesion", "posse", False),
    ("expected_goals", "xg", True),
    ("fouls", "faltas", False),
    ("Offsides", "impedimentos", False),
    ("keeper_saves", "defesas", False),
)

# A versao do resumo de jogo encerrado: sobe quando entra campo novo, e o
# pipeline busca de novo os jogos recentes guardados com versao velha.
# 2 (27/09/2026): faltas, impedimentos, defesas e os numeros de cada tempo.
VERSAO_DO_RESUMO = 2


def _minuto_do_lance(evento):
    base = evento.get("time")
    extra = evento.get("overloadTime")
    if base is None:
        return None, ""
    return base + (extra or 0) / 100, f"{base}+{extra}'" if extra else f"{base}'"


def _placar_oficial(dados):
    texto = (((dados.get("header") or {}).get("status") or {}).get("scoreStr") or "")
    partes = [p.strip() for p in texto.split("-")]
    if len(partes) == 2 and all(p.isdigit() for p in partes):
        return int(partes[0]), int(partes[1])
    return None


# O que o FotMob poe no lugar do nome quando nao sabe quem fez (comum nas
# selecoes pequenas: Ilhas Cook, Vanuatu...). Nao e preenchido depois.
_SEM_NOME = re.compile(r"^\W*(tbd|unknown|n/?a)?\W*$", re.IGNORECASE)


def _nome_do_jogador(evento):
    """O primeiro nome de verdade entre os campos do evento; senao ""."""
    for nome in (evento.get("nameStr"), (evento.get("player") or {}).get("name"),
                 evento.get("fullName")):
        if nome and not _SEM_NOME.match(nome.strip()):
            return nome.strip()
    return ""


def _montar_lances(brutos, inverter_contra):
    """Os lances em ordem, com o placar depois de cada um. `lado` e sempre o
    lado que ganhou o gol (ou que levou o cartao)."""
    placar = [0, 0]
    lances = []
    for e in brutos:
        lado = "casa" if e.get("isHome") else "fora"
        _, minuto = _minuto_do_lance(e)
        if e["type"] == "Goal":
            if e.get("ownGoal") and inverter_contra:
                lado = "fora" if lado == "casa" else "casa"
            placar[0 if lado == "casa" else 1] += 1
            tipo = "gol_contra" if e.get("ownGoal") else "gol"
        else:
            cartao = (e.get("card") or "").lower().replace(" ", "")
            tipo = _CARTOES.get(cartao, "amarelo")
        lances.append({
            "tipo": tipo, "lado": lado, "minuto": minuto,
            "jogador": _nome_do_jogador(e),
            "placar": list(placar),
        })
    return lances


def resumir_ao_vivo(dados):
    """{"lances": [...], "estatisticas": {...}} da pagina de um jogo."""
    fatos = (dados.get("content") or {}).get("matchFacts") or {}
    brutos = [
        e for e in (fatos.get("events") or {}).get("events") or []
        if e.get("type") in ("Goal", "Card") and not e.get("isPenaltyShootoutEvent")
    ]
    brutos.sort(key=lambda e: _minuto_do_lance(e)[0] or 0)
    lances = _montar_lances(brutos, inverter_contra=False)
    # No gol contra, o isHome pode ser o lado de quem chutou ou o de quem
    # ganhou o gol. Em vez de apostar, confere com o placar oficial: se o
    # placar montado nao bate e ha gol contra, e o outro jeito.
    oficial = _placar_oficial(dados)
    gols = [x for x in lances if x["tipo"].startswith("gol")]
    montado = gols[-1]["placar"] if gols else [0, 0]
    if oficial and list(oficial) != montado and any(e.get("ownGoal") for e in brutos):
        lances = _montar_lances(brutos, inverter_contra=True)

    periodos = ((dados.get("content") or {}).get("stats") or {}).get("Periods") or {}
    estatisticas = _estatisticas_do_periodo(periodos.get("All"))
    # Os numeros de cada tempo, quando o FotMob tem (escanteios no 1o tempo,
    # faltas no 2o...): guardados para mercados de tempo no futuro.
    por_tempo = {
        nome: numeros
        for nome, chave in (("1t", "FirstHalf"), ("2t", "SecondHalf"))
        if (numeros := _estatisticas_do_periodo(periodos.get(chave)))
    }
    if por_tempo:
        estatisticas["por_tempo"] = por_tempo
    return {"lances": lances, "estatisticas": estatisticas}


def _estatisticas_do_periodo(periodo):
    brutas = {}
    for grupo in (periodo or {}).get("stats") or []:
        for item in grupo.get("stats") or []:
            brutas.setdefault(item.get("key"), item.get("stats"))
    estatisticas = {}
    for chave, nome, decimal in _ESTATISTICAS_AO_VIVO:
        par = (_por_time_decimal if decimal else _por_time)(brutas.get(chave))
        if par:
            estatisticas[nome] = par
    return estatisticas


def ao_vivo(id_fotmob):
    """Lances e estatisticas de um jogo agora (sem cache: muda a cada minuto)."""
    return resumir_ao_vivo(_buscar("/matchDetails", {"matchId": int(id_fotmob)}))
