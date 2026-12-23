"""
Um jogo encerrado, resumido no que o projeto usa (numeros, lances, escalacao,
xG) e guardado: pedir de novo sai do disco.
"""

import json
from datetime import datetime
from pathlib import Path

from fontes.fonte_bsd import nomes, rede
from fontes.fonte_bsd.antes_do_jogo import buscar_escalacao, resumir_escalacao
from fontes.fonte_bsd.jogo_rolando import (
    buscar_estatisticas,
    buscar_incidentes,
    cor_do_cartao,
    gols_e_cartoes,
    montar_lances,
)
from nucleo import opcoes

# A versao do resumo de jogo encerrado: sobe quando entra campo novo, e o
# pipeline busca de novo os jogos recentes guardados com versao velha.
# 2 era a ultima do FotMob; 3 (23/12/2026), a primeira da BSD.
VERSAO_DO_RESUMO = 3


def _cartoes_dos_lances(incidentes):
    cartoes = {lado: {"amarelos": 0, "vermelhos": 0, "amarelos_1t": 0,
                      "vermelhos_1t": 0} for lado in ("casa", "fora")}
    for evento in gols_e_cartoes(incidentes):
        if evento["type"] != "card":
            continue
        lado = cartoes["casa" if evento["is_home"] else "fora"]
        chave = f"{cor_do_cartao(evento)}s"
        lado[chave] += 1
        # Acrescimo do 1o tempo vem como minuto 45 (mais added_time).
        if (evento.get("minute") or 0) <= 45:
            lado[f"{chave}_1t"] += 1
    return cartoes


def _cartoes_dos_numeros(estatisticas):
    """Os cartoes de cada time quando so se pediram os numeros do jogo."""
    amarelos = estatisticas.get("amarelos") or [None, None]
    vermelhos = estatisticas.get("vermelhos") or [None, None]
    return {lado: {"amarelos": amarelos[i], "vermelhos": vermelhos[i]}
            for i, lado in enumerate(("casa", "fora"))}


def resumir_numeros(estatisticas):
    """O resumo de um jogo so com os numeros: o que o historico precisa."""
    return {
        "cartoes": _cartoes_dos_numeros(estatisticas),
        **{chave: estatisticas.get(chave)
           for chave in ("escanteios", "chutes_no_gol", "defesas", "xg")},
        "estatisticas": estatisticas,
        "versao": VERSAO_DO_RESUMO,
    }


def resumir_detalhes(evento, estatisticas, incidentes, escalacao, arbitro=None):
    """O que interessa de um jogo encerrado, num dict pequeno."""
    intervalo = [evento.get("home_score_ht"), evento.get("away_score_ht")]
    return {
        **resumir_numeros(estatisticas),
        "intervalo": None if None in intervalo else intervalo,
        "cartoes": _cartoes_dos_lances(incidentes),
        "arbitro": arbitro,
        # Para rever o jogo depois (o modal da tela): os mesmos lances e
        # numeros da aba Ao vivo, e a escalacao que entrou em campo.
        "lances": montar_lances(incidentes),
        "escalacao": resumir_escalacao(escalacao),
    }


def _arquivo(id_bsd):
    return Path(opcoes.CACHE_DA_BSD) / "detalhes" / f"{int(id_bsd)}.json"


def detalhes(id_bsd, refazer=False):
    """
    O resumo de um jogo encerrado, do cache ou da rede (quatro pedidos).
    O guardado so com os numeros e completado; `refazer` ignora o cache, para o
    que foi guardado cedo demais.
    """
    guardado = detalhes_em_cache(id_bsd)
    if guardado is not None and "lances" in guardado and not refazer:
        return guardado
    evento = rede.buscar(f"/events/{int(id_bsd)}/")
    resumo = resumir_detalhes(
        evento, buscar_estatisticas(id_bsd), buscar_incidentes(id_bsd),
        buscar_escalacao(id_bsd), nomes.arbitro(evento.get("referee_id")))
    if evento.get("status") == "finished":
        guardar_resumo(id_bsd, resumo)
    return resumo


def estatisticas_curtas(resumo):
    """O jogo lido cedo, sem os numeros que a BSD publica depois do apito."""
    numeros = resumo.get("estatisticas") or {}
    return len([n for n in numeros if n != "por_tempo"]) < opcoes.ESTATISTICAS_COMPLETAS


def numeros(id_bsd, acabou_de_jogar=False):
    """
    So os numeros de um jogo ja encerrado (um pedido em vez de quatro): e o
    que o historico de escanteios, cartoes e xG usa. Guardado sem lances, o
    resumo e completado se alguem pedir o jogo inteiro. O que acabou de jogar
    e ainda veio pela metade nao se guarda: a proxima execucao pede de novo.
    """
    guardado = detalhes_em_cache(id_bsd)
    if guardado is not None:
        return guardado
    resumo = resumir_numeros(buscar_estatisticas(id_bsd))
    if not (acabou_de_jogar and estatisticas_curtas(resumo)):
        guardar_resumo(id_bsd, resumo)
    return resumo


def guardar_resumo(id_bsd, resumo):
    arquivo = _arquivo(id_bsd)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(resumo, ensure_ascii=False), encoding="utf-8")


def detalhes_em_cache(id_bsd):
    """O resumo do jogo se ja estiver no cache, sem ir a rede; senao None."""
    arquivo = _arquivo(id_bsd)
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
        "arbitro": resumo.get("arbitro") or resultado.get("referee"),
    }
