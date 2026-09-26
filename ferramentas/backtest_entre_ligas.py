"""
O fator entre ligas ajuda de verdade? Mede nos jogos cruzados da Champions.

O backtest principal preve cada jogo da Champions so com o que os times
fizeram NA Champions - quatro jogos em casa por temporada, quase nada. O
pipeline faz diferente: usa a forca de cada time na liga nacional dele. Este
modulo mede exatamente o caso do pipeline, andando no tempo:

  1. a cada jogo cruzado (times de ligas nacionais diferentes), calcula os
     gols esperados com a forca de cada time na propria liga, usando so o
     que se sabia ate a vespera
  2. ajusta o fator das ligas (nucleo.forca_entre_ligas) com os jogos
     cruzados ANTERIORES a este
  3. compara a previsao com e sem o fator contra o placar
  4. so entao o jogo entra na base

Rodar:
    .venv\\Scripts\\python.exe ferramentas\\backtest_entre_ligas.py
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from ferramentas.backtest import Base, _quando, carregar_do_cache
from modelo import modelo_de_gols as previsao
from nucleo.forca_dos_times import encolher
from nucleo.forca_entre_ligas import ForcaEntreLigas

EPS = 1e-9


def _liga_nacional(base, time):
    """A liga fora dos torneios continentais onde o time tem mais peso ate agora."""
    melhor, maior = None, 0.0
    for (liga, nome), acumulado in base.times.items():
        if (nome == time and liga not in previsao.COMPETICOES_CONTINENTAIS
                and acumulado["peso"] > maior):
            melhor, maior = liga, acumulado["peso"]
    return melhor


def _forca_na_liga(base, liga, time, mando):
    """(ataque, defesa) do time na liga dele, no mesmo calculo de `Base.prever`."""
    medias = base.medias_do_campeonato(liga)
    acumulado = base.times.get((liga, time))
    if not medias or not acumulado:
        return None
    peso, produziu, concedeu = base._amostra(acumulado, mando)
    if peso < base.jogos_minimos_do_time:
        return None
    media_produz = medias[0] if mando == "casa" else medias[1]
    media_concede = medias[1] if mando == "casa" else medias[0]
    return (
        encolher((produziu / peso) / media_produz, peso, base.encolhimento),
        encolher((concedeu / peso) / media_concede, peso, base.encolhimento),
    )


def _perdas(lambda_casa, lambda_fora, gols_casa, gols_fora):
    """Log loss do 1X2, do mais de 2.5 e do ambas marcam, e o Brier do 1X2."""
    p = previsao.probabilities(lambda_casa, lambda_fora)
    saiu = ("home_win" if gols_casa > gols_fora
            else "draw" if gols_casa == gols_fora else "away_win")
    mais_de_2 = gols_casa + gols_fora >= 3
    ambas = gols_casa > 0 and gols_fora > 0
    return {
        "log_loss_1x2": -math.log(max(p[saiu], EPS)),
        "brier_1x2": sum(
            (p[k] - (k == saiu)) ** 2 for k in ("home_win", "draw", "away_win")
        ),
        "over_2_5": -math.log(max(
            p["over_2_5"] if mais_de_2 else 1 - p["over_2_5"], EPS
        )),
        "btts": -math.log(max(p["btts"] if ambas else 1 - p["btts"], EPS)),
    }


def rodar(jogos, competicao="UEFA Champions League"):
    """Uma linha por jogo cruzado avaliado, com as perdas sem e com o fator."""
    jogos = sorted(
        (f for f in jogos
         if f.get("home_goals") is not None and f.get("away_goals") is not None),
        key=lambda f: _quando(f["date"]),
    )
    base = Base()
    cruzados = []
    avaliados = []

    for f in jogos:
        quando = _quando(f["date"])
        base.avancar_ate(quando)
        liga = f["league"]

        if liga == competicao:
            liga_casa = _liga_nacional(base, f["home"])
            liga_fora = _liga_nacional(base, f["away"])
            forca_casa = forca_fora = None
            if liga_casa and liga_fora and liga_casa != liga_fora:
                forca_casa = _forca_na_liga(base, liga_casa, f["home"], "casa")
                forca_fora = _forca_na_liga(base, liga_fora, f["away"], "fora")

            if forca_casa and forca_fora:
                medias = base.medias_do_campeonato(liga)
                if not medias:
                    # Comeco da temporada continental: a media das duas ligas.
                    mc = base.medias_do_campeonato(liga_casa)
                    mf = base.medias_do_campeonato(liga_fora)
                    medias = ((mc[0] + mf[0]) / 2, (mc[1] + mf[1]) / 2)
                lambda_casa = forca_casa[0] * forca_fora[1] * medias[0]
                lambda_fora = forca_fora[0] * forca_casa[1] * medias[1]

                ajuste = ForcaEntreLigas()
                ajuste.ajustar([
                    {**c, "dias_atras": (quando - c["quando"]).total_seconds() / 86400}
                    for c in cruzados
                ])
                com_casa, com_fora = ajuste.aplicar(
                    lambda_casa, lambda_fora, liga_casa, liga_fora
                )
                gols_casa, gols_fora = f["home_goals"], f["away_goals"]
                avaliados.append({
                    "jogo": f"{f['home']} x {f['away']}",
                    "data": quando,
                    "sem": _perdas(lambda_casa, lambda_fora, gols_casa, gols_fora),
                    "com": _perdas(com_casa, com_fora, gols_casa, gols_fora),
                })
                cruzados.append({
                    "liga_casa": liga_casa, "liga_fora": liga_fora,
                    "lambda_casa": lambda_casa, "lambda_fora": lambda_fora,
                    "gols_casa": gols_casa, "gols_fora": gols_fora,
                    "quando": quando,
                })

        base.registrar(liga, f["home"], f["away"], f["home_goals"], f["away_goals"])

    return avaliados, cruzados


def ganho_com_intervalo(avaliados, metrica, reamostras=4000, semente=0):
    """
    Quanto o fator melhora a metrica (positivo = melhor) e o intervalo de 90%
    por bootstrap pareado - com uma ou duas centenas de jogos, o intervalo
    importa tanto quanto o numero.
    """
    sem = np.array([a["sem"][metrica] for a in avaliados])
    com = np.array([a["com"][metrica] for a in avaliados])
    diferenca = (sem - com) / sem.mean()
    sorteio = np.random.default_rng(semente)
    medias = [
        diferenca[sorteio.integers(0, len(diferenca), len(diferenca))].mean()
        for _ in range(reamostras)
    ]
    baixo, alto = np.percentile(medias, [5, 95])
    return sem.mean(), com.mean(), diferenca.mean(), baixo, alto


def main():
    avaliados, cruzados = rodar(carregar_do_cache())
    print(f"{len(avaliados)} jogos da Champions entre times de ligas diferentes")
    if not avaliados:
        return

    print()
    print(f"{'metrica':<16}{'sem fator':>11}{'com fator':>11}{'ganho':>9}   IC 90%")
    print("-" * 70)
    for metrica, rotulo in (
        ("log_loss_1x2", "1X2 log loss"), ("brier_1x2", "1X2 Brier"),
        ("over_2_5", "mais de 2.5"), ("btts", "ambas marcam"),
    ):
        sem, com, ganho, baixo, alto = ganho_com_intervalo(avaliados, metrica)
        print(f"{rotulo:<16}{sem:>11.4f}{com:>11.4f}{ganho:>+9.1%}   "
              f"[{baixo:+.1%}, {alto:+.1%}]")

    ajuste = ForcaEntreLigas()
    ultimo = cruzados[-1]["quando"]
    ajuste.ajustar([
        {**c, "dias_atras": (ultimo - c["quando"]).total_seconds() / 86400}
        for c in cruzados
    ])
    todas = {c["liga_casa"] for c in cruzados} | {c["liga_fora"] for c in cruzados}
    ligas = sorted(todas,
                   key=lambda liga: -(ajuste.fator(liga) or 0))
    print()
    print("FATOR DE CADA LIGA, AO FIM DO PERIODO (1,00 = media das ligas)")
    for liga in ligas:
        fator = ajuste.fator(liga)
        if fator:
            print(f"  {liga:<22}{fator:.2f}")


if __name__ == "__main__":
    main()
