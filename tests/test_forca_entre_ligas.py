"""
Fator de forca entre ligas - o que faz a Champions deixar de comparar
numeros de reguas diferentes.

O que mais importa testar aqui:

  * sem amostra, nao ha fator e os lambdas passam intactos
  * uma liga cujos times ganham dos de fora mais do que o modelo esperava
    recebe fator MAIOR que a outra - o proprio motivo do modulo existir
  * o ajuste preserva a soma dos lambdas (o total de gols nao muda)
  * jogo entre duas ligas iguais, ou com liga desconhecida, nao muda
"""
import pandas as pd
import pytest

from modelo import modelo_de_gols as previsao
from nucleo.forca_entre_ligas import JOGOS_MINIMOS_PARA_AJUSTAR, ForcaEntreLigas


def _partida(liga_casa, liga_fora, gc, gf, lambda_casa=1.4, lambda_fora=1.1,
             dias_atras=30):
    return {"liga_casa": liga_casa, "liga_fora": liga_fora,
            "lambda_casa": lambda_casa, "lambda_fora": lambda_fora,
            "gols_casa": gc, "gols_fora": gf, "dias_atras": dias_atras}


def _forte_contra_fraca(n=60):
    """
    A modelagem sem fator acha os dois lados iguais (mesmos lambdas), mas o
    time da Liga Forte faz mais gols e toma menos, jogando em casa ou fora.
    """
    placares_forte = [(2, 0), (3, 1), (2, 1), (1, 0), (1, 1), (2, 2)]
    partidas = []
    for i in range(n):
        gc, gf = placares_forte[i % len(placares_forte)]
        partidas.append(_partida("Liga Forte", "Liga Fraca", gc, gf))
        partidas.append(_partida("Liga Fraca", "Liga Forte", gf, gc))
    return partidas


def test_sem_amostra_nao_ajusta_nem_mexe_nos_lambdas():
    ajuste = ForcaEntreLigas()
    ok = ajuste.ajustar(_forte_contra_fraca()[: JOGOS_MINIMOS_PARA_AJUSTAR - 1])
    assert ok is False
    assert ajuste.ajustado is False
    assert ajuste.fator("Liga Forte") is None
    assert ajuste.aplicar(1.4, 1.1, "Liga Forte", "Liga Fraca") == (1.4, 1.1)


def test_jogos_dentro_da_mesma_liga_nao_contam_como_amostra():
    ajuste = ForcaEntreLigas()
    mesma_liga = [_partida("Liga Forte", "Liga Forte", 2, 0) for _ in range(100)]
    assert ajuste.ajustar(mesma_liga) is False


def test_liga_que_vence_as_de_fora_recebe_fator_maior():
    ajuste = ForcaEntreLigas()
    assert ajuste.ajustar(_forte_contra_fraca()) is True
    assert ajuste.fator("Liga Forte") > 1.0 > ajuste.fator("Liga Fraca")


def test_ajuste_favorece_a_liga_forte_e_preserva_a_soma():
    ajuste = ForcaEntreLigas()
    ajuste.ajustar(_forte_contra_fraca())

    casa, fora = ajuste.aplicar(1.4, 1.1, "Liga Forte", "Liga Fraca")
    assert casa > 1.4
    assert fora < 1.1
    assert casa + fora == pytest.approx(2.5)

    # Invertendo o mando, o favorecido continua sendo o time da Liga Forte.
    casa, fora = ajuste.aplicar(1.4, 1.1, "Liga Fraca", "Liga Forte")
    assert casa < 1.4
    assert fora > 1.1
    assert casa + fora == pytest.approx(2.5)


def test_liga_desconhecida_ou_repetida_passa_intacta():
    ajuste = ForcaEntreLigas()
    ajuste.ajustar(_forte_contra_fraca())
    assert ajuste.aplicar(1.4, 1.1, "Liga Forte", "Liga Nova") == (1.4, 1.1)
    assert ajuste.aplicar(1.4, 1.1, "Liga Forte", "Liga Forte") == (1.4, 1.1)


def test_amostra_extrema_nao_explode():
    """So vitorias de goleada de um lado: a ridge tem que segurar o fator."""
    ajuste = ForcaEntreLigas()
    goleadas = [_partida("Liga Forte", "Liga Fraca", 6, 0) for _ in range(40)]
    assert ajuste.ajustar(goleadas) is True
    assert 1.0 < ajuste.fator("Liga Forte") < 5.0


# --------------------------------------------------------------------------
# Dentro de build_predictions
# --------------------------------------------------------------------------


def _linha(nome, liga, jogos=40):
    return {
        "team": nome, "league": liga,
        "games_eff": jogos, "home_games_eff": jogos / 2,
        "away_games_eff": jogos / 2,
        "home_gf_per_game": 1.5, "away_gf_per_game": 1.1,
        "home_attack_strength": 1.0, "home_defense_strength": 1.0,
        "away_attack_strength": 1.0, "away_defense_strength": 1.0,
    }


def _jogo(competicao):
    return {
        "id": 1, "utcDate": "2026-10-01T19:00:00Z",
        "homeTeam": {"name": "Time Fraco"}, "awayTeam": {"name": "Time Forte"},
        "competition": {"code": "CL", "name": competicao},
    }


def _prever(competicao, ajuste):
    times = pd.DataFrame([
        _linha("Time Fraco", "Liga Fraca"),
        _linha("Time Forte", "Liga Forte"),
    ])
    previsoes, _ = previsao.build_predictions(
        times, [_jogo(competicao)], {competicao: {"matches": 200}},
        forca_entre_ligas=ajuste,
    )
    return previsoes[0]


def test_champions_entre_ligas_diferentes_usa_o_fator():
    ajuste = ForcaEntreLigas()
    ajuste.ajustar(_forte_contra_fraca())

    sem = _prever("UEFA Champions League", None)
    com = _prever("UEFA Champions League", ajuste)

    assert com["away_win"] > sem["away_win"]
    assert com["lambda_home"] + com["lambda_away"] == pytest.approx(
        sem["lambda_home"] + sem["lambda_away"]
    )
    assert com["fator_liga_visitante"] > 1.0 > com["fator_liga_casa"]
    assert "ajustado pela força de cada liga" in com["confidence_text"]
    assert sem["fator_liga_casa"] is None


def test_fator_nao_entra_fora_dos_torneios_continentais():
    ajuste = ForcaEntreLigas()
    ajuste.ajustar(_forte_contra_fraca())

    p = _prever("Amistoso Qualquer", ajuste)
    assert p["fator_liga_casa"] is None
    sem = _prever("Amistoso Qualquer", None)
    assert p["lambda_home"] == pytest.approx(sem["lambda_home"])
