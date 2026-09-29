"""
Elo das seleções: eloratings.net (World Football Elo Ratings).

Seleção joga pouco - dez jogos por ano - e contra adversários de
confederações que quase nunca se cruzam. A força medida em gols, como nos
clubes, fica sem régua comum: foi assim que o modelo deu 37% ao Brasil
contra a Austrália. O Elo resolve exatamente isso, porque é uma escala só
para o mundo inteiro, alimentada por todo jogo de toda seleção desde 1872.

O eloratings publica, por ano, cada jogo com o placar, o torneio, o país
onde foi jogado e o Elo das duas seleções DEPOIS do jogo, mais a variação.
O Elo de ANTES - o único que se pode usar para prever sem ver o futuro -
sai por subtração.

Arquivos estáticos, sem chave. Os anos encerrados ficam em cache para
sempre; o ano corrente vale um pouco menos que o intervalo entre execucoes.
"""

import time
from datetime import date, datetime
from pathlib import Path

import requests

from fontes.contratos import JogoDeSelecao, validos
from nucleo import opcoes

ENDERECO = "https://www.eloratings.net"
IDADE_MAXIMA_ANO_ATUAL = opcoes.VALIDADE_DO_CACHE

# Pausa entre dois downloads: sao ~17 arquivos numa execucao sem cache.
PAUSA = 0.5
_ultima = 0.0

sessao = requests.Session()
sessao.headers["User-Agent"] = "Mozilla/5.0 futebol-gols/1.0"


class ErroDoEloratings(RuntimeError):
    """Qualquer falha desta fonte. Quem chama transforma em aviso."""


def _e_tabela(texto):
    """Os arquivos do eloratings sao tabelas separadas por tabulacao."""
    return "	" in texto


def _baixar(nome, pode_ficar_velho):
    """
    Um arquivo do eloratings, pelo cache quando der.

    So vai para o cache o que for tabela de verdade. No GitHub Actions o
    eloratings respondeu 200 com outra coisa no lugar dos dados; guardado,
    isso zerava o modelo das selecoes para sempre, porque os anos passados
    nunca sao baixados de novo. Um cache assim e descartado.
    """
    global _ultima
    arquivo = Path(opcoes.CACHE_DO_ELO) / nome
    if arquivo.exists():
        idade = datetime.now() - datetime.fromtimestamp(arquivo.stat().st_mtime)
        texto = arquivo.read_text(encoding="utf-8")
        if (pode_ficar_velho or idade < IDADE_MAXIMA_ANO_ATUAL) and _e_tabela(texto):
            return texto
    espera = PAUSA - (time.monotonic() - _ultima)
    if espera > 0:
        time.sleep(espera)
    try:
        resposta = sessao.get(f"{ENDERECO}/{nome}", timeout=30)
    except requests.RequestException as erro:
        raise ErroDoEloratings(f"sem resposta do eloratings: {erro}") from erro
    finally:
        _ultima = time.monotonic()
    if resposta.status_code != 200:
        raise ErroDoEloratings(f"eloratings respondeu {resposta.status_code} em {nome}")
    resposta.encoding = "utf-8"
    if not _e_tabela(resposta.text):
        raise ErroDoEloratings(
            f"eloratings devolveu algo que não é tabela em {nome} "
            f"({resposta.headers.get('Content-Type', '?')}, "
            f"{len(resposta.content)} bytes): {resposta.text[:80]!r}"
        )
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(resposta.text, encoding="utf-8")
    return resposta.text


def _numero(texto):
    """'+12', '−4' (sinal de menos tipográfico) ou '' -> inteiro."""
    texto = (texto or "").strip().replace("−", "-").replace("+", "")
    return int(texto) if texto.lstrip("-").isdigit() else 0


def nomes_das_selecoes():
    """Código do eloratings (BR, AU...) -> nome em inglês (Brazil...)."""
    nomes = {}
    for linha in _baixar("en.teams.tsv", pode_ficar_velho=True).splitlines():
        partes = linha.split("\t")
        if len(partes) >= 2 and partes[0]:
            nomes[partes[0]] = partes[1]
    return nomes


def interpretar_linha(linha):
    """
    Uma linha do arquivo de resultados, com o Elo de antes do jogo e onde ele
    foi jogado. None se a linha não for um jogo.

    Colunas: ano, mês, dia, mandante, visitante, gols, gols, torneio, país
    onde jogaram (vazio = casa do mandante), variação do mandante, Elo
    depois do mandante, Elo depois do visitante, ...
    """
    partes = linha.split("\t")
    if len(partes) < 12 or not partes[0].isdigit():
        return None
    try:
        quando = date(int(partes[0]), int(partes[1]), int(partes[2]))
        gols_casa, gols_fora = int(partes[5]), int(partes[6])
    except ValueError:
        return None
    casa, fora, onde = partes[3], partes[4], partes[8].strip()
    variacao = _numero(partes[9])
    if not onde or onde == casa:
        local = "casa"
    elif onde == fora:
        local = "fora"
    else:
        local = "neutro"
    return {
        "data": quando,
        "casa": casa, "fora": fora,
        "gols_casa": gols_casa, "gols_fora": gols_fora,
        "torneio": partes[7],
        "local": local,
        "elo_casa": _numero(partes[10]) - variacao,
        "elo_fora": _numero(partes[11]) + variacao,
    }


def resultados(desde=2010, ate=None):
    """Todos os jogos de seleção entre os anos, do mais antigo ao mais novo."""
    ate = ate or date.today().year
    jogos = []
    for ano in range(desde, ate + 1):
        texto = _baixar(f"{ano}_results.tsv", pode_ficar_velho=ano < date.today().year)
        for linha in texto.splitlines():
            jogo = interpretar_linha(linha)
            if jogo:
                jogos.append(jogo)
    jogos.sort(key=lambda j: j["data"])
    return validos(jogos, JogoDeSelecao, "eloratings")


def elo_atual():
    """Código -> Elo de hoje, do ranking mundial."""
    elos = {}
    for linha in _baixar("World.tsv", pode_ficar_velho=False).splitlines():
        partes = linha.split("\t")
        if len(partes) >= 4 and partes[3].isdigit():
            elos[partes[2]] = int(partes[3])
    return elos
