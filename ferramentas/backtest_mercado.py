r"""
A regua: o modelo contra o mercado de fechamento, nos mesmos jogos.

A odd de fechamento e o preco depois que todo o dinheiro entrou - o melhor
palpite publico que existe sobre a chance de cada coisa. Tirada a margem da
casa (1/odd de cada resultado, normalizado para somar 1), vira uma
probabilidade que da para comparar com a nossa, com as mesmas notas.

Nao e para apostar: e para saber o tamanho da distancia. Um modelo de gols
com dados gratuitos perde para o fechamento; a pergunta e quanto, onde, e
se ele sabe alguma coisa que o mercado nao sabe (a mistura dos dois bate o
mercado sozinho?).

Andando no tempo pelo backtest (ferramentas/backtest.py): cada jogo e
previsto so com o que veio antes. As odds vem das planilhas da
football-data.co.uk, nas oito ligas que as duas fontes cobrem.

    .venv\Scripts\python.exe ferramentas\backtest_mercado.py
"""

import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from ferramentas.backtest import carregar_do_cache, rodar
from fontes import fonte_football_data_uk as planilhas
from fontes.fonte_football_data_uk import chances_do_mercado

EPS = 1e-9


def _log_1x2(p, resultado):
    saiu = next(k for k in ("home_win", "draw", "away_win") if resultado[k])
    return -math.log(max(p[saiu], EPS))


def _log_bin(p, aconteceu):
    return -math.log(max(p if aconteceu else 1 - p, EPS))


def _brier_1x2(p, resultado):
    return sum((p[k] - resultado[k]) ** 2 for k in ("home_win", "draw", "away_win"))


def _intervalo(dif, reamostras=2000):
    sorteio = np.random.default_rng(0)
    medias = [dif[sorteio.integers(0, len(dif), len(dif))].mean()
              for _ in range(reamostras)]
    return np.percentile(medias, [5, 95])


def casar(avaliados, linhas):
    """Cada jogo avaliado com a linha da planilha dele (casar_com_previsoes)."""
    como_previsao = [
        {"fixture_id": i, "league": a["liga"], "utc_date": a["data"].isoformat(),
         "home": a["jogo"].split(" x ")[0], "away": a["jogo"].split(" x ")[1]}
        for i, a in enumerate(avaliados)
    ]
    achados = planilhas.casar_com_previsoes(como_previsao, linhas)
    return [(avaliados[i], chances_do_mercado(linha))
            for i, linha in achados.items() if chances_do_mercado(linha)]


def comparar(pares, mistura=0.2):
    """As notas do modelo, do mercado e de uma mistura (1-w)*mercado + w*modelo."""
    notas = defaultdict(list)
    for a, m in pares:
        r, p = a["resultado"], a["probs"]
        mix = {k: (1 - mistura) * m[k] + mistura * p[k] for k in m}
        notas["1x2_modelo"].append(_log_1x2(p, r))
        notas["1x2_mercado"].append(_log_1x2(m, r))
        notas["1x2_mistura"].append(_log_1x2(mix, r))
        notas["brier_modelo"].append(_brier_1x2(p, r))
        notas["brier_mercado"].append(_brier_1x2(m, r))
        if "over_2_5" in m:
            notas["o25_modelo"].append(_log_bin(p["over_2_5"], r["over_2_5"]))
            notas["o25_mercado"].append(_log_bin(m["over_2_5"], r["over_2_5"]))
            notas["o25_mistura"].append(_log_bin(
                (1 - mistura) * m["over_2_5"] + mistura * p["over_2_5"], r["over_2_5"]))
    return {k: np.array(v) for k, v in notas.items()}


def _linha(nome, n):
    modelo, mercado = n[f"{nome}_modelo"], n[f"{nome}_mercado"]
    dif = (modelo - mercado) / mercado.mean()
    baixo, alto = _intervalo(dif)
    texto = (f"modelo {modelo.mean():.4f} x mercado {mercado.mean():.4f} "
             f"-> o modelo erra {dif.mean():+.1%} a mais [{baixo:+.1%}, {alto:+.1%}]")
    if f"{nome}_mistura" in n:
        mix = n[f"{nome}_mistura"]
        dmix = (mercado - mix) / mercado.mean()
        b2, a2 = _intervalo(dmix)
        texto += f" | mistura 20% modelo: {dmix.mean():+.2%} [{b2:+.2%}, {a2:+.2%}]"
    return texto


def main():
    avaliados = rodar(carregar_do_cache())
    linhas = [x for x in planilhas.carregar() if x.get("fechamento")]
    pares = casar(avaliados, linhas)
    print(f"{len(avaliados)} jogos no backtest, {len(pares)} com odd de fechamento\n")
    grupos = [("TODAS", pares)] + [
        (liga, [p for p in pares if p[0]["liga"] == liga])
        for liga in sorted({p[0]["liga"] for p in pares})
    ]
    for nome, sel in grupos:
        if len(sel) < 150:
            continue
        n = comparar(sel)
        print(f"{nome} ({len(sel)} jogos)")
        print(f"   1X2        {_linha('1x2', n)}")
        if "o25_modelo" in n:
            print(f"   +2.5 gols  {_linha('o25', n)}")
        print(f"   Brier 1X2  modelo {n['brier_modelo'].mean():.4f} x "
              f"mercado {n['brier_mercado'].mean():.4f}")


if __name__ == "__main__":
    from nucleo import registro

    registro.configurar()
    main()
