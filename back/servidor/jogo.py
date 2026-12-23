"""
Um jogo encerrado inteiro, para o modal da tela: o que o modelo previu,
cada mercado conferido, a escalacao e os desfalques de antes, e os lances e
numeros de depois.

Sai do banco (historico.db): o pipeline grava
a previsao, confere os mercados e guarda o antes (banco.guardar_antes_do_
jogo) e o depois (banco.guardar_depois_do_jogo). Nada aqui vai a rede.
"""

import banco
from casos.ao_vivo import passo_com_nomes
from modelo.acompanhamento import escolher_mercados
from modelo.gols.entradas import ENTRADAS
from modelo.mercados_do_app import DA_TELA

FRASE_E_FAMILIA = {chave: (frase, familia) for familia, frase, chave in ENTRADAS}

def _mercados(linhas, casa, fora):
    casa, fora = casa or "Mandante", fora or "Visitante"
    saida = []
    for chave, prob, bateu in linhas:
        if chave not in DA_TELA:
            continue
        frase, familia = FRASE_E_FAMILIA[chave]
        saida.append({
            "chave": chave,
            "rotulo": frase.format(casa=casa, fora=fora),
            "familia": familia,
            "prob": prob,
            "bateu": None if bateu is None else bool(bateu),
            "passo": passo_com_nomes(chave, casa, fora),
        })
    saida.sort(key=lambda m: -m["prob"])
    return saida


def jogo(db_path, fixture_id):
    """O jogo, ou None se o banco nao conhece esse fixture_id."""
    guardado = banco.jogo_guardado(db_path, fixture_id)
    if guardado is None:
        return None
    p = guardado["previsao"]
    mercados = _mercados(guardado["mercados"], p["casa"], p["fora"])
    return {
        "fixture_id": fixture_id,
        "liga": p["liga"],
        "data": p["data_jogo"],
        "casa": p["casa"],
        "fora": p["fora"],
        "placar": ([p["gols_casa"], p["gols_fora"]]
                   if p["gols_casa"] is not None else None),
        "gols_esperados": [p["lambda_casa"], p["lambda_fora"]],
        "chances": {"casa": p["p_casa"], "empate": p["p_empate"], "fora": p["p_fora"]},
        "versao": p["versao"],
        "arbitro": p["arbitro"],
        "escudos": [p["escudo_casa"], p["escudo_fora"]],
        "mercados": mercados,
        "destaques": escolher_mercados({m["chave"]: m["prob"] for m in mercados}),
        "desfalques": guardado["desfalques"],
        "escalacao_prevista": guardado["escalacao_prevista"],
        "lances": guardado["lances"],
        "estatisticas": guardado["estatisticas"],
        "escalacao": guardado["escalacao"],
    }
