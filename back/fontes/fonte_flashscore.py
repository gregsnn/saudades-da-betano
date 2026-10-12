"""
Quarta fonte: o Flashscore, so de reserva - os numeros do jogo (posse,
chutes, escanteios, cartoes) onde o FotMob nao traz estatistica nenhuma: o
Campeonato Uruguaio (27/09/2026) e, desde 30/09/2026, as nove ligas de
um time so das copas europeias em que o FotMob so tem o placar.

Nao ha API oficial: o site le um feed interno (/x/feed/...) com um
cabecalho x-fsign que vem fixo no JavaScript dele. A resposta e texto, nao
JSON: registros separados por "~", campos por "¬" e chave e valor por "÷"
("SG÷Corner kicks¬SH÷12¬SI÷4"). Quando o site mudar a assinatura ou o
formato, isto quebra - e o resto do painel segue, so sem os numeros do
Uruguaio, como antes.

Uma requisicao por segundo. A lista de jogos de uma temporada encerrada
fica em cache para sempre; os numeros de cada jogo vao para o resumo do
FotMob (coleta/do_fotmob.py), que ja e guardado.
"""

import json
import re
import time
import unicodedata
from datetime import UTC, date, datetime
from difflib import SequenceMatcher
from pathlib import Path

import requests

from fontes.contratos import JogoDoFlashscore, validos
from nucleo import opcoes

ENDERECO = "https://www.flashscore.com"
ASSINATURA = "SW9D1eZo"
PAUSA = 1.0

# Liga (o nome do painel) -> (pais, liga) no endereco do Flashscore, e se a
# temporada e do ano civil ("liga-auf-uruguaya-2025") ou dupla
# ("...-2025-2026"). O nome da liga no endereco muda com o patrocinio; o
# Flashscore redireciona o antigo, mas vale o de hoje (conferido 30/09/2026,
# temporadas 2024 a 2026 de cada uma).
RESERVA = {
    "Campeonato Uruguaio": ("uruguay", "liga-auf-uruguaya", True),
    "Campeonato Esloveno": ("slovenia", "prva-liga", False),
    "Segunda Divisão Portuguesa": ("portugal", "liga-portugal-2", False),
    "Campeonato Azerbaijano": ("azerbaijan", "premier-league", False),
    "Campeonato Armênio": ("armenia", "premier-league", False),
    "Campeonato Georgiano": ("georgia", "crystalbet-erovnuli-liga", True),
    "Campeonato Cazaque": ("kazakhstan", "premier-league", True),
    "Campeonato Lituano": ("lithuania", "toplyga", True),
    "Campeonato Albanês": ("albania", "abissnet-superiore", False),
    "Campeonato Bósnio": ("bosnia-and-herzegovina", "wwin-liga-bih", False),
    "Brasileirão Série C": ("brazil", "serie-c", True),
}

# A temporada dupla (agosto a maio) comeca no segundo semestre: jogo de
# julho em diante e da temporada que comeca naquele ano.
MES_QUE_COMECA_A_TEMPORADA_DUPLA = 7

# O nome no Flashscore -> o nosso, nos numeros do jogo.
NUMEROS = {
    "Ball possession": "posse",
    "Total shots": "chutes",
    "Shots on target": "chutes_no_gol",
    "Corner kicks": "escanteios",
    "Yellow cards": "amarelos",
    "Red cards": "vermelhos",
    "Fouls": "faltas",
    "Offsides": "impedimentos",
    "Goalkeeper saves": "defesas",
    "Expected goals (xG)": "xg",
}
PERIODOS = {"Match": None, "1st Half": "1t", "2nd Half": "2t"}

sessao = requests.Session()
sessao.headers.update({
    "x-fsign": ASSINATURA,
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"),
    "Referer": ENDERECO + "/",
})
_ultima = 0.0
_nesta_execucao: dict = {}


class ErroDoFlashscore(RuntimeError):
    """O Flashscore nao respondeu, ou respondeu num formato que nao sei ler."""


def _buscar(caminho):
    global _ultima
    espera = PAUSA - (time.monotonic() - _ultima)
    if espera > 0:
        time.sleep(espera)
    try:
        resposta = sessao.get(ENDERECO + caminho, timeout=30)
    except requests.RequestException as erro:
        raise ErroDoFlashscore(f"sem resposta do Flashscore: {erro}") from erro
    finally:
        _ultima = time.monotonic()
    if resposta.status_code != 200:
        raise ErroDoFlashscore(
            f"Flashscore respondeu {resposta.status_code} em {caminho}")
    return resposta.text


def registros(texto):
    """O texto do feed em dicts, um por registro."""
    saida = []
    for bloco in texto.split("~"):
        campos = dict(p.split("÷", 1) for p in bloco.split("¬") if "÷" in p)
        if campos:
            saida.append(campos)
    return saida


# --------------------------------------------------------------------------
# Os jogos de uma temporada
# --------------------------------------------------------------------------


def _endereco_da_temporada(liga, ano):
    pais, caminho, anual = RESERVA[liga]
    if ano is None:
        return f"/football/{pais}/{caminho}/results/"
    sufixo = str(ano) if anual else f"{ano}-{ano + 1}"
    return f"/football/{pais}/{caminho}-{sufixo}/results/"


def temporada_do_jogo(liga, inicio, hoje=None):
    """
    O `ano` de jogos_da_temporada para um jogo: None se e a temporada de
    agora (a pagina sem sufixo), senao o ano em que ela comecou. Ate
    30/09/2026 era o ano da data, que so vale para temporada do ano civil:
    na dupla, um jogo de marco de 2026 e da 2025/2026, e ia ser procurado na
    2026/2027 - e nunca achava par.
    """
    hoje = hoje or date.today()
    if RESERVA[liga][2]:
        comeco, atual = inicio.year, hoje.year
    else:
        virada = MES_QUE_COMECA_A_TEMPORADA_DUPLA
        comeco = inicio.year - (inicio.month < virada)
        atual = hoje.year - (hoje.month < virada)
    return None if comeco == atual else comeco


def _cache_da_temporada(liga, ano):
    pasta = Path(opcoes.CACHE_DO_FOTMOB) / "flashscore"
    return pasta / f"{RESERVA[liga][1]}_{ano}.json"


def _encerrados(registros_):
    """Os jogos com placar entre os registros do Flashscore (os marcados nao)."""
    for r in registros_:
        if "AA" not in r or r.get("AG") is None or r.get("AH") is None:
            continue
        yield {
            "id": r["AA"],
            "inicio": datetime.fromtimestamp(int(r["AD"]), UTC).isoformat(),
            "casa": r.get("AE") or "", "fora": r.get("AF") or "",
            "gols": [int(r["AG"]), int(r["AH"])],
        }


def jogos_da_temporada(liga, ano=None):
    """
    Os jogos encerrados de uma temporada (a atual, com `ano` None): id,
    inicio (UTC), casa, fora e gols. A pagina de resultados da os tres
    numeros do feed (pais, torneio, temporada); o feed vem de 100 em 100.
    """
    if (liga, ano) in _nesta_execucao:
        return _nesta_execucao[(liga, ano)]
    arquivo = _cache_da_temporada(liga, ano)
    if ano is not None and arquivo.exists():
        guardados = json.loads(arquivo.read_text(encoding="utf-8"))
        return validos(guardados, JogoDoFlashscore, f"Flashscore {liga} {ano}")

    pagina = _buscar(_endereco_da_temporada(liga, ano))
    pais = re.search(r"country_id\s*=\s*(\d+)", pagina)
    torneio = re.search(r'tournament_id\s*=\s*"([^"]+)"', pagina)
    temporada = re.search(r"seasonId:\s*(\d+)", pagina)
    if not (pais and torneio and temporada):
        raise ErroDoFlashscore(f"pagina de {liga} {ano or 'atual'} sem os ids do feed")

    # Os mais recentes vem embutidos na propria pagina; os feeds trazem os
    # anteriores, de 100 em 100. Ate 29/09/2026 so os feeds eram lidos: no
    # Uruguaio, isso parava no Apertura (maio), e o Intermedio e o Clausura
    # nunca achavam par - os bilhetes de chute e escanteio deles ficavam sem
    # conferir.
    por_id = {}
    for r in _encerrados(registros(pagina)):
        por_id[r["id"]] = r
    for numero in range(1, 20):
        feed = (f"/x/feed/tr_1_{pais.group(1)}_{torneio.group(1)}_"
                f"{temporada.group(1)}_{numero}_2_en_1")
        novos = [r for r in registros(_buscar(feed)) if "AA" in r]
        if not novos:
            break
        for r in _encerrados(novos):
            por_id.setdefault(r["id"], r)
    jogos = validos(sorted(por_id.values(), key=lambda j: j["inicio"]),
                    JogoDoFlashscore, f"Flashscore {liga} {ano or 'atual'}")
    _nesta_execucao[(liga, ano)] = jogos
    if ano is not None:
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(json.dumps(jogos, ensure_ascii=False), encoding="utf-8")
    return jogos


# --------------------------------------------------------------------------
# Um jogo: achar o par e ler os numeros
# --------------------------------------------------------------------------


# Palavras que um lado abrevia e o outro nao ("Central Esp." x "Central
# Español", "Liverpool M." x "Liverpool FC"): saem antes de comparar.
_SOBRA = re.compile(r"\b(fc|ca|cd|club|sp|m|esp|atletico|deportivo)\b\.?")


def _normal(nome):
    nome = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    nome = _SOBRA.sub(" ", nome.lower())
    return re.sub(r"[^a-z0-9]+", " ", nome).strip()


def _parecido(a, b):
    a, b = _normal(a), _normal(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if set(a.split()) <= set(b.split()) or set(b.split()) <= set(a.split()):
        # Um nome dentro do outro, por palavra inteira, serve ("Central Esp."
        # x "Central Espanol"), mas perde para o nome igual: "Dundee" tambem
        # esta em "Dundee United" e "FC Barcelona" em "RCD Espanyol de
        # Barcelona" (12/10/2026: 69 pares de times diferentes da mesma liga
        # davam 1,0 e o primeiro da lista ganhava o empate). Por palavra e nao
        # por pedaco de texto: "Niger" nao esta em "Nigeria".
        return 0.6 + 0.4 * min(len(a), len(b)) / max(len(a), len(b))
    return SequenceMatcher(None, a, b).ratio()


def _mais_parecido(jogos, inicio, casa, fora):
    """O jogo comecando ate 3 horas antes ou depois com os dois nomes parecidos."""
    quando = datetime.fromisoformat(str(inicio).replace("Z", "+00:00"))
    melhor, nota_melhor = None, 0.0
    for j in jogos:
        distancia = abs((datetime.fromisoformat(j["inicio"]) - quando).total_seconds())
        if distancia > 3 * 3600:
            continue
        nota = min(_parecido(casa, j["casa"]), _parecido(fora, j["fora"]))
        if nota > nota_melhor:
            melhor, nota_melhor = j, nota
    return melhor if nota_melhor >= 0.5 else None


def par_do_jogo(jogos, inicio, casa, fora, gols):
    """
    O jogo do Flashscore que e este: o mesmo placar, comecando ate 3 horas
    antes ou depois, e os dois nomes parecidos. None se nenhum convence.
    """
    return _mais_parecido([j for j in jogos if list(j["gols"]) == list(gols)],
                          inicio, casa, fora)


# --------------------------------------------------------------------------
# O jogo rolando: os numeros de agora (30/09/2026)
# --------------------------------------------------------------------------
#
# O FotMob manda os lances do jogo rolando dessas ligas, mas nenhum numero
# (escanteio, chute): sem eles, o card do ao vivo e o bilhete ao vivo nao tem
# como contar o que ja saiu. A pagina principal da liga no Flashscore embute
# os jogos de hoje - marcados (AB 1), rolando (2) e encerrados (3) -, e o
# jogo rolando se acha pelo horario e pelos nomes (o placar muda).

# A pagina da liga vale por meia hora: o id do jogo nao muda.
PAGINA_DA_LIGA_VALE = 1800
_paginas_da_liga: dict = {}


def jogos_da_pagina_da_liga(liga, agora=None):
    """Os jogos embutidos na pagina da liga (os de hoje e perto): id, inicio, times."""
    agora = time.monotonic() if agora is None else agora
    guardada = _paginas_da_liga.get(liga)
    if guardada and agora - guardada[0] < PAGINA_DA_LIGA_VALE:
        return guardada[1]
    pais, caminho, _ = RESERVA[liga]
    jogos = [
        {"id": r["AA"], "inicio": datetime.fromtimestamp(int(r["AD"]), UTC).isoformat(),
         "casa": r.get("AE") or "", "fora": r.get("AF") or ""}
        for r in registros(_buscar(f"/football/{pais}/{caminho}/"))
        if "AA" in r and (r.get("AD") or "").isdigit()
    ]
    _paginas_da_liga[liga] = (agora, jogos)
    return jogos


def completar_ao_vivo(detalhe, liga, inicio, casa, fora):
    """
    O detalhe ao vivo do FotMob (lances e estatisticas) com os numeros de
    agora do Flashscore, quando o FotMob nao tem nenhum e a liga tem reserva.
    O que o FotMob tem fica por cima. Sem par ou sem numero, o detalhe como
    veio. Erro do Flashscore sobe (ErroDoFlashscore): quem chama segue sem.
    """
    estatisticas = (detalhe or {}).get("estatisticas") or {}
    if liga not in RESERVA or estatisticas.get("escanteios"):
        return detalhe
    par = _mais_parecido(jogos_da_pagina_da_liga(liga), inicio, casa, fora)
    if not par:
        return detalhe
    numeros = numeros_do_jogo(par["id"])
    if not numeros:
        return detalhe
    return {**(detalhe or {}), "estatisticas": {**numeros, **estatisticas}}


def _numero(texto):
    texto = (texto or "").strip().rstrip("%")
    try:
        return float(texto) if "." in texto else int(texto)
    except ValueError:
        return None


def numeros_do_jogo(id_flashscore):
    """
    {"escanteios": [casa, fora], "chutes": [...], ..., "por_tempo": {"1t": {...},
    "2t": {...}}}, com os nomes da aba Ao vivo (fonte_fotmob._ESTATISTICAS_AO_VIVO).
    """
    saida: dict = {}
    periodo = None
    for r in registros(_buscar(f"/x/feed/df_st_1_{id_flashscore}")):
        if "SE" in r:
            periodo = PERIODOS.get(r["SE"], "outro")
            continue
        nome = NUMEROS.get(r.get("SG"))
        if not nome or periodo == "outro":
            continue
        par = [_numero(r.get("SH")), _numero(r.get("SI"))]
        if None in par:
            continue
        destino = saida if periodo is None else saida.setdefault(
            "por_tempo", {}).setdefault(periodo, {})
        destino.setdefault(nome, par)
    return saida
