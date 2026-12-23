"""
O acompanhamento ao vivo - de leitura em leitura da API, o que mudou.

O que mais importa testar aqui:

  * um jogo inteiro, leitura por leitura, gera os eventos certos na ordem
    certa: comecou, gol, intervalo, 2o tempo, fim
  * ligar o monitor com o jogo rolando NAO inventa eventos de gol
  * o minuto sai do relogio quando a API nao manda
  * gol anulado volta o placar sem quebrar nada
  * o monitor sabe quando dormir e quando o dia acabou
  * a aba existe no painel e o arquivo que ela le tem o formato certo
"""
import json
from datetime import UTC, datetime, timedelta

import pytest

from modelo.acompanhamento import Acompanhamento, minuto
from nucleo import opcoes
from servidor import leitura_ao_vivo as acompanhar

INICIO = datetime(2026, 10, 3, 19, 0, tzinfo=UTC)
PREVISOES = {
    1: {"casa": "Time A", "fora": "Time B", "liga": "Liga X",
        "data": "2026-10-03T19:00:00Z", "lambda_casa": 1.6, "lambda_fora": 1.1},
}


def _partida(status, casa=0, fora=0, meio=None, minuto_api=None, id_=1):
    partida = {
        "id": id_, "utcDate": "2026-10-03T19:00:00Z", "status": status,
        "score": {"fullTime": {"home": casa, "away": fora},
                  "halfTime": {"home": meio[0], "away": meio[1]} if meio
                  else {"home": None, "away": None}},
    }
    if minuto_api is not None:
        partida["minute"] = minuto_api
    return partida


def _ler(acomp, partida, minutos):
    agora = INICIO + timedelta(minutes=minutos)
    return [e for _, e in acomp.atualizar([partida], PREVISOES, {}, agora)]


def test_jogo_inteiro_gera_os_eventos_na_ordem():
    a = Acompanhamento()
    assert _ler(a, _partida("TIMED"), -30) == []
    assert [e["tipo"] for e in _ler(a, _partida("IN_PLAY"), 1)] == ["inicio"]

    gol = _ler(a, _partida("IN_PLAY", 1, 0), 23)
    assert [e["tipo"] for e in gol] == ["gol_casa"]
    assert gol[0]["minuto"] == "23'"
    assert gol[0]["placar"] == [1, 0]

    # Gol e apito do intervalo na mesma leitura: nessa ordem.
    meio = _ler(a, _partida("PAUSED", 1, 1), 48)
    assert [e["tipo"] for e in meio] == ["gol_fora", "intervalo"]

    volta = _ler(a, _partida("IN_PLAY", 1, 1), 63)
    assert [e["tipo"] for e in volta] == ["segundo_tempo"]
    # Dez minutos depois do reinicio: 55'.
    _ler(a, _partida("IN_PLAY", 1, 1), 73)
    assert a.jogos["1"]["minuto"] == "55'"

    fim = _ler(a, _partida("FINISHED", 2, 1), 112)
    assert [e["tipo"] for e in fim] == ["gol_casa", "fim"]

    estado = a.jogos["1"]
    assert estado["placar"] == [2, 1]
    assert estado["placar_1t"] == [1, 1]
    # Encerrado: a chance vira o que aconteceu.
    assert estado["agora"]["home_win"] == 1.0
    assert estado["agora"]["over_2_5"] == 1.0
    assert estado["agora"]["over_3_5"] == 0.0
    assert estado["agora"]["ht_draw"] == 1.0 and estado["agora"]["ht_over_1_5"] == 1.0


def test_chance_de_agora_reage_ao_gol():
    a = Acompanhamento()
    _ler(a, _partida("IN_PLAY"), 1)
    antes = a.jogos["1"]["antes"]["home_win"]
    _ler(a, _partida("IN_PLAY", 1, 0), 30)
    assert a.jogos["1"]["agora"]["home_win"] > antes
    assert a.jogos["1"]["agora"]["over_2_5"] > a.jogos["1"]["antes"]["over_2_5"] - 0.2


def test_monitor_ligado_no_meio_do_jogo_nao_inventa_gols():
    a = Acompanhamento()
    eventos = _ler(a, _partida("IN_PLAY", 2, 1, meio=(1, 0)), 80)
    assert [e["tipo"] for e in eventos] == ["acompanhando"]
    estado = a.jogos["1"]
    assert estado["placar"] == [2, 1]
    # 80 minutos depois do inicio marcado ja e segundo tempo.
    assert estado["fase"] == "2t"
    assert estado["placar_1t"] == [1, 0]
    # E a leitura seguinte, sem gol novo, nao gera evento.
    assert _ler(a, _partida("IN_PLAY", 2, 1, meio=(1, 0)), 81) == []


def test_gol_anulado_volta_o_placar_sem_evento():
    a = Acompanhamento()
    _ler(a, _partida("IN_PLAY"), 1)
    _ler(a, _partida("IN_PLAY", 1, 0), 20)
    assert _ler(a, _partida("IN_PLAY", 0, 0), 22) == []
    assert a.jogos["1"]["placar"] == [0, 0]


def test_jogo_sem_previsao_e_ignorado():
    a = Acompanhamento()
    assert _ler(a, _partida("IN_PLAY", id_=999), 10) == []
    assert a.jogos == {}


def test_minuto_do_relogio_e_da_api():
    assert minuto("1t", INICIO, None, INICIO + timedelta(minutes=34)) == ("34'", "34")
    acrescimo = INICIO + timedelta(minutes=47.5)
    assert minuto("1t", INICIO, None, acrescimo) == ("45+2'", "45+2")
    inicio_2t = INICIO + timedelta(minutes=62)
    assert minuto("2t", INICIO, inicio_2t, inicio_2t + timedelta(minutes=48)) == (
        "90+3'", "90+3"
    )
    assert minuto("2t", INICIO, None, INICIO, minuto_da_api=67) == ("67'", "67")
    assert minuto("intervalo", INICIO, None, INICIO)[0] == "Intervalo"


def test_relogio_sem_aviso_da_fonte_para_no_intervalo():
    # A fonte nao mandou minuto nem avisou do intervalo: passou de 45+6 no
    # relogio, a tela diz Intervalo (e o modelo conta 45+2), e nao 45+12.
    aos = lambda minutos: INICIO + timedelta(minutes=minutos)  # noqa: E731
    assert minuto("1t", INICIO, None, aos(50)) == ("45+5'", "45+5")
    assert minuto("1t", INICIO, None, aos(57)) == ("Intervalo", "45+2")
    # Com o minuto da propria fonte, vale o dela.
    assert minuto("1t", INICIO, None, INICIO + timedelta(minutes=57),
                  minuto_da_api=45, acrescimo=9) == ("45+9'", "45+9")
    # No segundo tempo, o relogio para em 90+10.
    assert minuto("2t", INICIO, aos(62), aos(62 + 60)) == ("90+10'", "90+10")


def test_estado_vai_e_volta_de_json():
    a = Acompanhamento()
    _ler(a, _partida("IN_PLAY", 1, 0), 30)
    b = Acompanhamento.de_dict(json.loads(json.dumps(a.para_dict())))
    assert b.jogos["1"]["placar"] == [1, 0]
    assert _ler(b, _partida("IN_PLAY", 1, 0), 31) == []


# --------------------------------------------------------------------------
# O monitor: quando ler de novo
# --------------------------------------------------------------------------


def test_proxima_leitura_rolando_esperando_e_fim_do_dia():
    a = Acompanhamento()
    agora = INICIO - timedelta(hours=2)
    a.atualizar([_partida("TIMED")], PREVISOES, {}, agora)
    # Longe do inicio: soneca, sem passar da maxima.
    depois = acompanhar.proxima_leitura(a, [_partida("TIMED")], agora)
    assert depois == agora + acompanhar.SONECA_MAXIMA

    rolando = INICIO + timedelta(minutes=10)
    a.atualizar([_partida("IN_PLAY")], PREVISOES, {}, rolando)
    depois = acompanhar.proxima_leitura(a, [_partida("IN_PLAY")], rolando)
    assert depois == rolando + timedelta(seconds=opcoes.INTERVALO_AO_VIVO)

    fim = INICIO + timedelta(minutes=115)
    a.atualizar([_partida("FINISHED", 1, 0)], PREVISOES, {}, fim)
    assert acompanhar.proxima_leitura(a, [_partida("FINISHED", 1, 0)], fim) is None


def test_jogo_que_nunca_comecou_nao_prende_o_monitor():
    a = Acompanhamento()
    a.atualizar([_partida("TIMED")], PREVISOES, {}, INICIO - timedelta(hours=1))
    muito_depois = INICIO + timedelta(hours=4)
    assert acompanhar.proxima_leitura(a, [_partida("TIMED")], muito_depois) is None


def test_retrato_e_o_que_a_aba_recebe():
    a = Acompanhamento()
    _ler(a, _partida("IN_PLAY", 1, 0), 30)
    agora = INICIO + timedelta(minutes=30)
    # Vai pela API em JSON: passa pela ida e volta sem perder nada.
    dados = json.loads(json.dumps(a.retrato(agora, agora + timedelta(minutes=1))))
    jogo = dados["jogos"][0]
    assert jogo["placar"] == [1, 0]
    assert jogo["fase"] == "1t"
    assert "over_2_5" in jogo["agora"] and "ht_home_win" in jogo["agora"]


def test_card_escolhe_os_mercados_provaveis_de_cada_familia():
    from modelo.acompanhamento import escolher_mercados

    chances = {
        "over_0_5": 0.999, "over_1_5": 0.72, "over_2_5": 0.45,   # gols: 1.5
        "home_win": 0.80, "draw": 0.15,                          # resultado
        "ht_over_0_5": 0.999, "ht_over_1_5": 0.40,               # 1o tempo: ja bateu
        "ht_under_1_5": 0.66, "ht_home_win": 0.30,
        "gols_restantes": 1.2, "under_4_5": 0.55,                # so completa
    }
    assert escolher_mercados(chances) == [
        "home_win", "over_1_5", "ht_under_1_5", "ht_over_0_5", "under_4_5"]


def test_card_encerrado_confere_a_lista_que_mostrava():
    from modelo.acompanhamento import mercados_do_card

    base = {"antes": {"over_1_5": 0.7, "home_win": 0.65}, "minuto_jogado": 80}
    rolando = mercados_do_card({**base, "fase": "2t",
                                "agora": {"over_1_5": 0.8, "home_win": 0.3}})
    assert rolando["mercados"] == ["over_1_5"] and set(rolando["antes"]) == {"over_1_5"}
    fim = {**base, "fase": "fim", "agora": {"over_1_5": 1.0, "home_win": 0.0}}
    assert mercados_do_card(dict(fim), ["over_1_5"])["agora"] == {"over_1_5": 1.0}
    # Sem ter acompanhado o jogo: os mais provaveis de antes.
    assert mercados_do_card(dict(fim))["mercados"] == ["over_1_5", "home_win"]


def test_chances_do_1o_tempo_so_ate_o_intervalo():
    a = Acompanhamento()
    _ler(a, _partida("IN_PLAY", 1, 0), 30)
    agora = a.jogos["1"]["agora"]
    assert agora["ht_over_0_5"] == pytest.approx(1.0)
    assert agora["ht_home_win"] > 0.6
    assert agora["ht_home_win"] + agora["ht_draw"] + agora["ht_away_win"] == (
        pytest.approx(1.0))
    _ler(a, _partida("PAUSED", 1, 0), 48)
    assert not any(c.startswith("ht_") for c in a.jogos["1"]["agora"])


def test_estado_de_outro_dia_e_descartado(tmp_path):
    caminho = tmp_path / "estado.json"
    a = Acompanhamento()
    _ler(a, _partida("IN_PLAY"), 5)
    acompanhar.gravar_estado(caminho, a, "2026-10-03")
    assert acompanhar.ler_estado(caminho, "2026-10-03").jogos
    assert acompanhar.ler_estado(caminho, "2026-10-04").jogos == {}


@pytest.mark.parametrize("status", ["POSTPONED", "CANCELLED"])
def test_jogo_adiado(status):
    a = Acompanhamento()
    _ler(a, _partida("TIMED"), -60)
    eventos = _ler(a, _partida(status), -10)
    assert [e["tipo"] for e in eventos] == ["adiado"]
    assert not a.em_andamento()


def test_gol_anulado_sai_da_linha_do_tempo():
    a = Acompanhamento()
    _ler(a, _partida("TIMED"), -5)
    _ler(a, _partida("IN_PLAY", 0, 1), 20)
    _ler(a, _partida("IN_PLAY", 0, 2), 58)      # o 2o gol...
    _ler(a, _partida("IN_PLAY", 0, 1), 61)      # ...anulado pelo VAR
    estado = a.jogos["1"]
    gols = [e for e in estado["eventos"] if e["tipo"].startswith("gol")]
    assert [e["placar"] for e in gols] == [[0, 1]]
    assert estado["placar"] == [0, 1]


def test_log_de_evento_sem_alguma_chance_nao_derruba_a_leitura(caplog):
    import logging

    caplog.set_level(logging.INFO)
    estado = {"casa": "A", "fora": "B"}
    acompanhar.contar(estado, {"placar": (1, 0), "minuto": 90, "texto": "Fim",
                               "chances": {"over_2_5": 0.0}})
    acompanhar.contar(estado, {"placar": (1, 0), "minuto": None, "texto": "Fim"})
    saida = caplog.text
    assert "mais de 2.5 0%" in saida and "1X2 -/-/-" in saida


def test_retrato_diz_pronto_se_o_jogo_esta_rolando():
    """A tela nao repete o conjunto de fases: le `rolando` do servidor."""
    a = Acompanhamento()
    _ler(a, _partida("TIMED"), -30)
    assert a.retrato(INICIO)["jogos"][0]["rolando"] is False
    _ler(a, _partida("IN_PLAY"), 1)
    assert a.retrato(INICIO)["jogos"][0]["rolando"] is True
    _ler(a, _partida("PAUSED"), 48)
    assert a.retrato(INICIO)["jogos"][0]["rolando"] is True
    _ler(a, _partida("FINISHED", 1, 0), 110)
    assert a.retrato(INICIO)["jogos"][0]["rolando"] is False


def test_ate_o_apito_vale_a_previsao_mais_nova():
    a = Acompanhamento()
    agora = INICIO - timedelta(hours=3)
    a.atualizar([_partida("TIMED")], PREVISOES, {}, agora)
    primeira = a.jogos["1"]["antes"]["home_win"]
    novas = {1: {**PREVISOES[1], "lambda_casa": 2.4}}
    a.atualizar([_partida("TIMED")], novas, {}, agora + timedelta(hours=1))
    assert a.jogos["1"]["antes"]["home_win"] > primeira
    assert a.jogos["1"]["agora"] == a.jogos["1"]["antes"]
    # Com a bola rolando, a referencia de antes do jogo nao anda mais.
    a.atualizar([_partida("IN_PLAY")], novas, {}, INICIO + timedelta(minutes=1))
    antes = a.jogos["1"]["antes"]
    a.atualizar([_partida("IN_PLAY")], PREVISOES, {}, INICIO + timedelta(minutes=2))
    assert a.jogos["1"]["antes"] == antes
