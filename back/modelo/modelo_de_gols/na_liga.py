"""
Os gols esperados de um jogo entre dois times da mesma liga.

Duas forcas de cada time, as duas corrigidas pelo adversario (nucleo.
forca_mle): a dos gols e, onde ha estatistica, a dos chutes a gol. O chute e
muito mais frequente que o gol, e por isso diz antes quem esta melhor. Cada
uma vale mais para a DIFERENCA entre os dois lados (quem ganha) do que para a
SOMA (quantos gols saem), e os pesos abaixo dizem quanto.

E o nivel de gols do momento: em 2026/27 saem 3,0 gols por jogo onde saiam
2,8, em quase toda liga ao mesmo tempo. A media de cada liga, com meia-vida de
um ano, demora a ver isso; todas as ligas juntas veem em poucas semanas.

Medido andando no tempo em 17 ligas (ferramentas/backtest_na_liga.py), os
pesos ajustados ate 06/2025 e a nota nos 8.633 jogos seguintes, contra a v9:

    log loss      v9       v10
    placar        2,9216   2,9106
    1X2           1,0056   0,9986
    mais de 2,5   0,6795   0,6771
    gols por jogo previstos 2,69 -> 2,76, e sairam 2,81

O xG no lugar ou ao lado dos chutes nao ganhou nada (2.384 jogos).
"""

import math
from typing import NamedTuple

import pandas as pd

from modelo.modelo_de_gols.ligas import COMPETICOES_CONTINENTAIS
from nucleo import nomes_de_times as nomes
from nucleo import opcoes
from nucleo.forca_mle import ForcaPorMaximaVerossimilhanca


class Pesos(NamedTuple):
    """Quanto entra de cada forca (em log) na soma e na diferenca dos gols."""

    soma: float
    soma_gols: float
    soma_chutes: float
    mando: float
    diferenca_gols: float
    diferenca_chutes: float


SO_GOLS = Pesos(-0.003, 0.626, 0.0, -0.010, 1.168, 0.0)
GOLS_E_CHUTES = Pesos(-0.014, 0.357, 0.561, -0.007, 0.627, 0.799)

# A forca de um time com esta amostra (em jogos com peso) vale metade.
JOGOS_PARA_MEIA_FORCA = 10
# Com menos jogos com chute a gol que isto, o time fica so com a dos gols.
JOGOS_COM_CHUTES = 5

# O nivel do momento: a meia-vida dele, e os jogos ficticios "no normal" que
# o seguram em 1 enquanto ha pouco jogo recente.
MEIA_VIDA_DO_NIVEL = 45
JOGOS_NO_NORMAL = 1000


def ajustar_forcas_dos_chutes(historico, times_por_liga):
    """
    {liga: forcas} pelos chutes a gol das planilhas e da BSD (`historico`, as
    linhas de fonte_football_data_uk), com os nossos nomes de time.
    `times_por_liga`: liga -> os nossos times.
    """
    por_liga: dict = {}
    for linha in historico or []:
        if (linha["liga"] in times_por_liga
                and linha.get("chutes_gol_casa") is not None
                and linha.get("chutes_gol_fora") is not None):
            por_liga.setdefault(linha["liga"], []).append(linha)
    hoje = pd.Timestamp.now(tz="UTC").date()
    saida = {}
    for liga, linhas in por_liga.items():
        mapa = nomes.mapear({x[lado] for x in linhas for lado in ("casa", "fora")},
                            times_por_liga[liga])[0]
        linhas = [x for x in linhas if x["casa"] in mapa and x["fora"] in mapa]
        pesos = [0.5 ** (max((hoje - x["data"]).days, 0) / opcoes.MEIA_VIDA_EM_DIAS)
                 for x in linhas]
        bases = [sum(p * x[c] for p, x in zip(pesos, linhas, strict=True))
                 / (sum(pesos) or 1) for c in ("chutes_gol_casa", "chutes_gol_fora")]
        if min(bases) <= 0:
            continue
        ajuste = ForcaPorMaximaVerossimilhanca()
        if ajuste.ajustar([
            {"casa": mapa[x["casa"]], "fora": mapa[x["fora"]],
             "gols_casa": x["chutes_gol_casa"], "gols_fora": x["chutes_gol_fora"],
             "base_casa": bases[0], "base_fora": bases[1],
             "dias_atras": max((hoje - x["data"]).days, 0)} for x in linhas
        ]):
            saida[liga] = ajuste
    return saida


def nivel_do_momento(games, bases, agora=None):
    """
    Quanto os gols das ultimas semanas passam da media de cada liga, com
    todas as ligas juntas: 1,03 = 3% a mais. As copas ficam de fora. `agora`:
    para medir andando no tempo.
    """
    casa = games[(games["venue"] == "Home") & games["league"].isin(bases)
                 & ~games["league"].isin(COMPETICOES_CONTINENTAIS)]
    agora = agora or pd.Timestamp.now(tz="UTC")
    dias = (agora - casa["date"]).dt.total_seconds() / 86400
    peso = 0.5 ** (dias.clip(lower=0) / MEIA_VIDA_DO_NIVEL)
    normal = casa["league"].map({liga: sum(base) for liga, base in bases.items()})
    if not peso.sum():
        return 1.0
    ficticios = JOGOS_NO_NORMAL * float((peso * normal).sum() / peso.sum())
    return float((peso * (casa["gf"] + casa["ga"])).sum() + ficticios) / float(
        (peso * normal).sum() + ficticios)


def _soma_e_diferenca(ajuste, casa, fora):
    """As duas forcas do confronto, em log, encolhidas pela amostra de cada um."""
    def do_time(nome):
        n = ajuste.jogos(nome)
        ataque, defesa = ajuste.forca(nome)
        parte = n / (n + JOGOS_PARA_MEIA_FORCA)
        return parte * math.log(ataque), parte * math.log(defesa)

    ataque_casa, defesa_casa = do_time(casa)
    ataque_fora, defesa_fora = do_time(fora)
    da_casa, de_fora = ataque_casa + defesa_fora, ataque_fora + defesa_casa
    return (da_casa + de_fora) / 2, (da_casa - de_fora) / 2


def gols_na_liga(casa, fora, base, dos_gols, dos_chutes=None, nivel=1.0):
    """
    Os gols esperados de cada lado, ou None se um dos times nao esta no
    ajuste da liga (`dos_gols`). `base`: a media de gols do mandante e do
    visitante na liga.
    """
    if dos_gols is None or not (dos_gols.forca(casa) and dos_gols.forca(fora)):
        return None
    pesos, soma_chutes, diferenca_chutes = SO_GOLS, 0.0, 0.0
    if dos_chutes is not None and min(
            dos_chutes.jogos(casa), dos_chutes.jogos(fora)) > JOGOS_COM_CHUTES:
        pesos = GOLS_E_CHUTES
        soma_chutes, diferenca_chutes = _soma_e_diferenca(dos_chutes, casa, fora)
    soma_gols, diferenca_gols = _soma_e_diferenca(dos_gols, casa, fora)
    soma = (pesos.soma + pesos.soma_gols * soma_gols
            + pesos.soma_chutes * soma_chutes)
    diferenca = (pesos.mando + pesos.diferenca_gols * diferenca_gols
                 + pesos.diferenca_chutes * diferenca_chutes)
    return (base[0] * nivel * math.exp(soma + diferenca),
            base[1] * nivel * math.exp(soma - diferenca))
