"""
A conferencia provisoria com o jogo rolando (modelo/conferencia_ao_vivo.py).
Os casos vieram dos testes da tela (painel/src/util/conferir.test.ts), de
quando a conta morava la.
"""

from modelo.conferencia_ao_vivo import avaliar, conferencia_do_jogo, contagens


def _jogo(placar, fase="2t", **extra):
    return {"id": 1, "fase": fase, "placar": list(placar), **extra}


def _estado(chave, jogo):
    avaliacao = avaliar(chave, jogo)
    return avaliacao and avaliacao["estado"]


def _lance(tipo, lado, minuto="10'"):
    return {"tipo": tipo, "lado": lado, "minuto": minuto, "jogador": "",
            "placar": [0, 0]}


def test_gol_feito_nao_desacontece():
    assert _estado("over_1_5", _jogo((1, 1))) == "bateu"
    assert _estado("over_2_5", _jogo((1, 1))) == "faltando"


def test_linha_de_menos_estourada_ja_caiu_e_resultado_so_no_fim():
    assert _estado("under_2_5", _jogo((2, 1))) == "caiu"
    assert _estado("home_win", _jogo((1, 0))) == "batendo"
    assert _estado("home_win", _jogo((1, 0), "fim")) == "bateu"


def test_cartoes_pelos_lances_e_escanteios_pela_estatistica():
    amarelo = _lance("amarelo", "casa")
    jogo = _jogo((0, 0), lances=[amarelo, amarelo, _lance("amarelo", "fora")],
                 estatisticas={"amarelos": [0, 0], "escanteios": [6, 3]})
    assert _estado("cartoes_over_2_5", jogo) == "bateu"
    assert _estado("escanteios_casa_over_5_5", jogo) == "bateu"
    assert avaliar("escanteios_over_9_5", jogo)["texto"] == "9 até agora, falta 1"
    assert contagens(jogo) == {"cartoes": (2, 1), "escanteios": (6, 3)}


def test_composta_cai_quando_uma_parte_cai_e_bate_quando_todas_batem():
    jogo = _jogo((2, 0), estatisticas={"escanteios": [7, 2]})
    # A margem ainda pode mudar; os escanteios ja bateram.
    assert _estado("home_win_by_2+escanteios_casa_over_4_5", jogo) == "batendo"
    assert _estado("over_2_5+escanteios_casa_over_4_5", jogo) == "faltando"
    assert _estado("btts_nao+escanteios_casa_over_4_5", jogo) == "batendo"
    assert _estado("under_1_5+escanteios_casa_over_4_5", jogo) == "caiu"
    fim = {**jogo, "fase": "fim"}
    assert _estado("home_win_by_2+escanteios_casa_over_4_5", fim) == "bateu"


def test_antes_do_jogo_nao_diz_nada_e_sem_o_numero_tambem_nao():
    assert avaliar("over_2_5", _jogo((0, 0), "antes")) is None
    assert avaliar("faltas_over_22_5", _jogo((0, 0))) is None


def test_mercados_de_cada_tempo_pelo_placar_do_intervalo():
    # 1o tempo rolando: gol feito ja bate o "mais de 0.5 no 1o tempo".
    assert _estado("ht_over_0_5", _jogo((1, 0), "1t")) == "bateu"
    assert _estado("sh_over_0_5", _jogo((1, 0), "1t")) == "faltando"
    # Fim 1x2 com 0x1 no intervalo: 1 gol no 1o tempo e 2 no 2o.
    fim = _jogo((1, 2), "fim", placar_1t=[0, 1])
    assert _estado("ht_over_0_5", fim) == "bateu"
    assert _estado("ht_over_1_5", fim) == "caiu"
    assert _estado("sh_over_1_5", fim) == "bateu"
    assert _estado("gol_nos_dois_tempos", fim) == "bateu"
    # 0x0 no intervalo: gol nos dois tempos ja caiu no 2o.
    assert _estado("gol_nos_dois_tempos", _jogo((1, 0), placar_1t=[0, 0])) == "caiu"


def test_quem_vence_o_1o_tempo():
    # Rolando, muda a cada gol; no intervalo, esta decidido, vire ou nao depois.
    assert _estado("ht_home_win", _jogo((1, 0), "1t")) == "batendo"
    assert _estado("ht_away_win", _jogo((1, 0), "1t")) == "faltando"
    virada = _jogo((1, 2), placar_1t=[1, 0])
    assert _estado("ht_home_win", virada) == "bateu"
    assert _estado("ht_draw", virada) == "caiu"
    # Sem o placar do intervalo, os lances dizem de quem foi cada gol.
    gols = [_lance("gol", "casa", "38'"), _lance("gol", "fora", "51'")]
    assert _estado("ht_home_win", _jogo((1, 1), lances=gols)) == "bateu"
    assert avaliar("ht_home_win", _jogo((1, 1))) is None
    assert _estado("ht_under_1_5", _jogo((1, 1), "1t")) == "caiu"
    assert _estado("ht_under_1_5", _jogo((1, 0), "1t")) == "batendo"


def test_sem_o_placar_do_intervalo_os_gols_do_1o_tempo_saem_dos_lances():
    # 1x2 aos 54', com um gol aos 38' (1o tempo, contando "45+2" tambem).
    gols = [_lance("gol", "fora", "38'"), _lance("gol", "casa", "45+2'"),
            _lance("gol", "fora", "51'")]
    jogo = _jogo((1, 2), lances=gols)
    assert _estado("ht_under_0_5", jogo) == "caiu"
    assert _estado("ht_over_1_5", jogo) == "bateu"
    # Lances incompletos (menos gols que o placar): nao arrisca.
    incompleto = _jogo((1, 2), lances=[_lance("gol", "fora", "38'")])
    assert avaliar("ht_under_0_5", incompleto) is None


def test_a_conferencia_do_jogo_deixa_de_fora_o_que_nao_da_para_dizer():
    jogo = _jogo((1, 0), estatisticas={"escanteios": [3, 1]})
    conferencia = conferencia_do_jogo(
        jogo, {"over_0_5", "home_win", "faltas_over_22_5", "escanteios_over_8_5"})
    assert conferencia["over_0_5"]["estado"] == "bateu"
    assert conferencia["home_win"]["estado"] == "batendo"
    assert conferencia["escanteios_over_8_5"]["texto"] == "4 até agora, falta 5"
    assert "faltas_over_22_5" not in conferencia
    assert conferencia_do_jogo(_jogo((0, 0), "antes"), {"over_0_5"}) == {}
