"""
A cotacao que a casa paga contra a chance do bilhete: cotacao x chance e
quanto volta, em media, de cada 1 apostado. Menos de 1, o bilhete paga mal.

A chance e a de agora, nao a de quando o bilhete foi montado: a casa mudou o
preco, a chance tambem tem que ter mudado. So quando toda selecao tem a media
das odds das casas (modelo/mercado.py) da para afirmar que paga bem ou mal; com
uma so vinda do calculo do app, o erro dele cabe na diferenca, e o texto diz.
"""

import math
from datetime import datetime, timedelta

from modelo.bilhetes.agora import agora_do_bilhete
from modelo.bilhetes.selecoes import chance_conjunta, partes
from modelo.mercado import chance_nas_odds

APOSTA = 100
# Ate isto acima do apostado e "o justo", nao "bem": a chance que se tira das
# odds tem uns 2% de duvida (o jeito de tirar a margem, a hora da leitura).
FOLGA = 2
# A media lida ha mais tempo que isto ja nao confere o preco de agora (o PC
# ficou desligado, a BSD nao respondeu).
ODDS_VALEM = timedelta(hours=12)

SEM_COMPARAR = {
    "rolando": "Com jogo rolando, a chance e a cotação mudam a cada minuto: "
               "não dá para comparar.",
    "decidido": "Bilhete já decidido.",
}


def _odds_recentes(jogo, agora):
    mercado = (jogo or {}).get("mercado")
    if not mercado or agora - datetime.fromisoformat(mercado["visto_em"]) > ODDS_VALEM:
        return None
    return mercado


def _pelo_calculo(selecao, jogo):
    """A chance do app agora; a guardada, se o jogo saiu da lista ou nao a tem."""
    if not jogo:
        return selecao["prob"]
    pedacos = partes(selecao["chave"])
    chance = (jogo.get(pedacos[0]) if len(pedacos) == 1
              else chance_conjunta(jogo, pedacos))
    return chance or selecao["prob"]


def _aviso(com_odd, total):
    if com_odd == total:
        return None
    if total == 1:
        return "Sem odd de mercado para conferir: a chance é só cálculo do app."
    quantas = "Nenhuma seleção tem" if not com_odd else (
        f"Só {com_odd} de {total} seleções {'tem' if com_odd == 1 else 'têm'}")
    return (f"{quantas} odd de mercado para conferir: "
            f"{'a chance' if not com_odd else 'o resto'} é só cálculo do app.")


def _veredito(retorno, conferido):
    """(veredito, frase) de quanto volta a cada APOSTA."""
    veredito = ("mal" if retorno < APOSTA
                else "justo" if retorno < APOSTA + FOLGA else "bem")
    como = "o justo" if veredito == "justo" else veredito
    return veredito, (f"Paga {como}" if conferido
                      else f"Pagaria {como}, pela conta do app")


def comparar(bilhete, jogos, agora, cotacao=None):
    """
    O que o card mostra (saida/contrato/bilhetes.CotacaoDaCasa). `jogos`:
    fixture_id -> o jogo de jogos.json; sem `cotacao`, so a chance, a cotacao
    minima e o aviso.
    """
    fase = agora_do_bilhete(bilhete, {}, agora)["fase"]
    validas = [s for s in bilhete["selecoes"] if s["situacao"] != "anulada"]
    if fase != "esperando" or not validas:
        return {"comparavel": False, "aviso": SEM_COMPARAR.get(fase)}
    chances, casas, vistas = [], [], []
    for s in validas:
        jogo = jogos.get(s["fixture_id"])
        odds = _odds_recentes(jogo, agora)
        pela_casa = chance_nas_odds(odds, s["chave"]) if odds else None
        if odds and pela_casa is not None:
            casas.append(odds["casas"])
            vistas.append(odds["visto_em"])
        chances.append(pela_casa if pela_casa is not None else _pelo_calculo(s, jogo))
    conferido = len(casas) == len(validas)
    chance = math.prod(chances)
    saida = {
        "comparavel": True,
        "conferido": conferido,
        "chance": chance,
        # Para cima: na cotacao mostrada, volta pelo menos o que se apostou.
        "minima": math.ceil(round(100 / chance, 6)) / 100,
        "aviso": _aviso(len(casas), len(validas)),
        # A selecao com menos casas e a leitura mais velha: o elo mais fraco.
        "casas": min(casas) if conferido else None,
        "visto_em": min(vistas) if conferido else None,
    }
    if cotacao is not None:
        retorno = round(APOSTA * cotacao * chance, 2)
        veredito, frase = _veredito(retorno, conferido)
        saida |= {"cotacao": cotacao, "retorno": retorno, "veredito": veredito,
                  "frase": frase}
    return saida
