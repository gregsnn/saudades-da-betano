"""Os gols esperados do jogo de liga (modelo/modelo_de_gols/na_liga.py)."""

import math
from datetime import timedelta

import pandas as pd
import pytest

from modelo.modelo_de_gols import na_liga
from nucleo.forca_mle import ForcaPorMaximaVerossimilhanca


class Forcas:
    """Um ajuste pronto: time -> (ataque, defesa, jogos)."""

    def __init__(self, **times):
        self.times = times

    def forca(self, time):
        return self.times[time][:2] if time in self.times else None

    def jogos(self, time):
        return self.times[time][2] if time in self.times else 0.0


IGUAIS = Forcas(A=(1.0, 1.0, 30), B=(1.0, 1.0, 30))
A_MELHOR = Forcas(A=(1.4, 0.8, 30), B=(0.9, 1.1, 30))
BASE = (1.6, 1.3)


def test_times_iguais_ficam_perto_da_media_da_liga():
    casa, fora = na_liga.gols_na_liga("A", "B", BASE, IGUAIS)
    assert casa == pytest.approx(BASE[0], rel=0.03)
    assert fora == pytest.approx(BASE[1], rel=0.03)


def test_o_nivel_do_momento_multiplica_os_dois_lados():
    normal = na_liga.gols_na_liga("A", "B", BASE, A_MELHOR)
    em_alta = na_liga.gols_na_liga("A", "B", BASE, A_MELHOR, nivel=1.05)
    assert em_alta == pytest.approx([1.05 * x for x in normal])


def test_time_fora_do_ajuste_nao_tem_conta():
    assert na_liga.gols_na_liga("A", "Z", BASE, A_MELHOR) is None
    assert na_liga.gols_na_liga("A", "B", BASE, None) is None


def test_pouca_amostra_puxa_para_a_media():
    novo = Forcas(A=(1.4, 0.8, 1), B=(0.9, 1.1, 1))
    com_muita = na_liga.gols_na_liga("A", "B", BASE, A_MELHOR)
    com_pouca = na_liga.gols_na_liga("A", "B", BASE, novo)
    assert BASE[0] * 0.95 < com_pouca[0] < com_muita[0]


def test_os_chutes_a_gol_entram_so_com_amostra_dos_dois():
    so_gols = na_liga.gols_na_liga("A", "B", BASE, IGUAIS)
    com_chutes = na_liga.gols_na_liga("A", "B", BASE, IGUAIS, A_MELHOR)
    curta = Forcas(A=(1.4, 0.8, 30), B=(0.9, 1.1, 3))
    assert com_chutes[0] - com_chutes[1] > so_gols[0] - so_gols[1]
    assert na_liga.gols_na_liga("A", "B", BASE, IGUAIS, curta) == so_gols


AGORA = pd.Timestamp("2026-12-01", tz="UTC")


def _jogos(liga, quantos, gols, dias):
    return [{"venue": "Home", "league": liga, "gf": gols, "ga": 0,
             "date": AGORA - timedelta(days=dias)} for _ in range(quantos)]


def test_nivel_sobe_quando_as_ligas_juntas_marcam_mais():
    recentes = pd.DataFrame(_jogos("X", 500, 3, 5) + _jogos("Y", 500, 3, 5))
    nivel = na_liga.nivel_do_momento(
        recentes, {"X": (1.5, 1.0), "Y": (1.5, 1.0)}, AGORA)
    assert 1.05 < nivel < 1.2          # 20% a mais, seguro pelos ficticios


def test_nivel_com_poucos_jogos_antigos_ou_de_copa_fica_em_um():
    bases = {"X": (1.5, 1.0), "UEFA Champions League": (1.5, 1.0)}
    poucos = pd.DataFrame(_jogos("X", 5, 6, 5))
    assert na_liga.nivel_do_momento(poucos, bases, AGORA) == pytest.approx(1, abs=0.01)
    copa = pd.DataFrame(_jogos("UEFA Champions League", 900, 6, 5))
    assert na_liga.nivel_do_momento(copa, bases, AGORA) == 1.0


def _temporada(times, forte):
    """Todos contra todos, com o `forte` finalizando muito mais."""
    hoje = pd.Timestamp.now(tz="UTC").date()
    return [{"liga": "X", "data": hoje - timedelta(days=i % 200), "casa": c, "fora": f,
             "chutes_gol_casa": 9 if c == forte else 4,
             "chutes_gol_fora": 8 if f == forte else 3}
            for i, (c, f) in enumerate(
                (c, f) for c in times for f in times if c != f)]


def test_forca_dos_chutes_acha_quem_finaliza_mais():
    times = [f"Clube {x}" for x in "ABCDEFGHI"]
    linhas = _temporada(times, "Clube A")
    sem_numero = {**linhas[0], "chutes_gol_casa": None}
    forcas = na_liga.ajustar_forcas_dos_chutes(
        [*linhas, sem_numero, {**linhas[0], "liga": "Outra"}], {"X": set(times)})
    assert set(forcas) == {"X"}
    assert forcas["X"].forca("Clube A")[0] > 1.4 * forcas["X"].forca("Clube B")[0]
    assert na_liga.ajustar_forcas_dos_chutes(None, {"X": set(times)}) == {}


def test_o_ajuste_conta_os_jogos_com_o_peso_da_idade():
    times = "ABCDEFGHI"
    partidas = [{"casa": c, "fora": f, "gols_casa": 1, "gols_fora": 1,
                 "base_casa": 1.0, "base_fora": 1.0, "dias_atras": 365.0}
                for c in times for f in times if c != f]
    ajuste = ForcaPorMaximaVerossimilhanca(meia_vida=365)
    assert ajuste.jogos("A") == 0.0
    assert ajuste.ajustar(partidas)
    assert ajuste.jogos("A") == pytest.approx(16 * 0.5)
    assert ajuste.jogos("Z") == 0.0
    assert math.isclose(ajuste.forca("A")[0], ajuste.forca("B")[0], rel_tol=1e-3)
