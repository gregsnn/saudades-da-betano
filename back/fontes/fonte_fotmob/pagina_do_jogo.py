"""
A pagina de um jogo encerrado, resumida no que o projeto usa (numeros,
lances, escalacao, xG) e guardada: pedir de novo sai do disco.
"""

import json
from datetime import datetime
from pathlib import Path

from fontes.fonte_fotmob import rede
from fontes.fonte_fotmob.antes_do_jogo import resumir_antes_do_jogo
from fontes.fonte_fotmob.jogo_rolando import (
    _por_time,
    _por_time_decimal,
    resumir_ao_vivo,
)
from nucleo import opcoes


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

    estatisticas: dict = {}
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
    dados = rede.buscar("/matchDetails", {"matchId": int(id_fotmob)})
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

# A versao do resumo de jogo encerrado: sobe quando entra campo novo, e o
# pipeline busca de novo os jogos recentes guardados com versao velha.
# 2 (27/09/2026): faltas, impedimentos, defesas e os numeros de cada tempo.
VERSAO_DO_RESUMO = 2
