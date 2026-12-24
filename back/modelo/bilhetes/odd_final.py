"""
A chance prometida quando o bilhete saiu (na vespera) contra a da odd final, a
media das casas no apito: o preco com tudo que se soube ate o jogo comecar.
Diz se o palpite era bom antes do resultado, que a sorte embaralha - com
centenas de bilhetes o prometido x aconteceu responde o mesmo, bem mais tarde.

A chance final sai pelo mesmo caminho da previsao (modelo_de_gols._com_o_mercado):
a vitoria direto das odds, o total de gols pela tabela de placares. Os mercados
do 1o tempo nao tem odd e ficam de fora.
"""

import math

from modelo import mercado
from modelo.bilhetes.placar import MINIMO_PARA_JULGAR
from modelo.bilhetes.selecoes import chance_conjunta, partes
from modelo.mercados_do_app import DO_JOGO

# Menos de meio ponto de diferenca some no arredondamento da tela.
IGUAL = 0.005


def _jogo_no_apito(precos):
    """O jogo como a previsao o veria com as odds finais, ou None sem elas."""
    lido = mercado.comparar(precos, (1.0, 1.0))
    if not lido:
        return None
    return {"lambda_home": lido["gols_casa"], "lambda_away": lido["gols_fora"],
            **mercado.resultado_do_jogo(
                lido["home_win"], lido["draw"], lido["away_win"])}


def _chance_final(selecao, jogos):
    jogo = jogos.get(selecao["fixture_id"])
    pedacos = partes(selecao["chave"])
    if (not jogo or selecao.get("ao_vivo") or selecao["situacao"] == "anulada"
            or not set(pedacos) <= set(DO_JOGO)):
        return None
    if len(pedacos) == 1 and pedacos[0] in jogo:
        return jogo[pedacos[0]]
    return chance_conjunta(jogo, pedacos)


def _sentido(diferenca):
    if abs(diferenca) < IGUAL:
        return "igual"
    return "a favor" if diferenca > 0 else "contra"


def _do_bilhete(selecoes):
    """O bilhete inteiro: o palpite sem odd final segue com a chance prometida."""
    validas = [s for s in selecoes if s["situacao"] != "anulada"]
    com_odd = sum("odd_final" in s for s in validas)
    if not com_odd:
        return None
    prometida = math.prod(s["prob"] for s in validas)
    chance = math.prod(s.get("odd_final", s["prob"]) for s in validas)
    return {"prometida": prometida, "chance": chance, "com_odd": com_odd,
            "total": len(validas), "sentido": _sentido(chance - prometida)}


def marcar(conferidos, finais):
    """
    Poe `odd_final` em cada selecao e em cada bilhete que a tem. `finais`:
    fixture_id -> os precos do apito (banco.odds_finais).
    """
    jogos = {i: jogo for i, precos in finais.items()
             if (jogo := _jogo_no_apito(precos))}
    for b in conferidos:
        for s in b["selecoes"]:
            final = _chance_final(s, jogos)
            if final is not None:
                s["odd_final"] = final
        do_bilhete = _do_bilhete(b["selecoes"])
        if do_bilhete:
            b["odd_final"] = do_bilhete


def _veredito(por_jogo):
    """So com jogos bastantes, e fora do que a sorte explica (dois erros)."""
    n = len(por_jogo)
    if n < MINIMO_PARA_JULGAR:
        return "aprendendo"
    media = sum(por_jogo) / n
    erro = math.sqrt(sum((d - media) ** 2 for d in por_jogo) / (n - 1) / n)
    if abs(media) <= 2 * erro:
        return "sem sinal"
    return "a favor" if media > 0 else "contra"


def resumo(conferidos):
    """
    Para que lado a odd andou depois do bilhete, em media. Cada palpite conta
    uma vez, mesmo em varios bilhetes, e o veredito e por jogo: os palpites do
    mesmo jogo andam juntos.
    """
    palpites = {(s["fixture_id"], s["chave"]): s["odd_final"] - s["prob"]
                for b in conferidos for s in b["selecoes"] if "odd_final" in s}
    por_jogo: dict = {}
    for (jogo, _), diferenca in palpites.items():
        por_jogo.setdefault(jogo, []).append(diferenca)
    medias = [sum(d) / len(d) for d in por_jogo.values()]
    sentidos = [_sentido(d) for d in palpites.values()]
    return {
        "palpites": len(palpites),
        "jogos": len(por_jogo),
        "minimo": MINIMO_PARA_JULGAR,
        "a_favor": sentidos.count("a favor"),
        "contra": sentidos.count("contra"),
        "media": sum(medias) / len(medias) if medias else None,
        "veredito": _veredito(medias),
    }
