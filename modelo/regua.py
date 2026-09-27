"""
A regua: as previsoes que o painel fez contra o mercado de fechamento,
nos mesmos jogos.

O preco de fechamento, tirada a margem da casa, e o melhor palpite publico
sobre a chance de cada resultado. Comparar com ele diz o tamanho da
distancia entre o nosso modelo e o melhor que existe - e se ela diminui
quando o modelo melhora. Medido no passado (ferramentas/backtest_mercado.py,
5.675 jogos de oito ligas europeias e do Brasileirao): o modelo de base
erra 3,6% a mais no 1X2 e 2,7% a mais no mais de 2.5 gols; misturar o
modelo ao preco piora o preco, ou seja, o modelo nao sabe nada que o
mercado ja nao saiba.

So cobre as ligas com odd nas planilhas da football-data.co.uk.
"""

import math

import numpy as np

from fontes import fonte_football_data_uk as planilhas

EPS = 1e-9
# Abaixo disto o intervalo de confianca nao diz nada: fica de fora.
MINIMO_PARA_INTERVALO = 30


def _perda(p, aconteceu):
    return -math.log(max(p if aconteceu else 1 - p, EPS))


def _intervalo(diferencas, reamostras=2000):
    if len(diferencas) < MINIMO_PARA_INTERVALO:
        return None, None
    sorteio = np.random.default_rng(0)
    d = np.array(diferencas)
    medias = [d[sorteio.integers(0, len(d), len(d))].mean() for _ in range(reamostras)]
    baixo, alto = np.percentile(medias, [5, 95])
    return float(baixo), float(alto)


def _linha(nome, pares):
    modelo = [m for m, _ in pares]
    mercado = [f for _, f in pares]
    media_mercado = sum(mercado) / len(mercado)
    diferencas = [(m - f) / media_mercado for m, f in pares]
    baixo, alto = _intervalo(diferencas)
    return {
        "mercado": nome,
        "jogos": len(pares),
        "modelo": sum(modelo) / len(modelo),
        "fechamento": media_mercado,
        "diferenca": sum(diferencas) / len(diferencas),
        "lo": baixo,
        "hi": alto,
    }


def medir(conferidas, linhas_de_mercado):
    """
    Log loss do modelo e do fechamento, por mercado (1X2 e mais de 2.5), nas
    previsoes conferidas que casam com uma linha de planilha com odd de
    fechamento. None quando nenhuma casa.
    """
    como_previsao = [
        {"fixture_id": c["fixture_id"], "league": c["liga"], "utc_date": c["data_jogo"],
         "home": c["casa"], "away": c["fora"]}
        for c in conferidas if c.get("p_casa") is not None
    ]
    com_fechamento = [x for x in linhas_de_mercado if x.get("fechamento")]
    achados = planilhas.casar_com_previsoes(como_previsao, com_fechamento)
    por_id = {c["fixture_id"]: c for c in conferidas}

    um_x_dois, mais_de_2 = [], []
    for fixture_id, linha in achados.items():
        mercado = planilhas.chances_do_mercado(linha)
        c = por_id[fixture_id]
        if not mercado:
            continue
        gc, gf = c["gols_casa"], c["gols_fora"]
        saiu = 0 if gc > gf else 1 if gc == gf else 2
        nosso = (c["p_casa"], c["p_empate"], c["p_fora"])
        deles = (mercado["home_win"], mercado["draw"], mercado["away_win"])
        um_x_dois.append((-math.log(max(nosso[saiu], EPS)),
                          -math.log(max(deles[saiu], EPS))))
        if "over_2_5" in mercado and c.get("p_over_2_5") is not None:
            aconteceu = gc + gf >= 3
            mais_de_2.append((_perda(c["p_over_2_5"], aconteceu),
                              _perda(mercado["over_2_5"], aconteceu)))
    if not um_x_dois:
        return None
    linhas = [_linha("Resultado (1X2)", um_x_dois)]
    if mais_de_2:
        linhas.append(_linha("Mais de 2.5 gols", mais_de_2))
    return {"jogos": len(um_x_dois), "linhas": linhas}
