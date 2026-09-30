r"""
A campanha do time na Champions ajuda a prever o TOTAL de gols?

No 1X2 a resposta já foi medida e é não: a força da liga nacional, com o
fator entre ligas, ganhou de toda mistura com a campanha (README, "Liga
nacional, não a campanha na competição"). Mas nos gols ficou um sinal fraco,
com só duas temporadas. Esta ferramenta refaz a conta com cinco, do FotMob
- onde o nome de cada time é o mesmo na liga e na Champions, sem casamento
de nomes no meio.

Compara, jogo a jogo e andando no tempo:

  B    a regra atual: liga nacional + fator entre ligas
  T_K  a mesma divisão de gols entre os dois lados, com o TOTAL misturado ao
       que a campanha na Champions indica, com peso n/(n+K) pela amostra

Rodar (baixa as temporadas uma vez; depois é cache):
    .venv\Scripts\python.exe ferramentas\backtest_campanha_gols.py
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from ferramentas.backtest import Base, _quando
from ferramentas.backtest_entre_ligas import _forca_na_liga, _liga_nacional
from fontes import fonte_fotmob as fotmob
from modelo import modelo_de_gols as previsao
from nucleo.forca_entre_ligas import ForcaEntreLigas

CHAMPIONS = (42, "UEFA Champions League")
LIGAS = [(47, "Premier League"), (87, "Primera Division"), (55, "Serie A"),
         (54, "Bundesliga"), (53, "Ligue 1"), (57, "Eredivisie"),
         (61, "Primeira Liga")]
TEMPORADAS = 5
KS = (4, 8, 16, 32)
EPS = 1e-9


def carregar():
    """Jogos encerrados das cinco temporadas, no formato do backtest."""
    jogos = []
    for liga, nome in [CHAMPIONS, *LIGAS]:
        atual = fotmob.temporada(liga)
        todas = [atual] + [
            fotmob.temporada(liga, qual, encerrada=True)
            for qual in fotmob.temporadas_disponiveis(atual)[1:TEMPORADAS]
        ]
        for dados in todas:
            for p in fotmob.partidas(dados, fotmob.codigo(liga), nome):
                if p["status"] != "FINISHED":
                    continue
                jogos.append({
                    "league": nome, "date": p["utcDate"],
                    "home": p["homeTeam"]["name"], "away": p["awayTeam"]["name"],
                    "home_goals": p["score"]["fullTime"]["home"],
                    "away_goals": p["score"]["fullTime"]["away"],
                })
    return sorted(jogos, key=lambda j: _quando(j["date"]))


def _perdas(lc, lf, gc, gf):
    p = previsao.probabilities(lc, lf)
    saiu = "home_win" if gc > gf else "draw" if gc == gf else "away_win"
    over = gc + gf >= 3
    return {
        "1x2": -math.log(max(p[saiu], EPS)),
        "over_2_5": -math.log(max(p["over_2_5"] if over else 1 - p["over_2_5"], EPS)),
        "over_1_5": -math.log(max(
            p["over_1_5"] if gc + gf >= 2 else 1 - p["over_1_5"], EPS)),
        "btts": -math.log(max(
            p["btts"] if gc > 0 and gf > 0 else 1 - p["btts"], EPS)),
    }


def rodar(jogos):
    """Uma linha por jogo cruzado da Champions, com as perdas de cada regra."""
    base, cruzados, linhas = Base(), [], []
    nome_cl = CHAMPIONS[1]
    for j in jogos:
        quando = _quando(j["date"])
        base.avancar_ate(quando)
        if j["league"] == nome_cl:
            lc_, lf_ = _liga_nacional(base, j["home"]), _liga_nacional(base, j["away"])
            fc = ff = None
            if lc_ and lf_ and lc_ != lf_:
                fc = _forca_na_liga(base, lc_, j["home"], "casa")
                ff = _forca_na_liga(base, lf_, j["away"], "fora")
            if fc and ff:
                medias = base.medias_do_campeonato(nome_cl)
                if not medias:
                    a = base.medias_do_campeonato(lc_)
                    b = base.medias_do_campeonato(lf_)
                    medias = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                lc, lf = fc[0] * ff[1] * medias[0], ff[0] * fc[1] * medias[1]
                fator = ForcaEntreLigas()
                fator.ajustar([
                    {**c, "dias_atras": (quando - c["quando"]).total_seconds() / 86400}
                    for c in cruzados
                ])
                bc, bf = fator.aplicar(lc, lf, lc_, lf_)
                gc, gf = j["home_goals"], j["away_goals"]
                linha = {"B": _perdas(bc, bf, gc, gf)}
                campanha = base.prever(nome_cl, j["home"], j["away"])
                tc = base.times.get((nome_cl, j["home"]))
                tf = base.times.get((nome_cl, j["away"]))
                n = min(tc["casa_peso"] if tc else 0, tf["fora_peso"] if tf else 0)
                for k in KS:
                    if campanha:
                        w = n / (n + k)
                        total = w * sum(campanha) + (1 - w) * (bc + bf)
                        escala = total / (bc + bf)
                        linha[f"T{k}"] = _perdas(bc * escala, bf * escala, gc, gf)
                    else:
                        linha[f"T{k}"] = linha["B"]
                linha["tem_campanha"] = bool(campanha)
                linhas.append(linha)
                cruzados.append({"liga_casa": lc_, "liga_fora": lf_,
                                 "lambda_casa": lc, "lambda_fora": lf,
                                 "gols_casa": gc, "gols_fora": gf, "quando": quando})
        base.registrar(
            j["league"], j["home"], j["away"], j["home_goals"], j["away_goals"]
        )
    return linhas


def ganho(linhas, regra, metrica, reamostras=4000):
    b = np.array([linha["B"][metrica] for linha in linhas])
    c = np.array([linha[regra][metrica] for linha in linhas])
    d = (b - c) / b.mean()
    sorteio = np.random.default_rng(0)
    medias = [d[sorteio.integers(0, len(d), len(d))].mean() for _ in range(reamostras)]
    return d.mean(), *np.percentile(medias, [5, 95])


def main():
    jogos = carregar()
    print(f"{len(jogos)} jogos (Champions + 7 ligas, {TEMPORADAS} temporadas)")
    linhas = rodar(jogos)
    com = [linha for linha in linhas if linha["tem_campanha"]]
    print(f"{len(linhas)} jogos cruzados; {len(com)} com campanha para misturar")
    for titulo, conjunto in (("TODOS", linhas), ("SÓ COM CAMPANHA", com)):
        print(f"\n== {titulo} ({len(conjunto)} jogos), ganho sobre B [IC 90%]")
        for k in KS:
            partes = []
            for metrica in ("over_2_5", "over_1_5", "btts", "1x2"):
                g, lo, hi = ganho(conjunto, f"T{k}", metrica)
                partes.append(f"{metrica} {g:+.1%} [{lo:+.1%},{hi:+.1%}]")
            print(f"  K={k:<3}" + " | ".join(partes))


if __name__ == "__main__":
    from nucleo import registro

    registro.configurar()
    main()
