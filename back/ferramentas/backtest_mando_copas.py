r"""
O mando de campo nas copas: vale o mesmo que na liga?

Hoje o jogo de copa usa a media de gols de mandante e visitante da propria
copa. Em copa o mando se mistura com o chaveamento (no mata-mata o time
melhor costuma decidir em casa; na Copa do Brasil, as primeiras fases sao na
casa do menor), entao essa media pode contar forca como se fosse mando.

Andando no tempo, cada jogo de copa entre times com liga nacional conhecida
e previsto de tres jeitos, todos com o fator entre ligas (como no painel):

  A. hoje: medias de casa/fora da propria copa;
  B. o mando das ligas: a media das medias das ligas nacionais dos dois;
  D. o nivel de gols da copa, dividido na proporcao casa/fora das ligas
     (isola o mando: so ele muda em relacao a A);
  C. A com um fator de mando por tipo de copa (continental / nacional),
     ajustado so nos jogos anteriores daquele tipo.

Dados da BSD, onde o nome do time e o mesmo na liga e na copa.

    .venv\Scripts\python.exe ferramentas\backtest_mando_copas.py
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from ferramentas.backtest import Base, _quando
from ferramentas.backtest_entre_ligas import _forca_na_liga
from fontes import fonte_bsd as bsd
from modelo import modelo_de_gols as previsao
from nucleo.forca_entre_ligas import ForcaEntreLigas

COPAS = [(7, "UEFA Champions League", "continental"),
         (8, "Europa League", "continental"),
         (83, "Conference League", "continental"),
         (32, "Copa Libertadores", "continental"),
         (33, "Copa Sul-Americana", "continental"),
         (35, "Copa do Brasil", "nacional"),
         (39, "Copa da Inglaterra", "nacional"),
         (40, "Copa da Liga Inglesa", "nacional"),
         (41, "Copa do Rei", "nacional"),
         (42, "Copa da Itália", "nacional"),
         (43, "Copa da Alemanha", "nacional"),
         (44, "Copa da França", "nacional")]
LIGAS = [(12, "Championship"), (86, "League One"), (87, "League Two"),
         (38, "Segunda Espanhola"), (100, "Serie B italiana"),
         (94, "Segunda Alemã"), (89, "Ligue 2"), (1, "Premier League"),
         (3, "Primera Division"), (4, "Serie A"),
         (5, "Bundesliga"), (6, "Ligue 1"), (10, "Eredivisie"),
         (2, "Primeira Liga"), (14, "Campeonato Belga"),
         (24, "Campeonato Grego"), (13, "Campeonato Escocês"),
         (11, "Campeonato Turco"), (9, "Campeonato Brasileiro Série A"),
         (34, "Brasileirão Série B"), (85, "Campeonato Argentino"),
         (80, "Campeonato Colombiano"),
         (111, "Campeonato Chileno"),
         (112, "Campeonato Equatoriano")]
TIPO = {nome: tipo for _, nome, tipo in COPAS}
TEMPORADAS = 5
EPS = 1e-9
# Jogos anteriores do tipo antes de o fator de mando (C) valer.
MINIMO_PARA_AJUSTAR = 100


def carregar():
    jogos = []
    for liga, nome in [(i, n) for i, n, _ in COPAS] + LIGAS:
        try:
            atual = bsd.temporada(liga)
            todas = [atual] + [
                bsd.temporada(liga, qual, encerrada=True)
                for qual in bsd.temporadas_disponiveis(atual)[1:TEMPORADAS]
            ]
        except bsd.ErroDaBsd as erro:
            print(f"  sem {nome}: {erro}")
            continue
        for dados in todas:
            for p in bsd.partidas(dados, "X", nome):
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
        if nome == time and liga not in TIPO and acumulado["peso"] > maior:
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
        "p_casa": p["home_win"],
    }


def _fator_de_mando(anteriores):
    """
    h tal que lambda_casa*h e lambda_fora/h acertam, em media, os gols de
    cada lado nos jogos anteriores: h^2 = (gols/esperado em casa) /
    (gols/esperado fora).
    """
    if len(anteriores) < MINIMO_PARA_AJUSTAR:
        return 1.0
    a = np.array(anteriores)
    razao_casa = a[:, 2].sum() / a[:, 0].sum()
    razao_fora = a[:, 3].sum() / a[:, 1].sum()
    return math.sqrt(razao_casa / razao_fora)


def _lambdas(forca_casa, forca_fora, medias, fator, liga_casa, liga_fora):
    lc = forca_casa[0] * forca_fora[1] * medias[0]
    lf = forca_fora[0] * forca_casa[1] * medias[1]
    if liga_casa != liga_fora:
        lc, lf = fator.aplicar(lc, lf, liga_casa, liga_fora)
    return lc, lf


def rodar(jogos):
    base, cruzados, linhas = Base(), [], []
    anteriores = {"continental": [], "nacional": []}
    for j in jogos:
        quando = _quando(j["date"])
        base.avancar_ate(quando)
        tipo = TIPO.get(j["league"])
        if tipo:
            liga_casa = _liga_nacional(base, j["home"])
            liga_fora = _liga_nacional(base, j["away"])
            forca_casa = forca_fora = None
            if liga_casa and liga_fora:
                forca_casa = _forca_na_liga(base, liga_casa, j["home"], "casa")
                forca_fora = _forca_na_liga(base, liga_fora, j["away"], "fora")
            mc = base.medias_do_campeonato(liga_casa) if liga_casa else None
            mf = base.medias_do_campeonato(liga_fora) if liga_fora else None
            if forca_casa and forca_fora and mc and mf:
                das_ligas = ((mc[0] + mf[0]) / 2, (mc[1] + mf[1]) / 2)
                da_copa = base.medias_do_campeonato(j["league"]) or das_ligas
                fator = ForcaEntreLigas()
                fator.ajustar([
                    {**c, "dias_atras":
                     (quando - c["quando"]).total_seconds() / 86400}
                    for c in cruzados
                ])

                gc, gf = j["home_goals"], j["away_goals"]
                contexto = (forca_casa, forca_fora)
                ligas = (fator, liga_casa, liga_fora)
                a_c, a_f = _lambdas(*contexto, da_copa, *ligas)
                b_c, b_f = _lambdas(*contexto, das_ligas, *ligas)
                # D: o nivel de gols da copa, dividido entre casa e fora na
                # proporcao das ligas - so o mando muda em relacao a A.
                total, razao = sum(da_copa), das_ligas[0] / das_ligas[1]
                d_c, d_f = _lambdas(
                    *contexto, (total * razao / (1 + razao), total / (1 + razao)),
                    *ligas,
                )
                h = _fator_de_mando(anteriores[tipo])
                linhas.append({
                    "copa": j["league"], "tipo": tipo, "gc": gc, "gf": gf,
                    "A": _perdas(a_c, a_f, gc, gf),
                    "B": _perdas(b_c, b_f, gc, gf),
                    "C": _perdas(a_c * h, a_f / h, gc, gf),
                    "D": _perdas(d_c, d_f, gc, gf),
                    "h": h, "medias_copa": da_copa, "medias_ligas": das_ligas,
                    "lambdas_A": (a_c, a_f),
                })
                anteriores[tipo].append((a_c, a_f, gc, gf))
                if liga_casa != liga_fora:
                    cruzados.append({
                        "liga_casa": liga_casa, "liga_fora": liga_fora,
                        "lambda_casa": forca_casa[0] * forca_fora[1] * das_ligas[0],
                        "lambda_fora": forca_fora[0] * forca_casa[1] * das_ligas[1],
                        "gols_casa": gc, "gols_fora": gf, "quando": quando,
                    })
        base.registrar(
            j["league"], j["home"], j["away"], j["home_goals"], j["away_goals"]
        )
    return linhas


def _ganho(linhas, regra, metrica="1x2", reamostras=3000):
    """Ganho de `regra` sobre A (hoje), com intervalo de 90% por reamostragem."""
    sem = np.array([linha["A"][metrica] for linha in linhas])
    com = np.array([linha[regra][metrica] for linha in linhas])
    d = (sem - com) / sem.mean()
    sorteio = np.random.default_rng(0)
    medias = [d[sorteio.integers(0, len(d), len(d))].mean() for _ in range(reamostras)]
    baixo, alto = np.percentile(medias, [5, 95])
    return f"{d.mean():+.2%} [{baixo:+.2%}, {alto:+.2%}]"


def main():
    jogos = carregar()
    print(f"{len(jogos)} jogos ({len(COPAS)} copas + {len(LIGAS)} ligas, "
          f"{TEMPORADAS} temporadas)\n")
    linhas = rodar(jogos)
    grupos = [("TODAS", linhas)]
    for tipo in ("continental", "nacional"):
        grupos.append((tipo.upper(), [x for x in linhas if x["tipo"] == tipo]))
    for _, nome, _ in COPAS:
        grupos.append((nome, [x for x in linhas if x["copa"] == nome]))
    for nome, sel in grupos:
        if not sel:
            continue
        gc = np.mean([x["gc"] for x in sel])
        gf = np.mean([x["gf"] for x in sel])
        pa = np.mean([x["A"]["p_casa"] for x in sel])
        vc = np.mean([x["gc"] > x["gf"] for x in sel])
        razao_copa = np.mean([x["medias_copa"][0] / x["medias_copa"][1] for x in sel])
        razao_ligas = np.mean(
            [x["medias_ligas"][0] / x["medias_ligas"][1] for x in sel]
        )
        p_casa_d = np.mean([x["D"]["p_casa"] for x in sel])
        print(
            f"{nome} ({len(sel)} jogos) | gols casa/fora {gc:.2f}/{gf:.2f} | "
            f"mando copa {razao_copa:.2f} x ligas {razao_ligas:.2f} | "
            f"P(casa) prevista {pa:.1%}, saiu {vc:.1%}"
        )
        print(f"    B (mando das ligas) 1X2 {_ganho(sel, 'B')}, "
              f"ambas {_ganho(sel, 'B', 'btts')}")
        print(f"    D (so o mando das ligas) 1X2 {_ganho(sel, 'D')}, "
              f"ambas {_ganho(sel, 'D', 'btts')}, P(casa) {p_casa_d:.1%}")
        print(f"    C (fator por tipo, h final {sel[-1]['h']:.3f}) "
              f"1X2 {_ganho(sel, 'C')}, ambas {_ganho(sel, 'C', 'btts')}")


if __name__ == "__main__":
    from nucleo import registro

    registro.configurar()
    main()
