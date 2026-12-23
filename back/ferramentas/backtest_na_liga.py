r"""
Os gols esperados dos jogos de liga (modelo_de_gols/na_liga.py), andando no
tempo: toda semana refaz as forcas com o que se sabia e preve a seguinte.

Usa so o que ja esta em cache/ (as temporadas da BSD e as planilhas), sem
internet. Mostra, antes e depois de 07/2025 (os pesos foram ajustados com a
primeira parte), o log loss contra a media de cada liga e os gols previstos.

Rodar (cerca de um minuto):
    .venv\Scripts\python.exe ferramentas\backtest_na_liga.py
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fontes import fonte_football_data_uk as planilhas
from modelo import modelo_de_gols as previsao
from modelo.modelo_de_gols import na_liga
from nucleo import opcoes
from nucleo.forca_mle import ForcaPorMaximaVerossimilhanca

LIGAS = {
    1: "Premier League", 3: "Primera Division", 4: "Serie A", 5: "Bundesliga",
    6: "Ligue 1", 2: "Primeira Liga", 10: "Eredivisie", 12: "Championship",
    9: "Campeonato Brasileiro Série A", 11: "Campeonato Turco",
    14: "Campeonato Belga", 13: "Campeonato Escocês", 24: "Campeonato Grego",
    85: "Campeonato Argentino", 18: "MLS", 17: "Campeonato Saudita",
    19: "Campeonato Mexicano", 20: "Campeonato Mexicano",
}
SEMANA = pd.Timedelta(days=7)
COMECO = pd.Timestamp("2023-07-03", tz="UTC")
CORTE = pd.Timestamp("2025-07-01", tz="UTC")
# Mais velho que isto, o jogo sai (a atual e as duas temporadas anteriores).
JANELA = pd.Timedelta(days=3 * 365)
MERCADOS = ("home_win", "draw", "away_win", "over_1_5", "over_2_5", "over_3_5",
            "btts", "home_scores", "away_scores")


def jogos_do_cache():
    """Os jogos encerrados das ligas, com os chutes a gol de quem os tem."""
    linhas = []
    for liga, nome in LIGAS.items():
        for arquivo in opcoes.CACHE_DA_BSD.glob(f"{liga}_*.json"):
            for j in json.loads(arquivo.read_text(encoding="utf-8"))["jogos"]:
                if j["status"] == "finished" and j["home_score"] is not None:
                    linhas.append({
                        "id": j["id"], "liga": nome,
                        "data": pd.Timestamp(j["event_date"]).tz_convert("UTC"),
                        "casa": j["home_team"], "fora": j["away_team"],
                        "gc": j["home_score"], "gf": j["away_score"]})
    jogos = pd.DataFrame(linhas).drop_duplicates("id").sort_values("data")
    achadas = planilhas.casar_com_previsoes(
        [{"fixture_id": j.id, "league": j.liga, "utc_date": j.data.isoformat(),
          "home": j.casa, "away": j.fora} for j in jogos.itertuples()],
        planilhas.carregar(temporadas=(2022, 2023, 2024, 2025, 2026)))
    for lado in ("casa", "fora"):
        jogos[f"chutes_{lado}"] = [
            achadas.get(i, {}).get(f"chutes_gol_{lado}") for i in jogos["id"]]
    return jogos.reset_index(drop=True)


def _ajuste(antes, coluna_casa, coluna_fora, dias):
    """A base da liga e as forcas por uma estatistica (gols ou chutes a gol)."""
    tem = (antes[coluna_casa].notna() & antes[coluna_fora].notna()).to_numpy()
    if not tem.any():
        return None, None
    usados, dias = antes[tem], dias[tem]
    pesos = 0.5 ** (dias / opcoes.MEIA_VIDA_EM_DIAS)
    base = (np.average(usados[coluna_casa], weights=pesos),
            np.average(usados[coluna_fora], weights=pesos))
    ajuste = ForcaPorMaximaVerossimilhanca()
    pronto = ajuste.ajustar([
        {"casa": c, "fora": f, "gols_casa": a, "gols_fora": b, "base_casa": base[0],
         "base_fora": base[1], "dias_atras": d}
        for c, f, a, b, d in zip(usados["casa"], usados["fora"], usados[coluna_casa],
                                 usados[coluna_fora], dias, strict=True)])
    return base, ajuste if pronto else None


def prever_a_liga(jogos):
    """Os gols esperados (sem o nivel do momento) e a base, jogo a jogo."""
    saida = []
    for semana in pd.date_range(COMECO, jogos["data"].max(), freq=SEMANA):
        da_vez = jogos[(jogos["data"] >= semana) & (jogos["data"] < semana + SEMANA)]
        antes = jogos[(jogos["data"] < semana) & (jogos["data"] >= semana - JANELA)]
        if da_vez.empty or antes.empty:
            continue
        dias = ((semana - antes["data"]).dt.total_seconds() / 86400).to_numpy()
        base, dos_gols = _ajuste(antes, "gc", "gf", dias)
        _, dos_chutes = _ajuste(antes, "chutes_casa", "chutes_fora", dias)
        for j in da_vez.itertuples():
            gols = na_liga.gols_na_liga(j.casa, j.fora, base, dos_gols, dos_chutes)
            if gols:
                saida.append({"id": j.id, "semana": semana, "liga": j.liga,
                              "gc": j.gc, "gf": j.gf, "base_casa": base[0],
                              "base_fora": base[1], "lc": gols[0], "lf": gols[1]})
    return pd.DataFrame(saida)


def com_o_nivel(previstos, jogos):
    """Multiplica pelos gols do momento, com as bases de cada semana."""
    quadro = jogos.rename(columns={"data": "date", "liga": "league", "gc": "gf",
                                   "gf": "ga"}).assign(venue="Home")
    niveis = {}
    for semana, grupo in previstos.groupby("semana"):
        bases = grupo.groupby("liga")[["base_casa", "base_fora"]].first()
        antes = quadro[(quadro["date"] < semana) & (quadro["date"] > semana - JANELA)]
        niveis[semana] = na_liga.nivel_do_momento(
            antes, {liga: tuple(b) for liga, b in zip(
                bases.index, bases.to_numpy(), strict=True)}, semana)
    nivel = previstos["semana"].map(niveis)
    return previstos.assign(lc=previstos["lc"] * nivel, lf=previstos["lf"] * nivel)


def perdas(previstos):
    """O log loss de cada mercado no modelo e na media da liga (base x base)."""
    linhas = []
    for j in previstos.itertuples():
        do_modelo = previsao.probabilities(j.lc, j.lf)
        da_liga = previsao.probabilities(j.base_casa, j.base_fora)
        linha = {}
        for m in MERCADOS:
            saiu = previsao.VERIFICADORES[m](j.gc, j.gf, None, None)
            linha[m] = -np.log(do_modelo[m] if saiu else 1 - do_modelo[m])
            linha[f"{m}_liga"] = -np.log(da_liga[m] if saiu else 1 - da_liga[m])
        linhas.append(linha)
    return pd.DataFrame(linhas, index=previstos.index)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    jogos = jogos_do_cache()
    with ProcessPoolExecutor(6) as varios:
        previstos = pd.concat(varios.map(
            prever_a_liga, [g for _, g in jogos.groupby("liga")]), ignore_index=True)
    previstos = com_o_nivel(previstos, jogos)
    if len(sys.argv) > 1:
        previstos.to_csv(sys.argv[1], index=False)
    perda = perdas(previstos)
    depois = previstos["semana"] >= CORTE
    for titulo, parte in (("antes de 07/2025", ~depois), ("depois", depois)):
        p = previstos[parte]
        print(f"\n{titulo}: {len(p)} jogos, "
              f"{(p['lc'] + p['lf']).mean():.2f} gols previstos, "
              f"{(p['gc'] + p['gf']).mean():.2f} aconteceram")
        for m in MERCADOS:
            modelo, liga = perda[m][parte].mean(), perda[f"{m}_liga"][parte].mean()
            print(f"  {m:12} {modelo:.4f}   média da liga {liga:.4f}   "
                  f"ganho {100 * (1 - modelo / liga):+.2f}%")


if __name__ == "__main__":
    main()
