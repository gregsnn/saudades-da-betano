r"""
O fator entre ligas nas três copas europeias, com cinco temporadas.

Andando no tempo, cada jogo cruzado da Champions, da Europa League e da
Conference League é previsto pela força de cada time na liga nacional
dele: sem fator, com o fator ajustado só nos jogos cruzados anteriores da
Champions, e com o fator ajustado nos das três copas. Dados do FotMob,
onde o nome do time é o mesmo na liga e na copa.

Rodar (baixa as temporadas uma vez; depois é cache):
    .venv\Scripts\python.exe ferramentas\backtest_fator_copas.py
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from ferramentas.backtest import Base, _quando
from ferramentas.backtest_entre_ligas import _forca_na_liga
from fontes import fonte_fotmob as fotmob
from modelo import modelo_de_gols as previsao
from nucleo.forca_entre_ligas import ForcaEntreLigas

COPAS = [(42, "UEFA Champions League"), (73, "Europa League"),
         (10216, "Conference League")]
LIGAS = [(47, "Premier League"), (87, "Primera Division"), (55, "Serie A"),
         (54, "Bundesliga"), (53, "Ligue 1"), (57, "Eredivisie"),
         (61, "Primeira Liga"), (40, "Campeonato Belga"),
         (135, "Campeonato Grego"), (64, "Campeonato Escocês"),
         (71, "Campeonato Turco")]
NOMES_DAS_COPAS = {nome for _, nome in COPAS}
TEMPORADAS = 5
EPS = 1e-9


def carregar():
    jogos = []
    for liga, nome in COPAS + LIGAS:
        atual = fotmob.temporada(liga)
        todas = [atual] + [
            fotmob.temporada(liga, qual, encerrada=True)
            for qual in fotmob.temporadas_disponiveis(atual)[1:TEMPORADAS]
        ]
        for dados in todas:
            for p in fotmob.partidas(dados, "X", nome):
                if p["status"] == "FINISHED":
                    jogos.append({
                        "league": nome, "date": p["utcDate"],
                        "home": p["homeTeam"]["name"], "away": p["awayTeam"]["name"],
                        "home_goals": p["score"]["fullTime"]["home"],
                        "away_goals": p["score"]["fullTime"]["away"],
                    })
    return sorted(jogos, key=lambda j: _quando(j["date"]))


def _liga_nacional(base, time):
    melhor, maior = None, 0.0
    for (liga, nome), acumulado in base.times.items():
        if nome == time and liga not in NOMES_DAS_COPAS and acumulado["peso"] > maior:
            melhor, maior = liga, acumulado["peso"]
    return melhor


def _perdas(lambda_casa, lambda_fora, gols_casa, gols_fora):
    p = previsao.probabilities(lambda_casa, lambda_fora)
    saiu = ("home_win" if gols_casa > gols_fora
            else "draw" if gols_casa == gols_fora else "away_win")
    ambas = gols_casa > 0 and gols_fora > 0
    return {
        "1x2": -math.log(max(p[saiu], EPS)),
        "btts": -math.log(max(p["btts"] if ambas else 1 - p["btts"], EPS)),
    }


def rodar(jogos):
    base, so_champions, das_tres, linhas = Base(), [], [], []
    for j in jogos:
        quando = _quando(j["date"])
        base.avancar_ate(quando)
        if j["league"] in NOMES_DAS_COPAS:
            liga_casa = _liga_nacional(base, j["home"])
            liga_fora = _liga_nacional(base, j["away"])
            forca_casa = forca_fora = None
            if liga_casa and liga_fora and liga_casa != liga_fora:
                forca_casa = _forca_na_liga(base, liga_casa, j["home"], "casa")
                forca_fora = _forca_na_liga(base, liga_fora, j["away"], "fora")
            if forca_casa and forca_fora:
                medias = base.medias_do_campeonato(j["league"])
                if not medias:
                    mc = base.medias_do_campeonato(liga_casa)
                    mf = base.medias_do_campeonato(liga_fora)
                    medias = ((mc[0] + mf[0]) / 2, (mc[1] + mf[1]) / 2)
                lc = forca_casa[0] * forca_fora[1] * medias[0]
                lf = forca_fora[0] * forca_casa[1] * medias[1]
                gc, gf = j["home_goals"], j["away_goals"]
                linha = {"copa": j["league"], "sem": _perdas(lc, lf, gc, gf)}
                for rotulo, amostra in (("so_champions", so_champions),
                                        ("tres_copas", das_tres)):
                    fator = ForcaEntreLigas()
                    fator.ajustar([
                        {**c, "dias_atras":
                         (quando - c["quando"]).total_seconds() / 86400}
                        for c in amostra
                    ])
                    linha[rotulo] = _perdas(
                        *fator.aplicar(lc, lf, liga_casa, liga_fora), gc, gf
                    )
                linhas.append(linha)
                registro = {"liga_casa": liga_casa, "liga_fora": liga_fora,
                            "lambda_casa": lc, "lambda_fora": lf,
                            "gols_casa": gc, "gols_fora": gf, "quando": quando}
                das_tres.append(registro)
                if j["league"] == "UEFA Champions League":
                    so_champions.append(registro)
        base.registrar(
            j["league"], j["home"], j["away"], j["home_goals"], j["away_goals"]
        )
    return linhas


def _ganho(linhas, regra, metrica, reamostras=3000):
    sem = np.array([linha["sem"][metrica] for linha in linhas])
    com = np.array([linha[regra][metrica] for linha in linhas])
    d = (sem - com) / sem.mean()
    sorteio = np.random.default_rng(0)
    medias = [d[sorteio.integers(0, len(d), len(d))].mean() for _ in range(reamostras)]
    baixo, alto = np.percentile(medias, [5, 95])
    return f"{d.mean():+.1%} [{baixo:+.1%}, {alto:+.1%}]"


def main():
    jogos = carregar()
    print(f"{len(jogos)} jogos (3 copas + {len(LIGAS)} ligas, {TEMPORADAS} temporadas)")
    linhas = rodar(jogos)
    for copa in [*sorted(NOMES_DAS_COPAS), None]:
        sel = [linha for linha in linhas if copa is None or linha["copa"] == copa]
        if not sel:
            continue
        print(
            f"{copa or 'TODAS'} ({len(sel)} jogos) | só Champions: 1X2 "
            f"{_ganho(sel, 'so_champions', '1x2')} | as três: 1X2 "
            f"{_ganho(sel, 'tres_copas', '1x2')}, ambas "
            f"{_ganho(sel, 'tres_copas', 'btts')}"
        )


if __name__ == "__main__":
    from nucleo import registro

    registro.configurar()
    main()
