"""
As duas ultimas rodadas de cada campeonato.

Sem teste nenhum ate agora - e foi exatamente aqui que dois bugs reais
apareceram durante o desenvolvimento, os dois so descobertos rodando o
pipeline inteiro contra dado de verdade:

  * ordenar rodada so pelo numero fazia a rodada 38 do ano passado passar
    na frente da rodada 5 de agora, porque os dois campeonatos usam os
    mesmos numeros
  * agrupar so por intervalo de dias engolia um mes inteiro numa "rodada"
    de 71 jogos, porque um campeonato que joga sabado e terca nunca abre
    tres dias de folga sozinho

Os testes abaixo fixam os dois casos como regressao, para o proximo bug
parecido aparecer aqui, nao numa execucao real gastando cota de API.
"""

from datetime import date

import pytest

from modelo import resultados_recentes as rr


def _nada(_ids):
    """Nenhuma previsao guardada."""
    return {}

def _jogo(liga, dia, casa, fora, gc, gf, temporada=2026, rodada=None,
          fixture_id=None, fase=None):
    return {
        "stage": fase,
        "league": liga,
        "date": dia.isoformat() if isinstance(dia, date) else dia,
        "home": casa,
        "away": fora,
        "home_goals": gc,
        "away_goals": gf,
        "season": temporada,
        "matchday": rodada,
        "fixture_id": fixture_id,
    }


# --------------------------------------------------------------------------
# O que fica de fora
# --------------------------------------------------------------------------


def test_jogo_sem_placar_nao_entra():
    jogos = rr._normalizar([_jogo("Liga", date(2026, 9, 1), "A", "B", None, None)])
    assert jogos == []


def test_resultados_vazios_nao_quebra():
    assert rr.montar([], _nada) == {"campeonatos": [], "jogos_no_historico": 0}


# --------------------------------------------------------------------------
# Regressao: rodada so identifica o jogo junto com a temporada
# --------------------------------------------------------------------------


def test_rodada_de_temporada_antiga_nao_passa_na_frente_da_atual():
    """
    A rodada 38 de 2025 e a rodada 5 de 2026 tem o MESMO numero e nao tem
    nada a ver uma com a outra. Ordenar so pelo numero da rodada botaria a
    38 (do ano passado) na frente da 5 (de agora) - foi exatamente o bug
    que apareceu na primeira versao.
    """
    jogos = [
        _jogo("Liga", date(2025, 5, 20), "A", "B", 1, 1,
              temporada=2025, rodada=38, fixture_id=1),
        _jogo("Liga", date(2026, 9, 10), "C", "D", 2, 0,
              temporada=2026, rodada=5, fixture_id=2),
    ]
    grupos = rr._separar_em_rodadas(rr._normalizar(jogos))

    # A mais recente de verdade (temporada 2026, rodada 5) tem que vir
    # primeiro, mesmo tendo numero de rodada menor.
    numero, lista, exata, _ = grupos[0]
    assert numero == 5
    assert lista[0]["fixture_id"] == 2


def test_jogo_adiado_nao_puxa_a_rodada_inteira_para_frente():
    """
    Uma partida remarcada para semanas depois nao pode fazer a rodada dela
    parecer mais recente do que rodadas seguintes que ja aconteceram no
    dia certo - e o que aconteceria se a ordenacao fosse pela data mais
    recente de cada grupo, em vez de pelo numero da rodada.
    """
    jogos = [
        _jogo("Liga", date(2026, 8, 1), "A", "B", 1, 0, rodada=21, fixture_id=1),
        # Remarcado para bem depois - nao pode arrastar a rodada com ele.
        _jogo("Liga", date(2026, 9, 16), "E", "F", 2, 2, rodada=21, fixture_id=2),
        _jogo("Liga", date(2026, 8, 8), "C", "D", 0, 0, rodada=22, fixture_id=3),
    ]
    grupos = rr._separar_em_rodadas(rr._normalizar(jogos))

    assert [numero for numero, _, _, _ in grupos] == [22, 21]


# --------------------------------------------------------------------------
# Regressao: intervalo de dias sozinho nao fecha uma rodada
# --------------------------------------------------------------------------


def test_agrupar_por_data_fecha_a_rodada_quando_todos_os_times_jogaram():
    """
    Campeonato de 6 times, 3 jogos por rodada. Sabado e terca, sem folga de
    3 dias nunca - so o teto de jogos por rodada evita engolir tudo numa
    "rodada" so, que foi o bug real: 71 jogos numa unica rodada inferida.
    """
    times = ["A", "B", "C", "D", "E", "F"]
    jogos = []
    dia = date(2026, 9, 1)
    for _rodada in range(3):
        for i in range(0, 6, 2):
            jogos.append(_jogo("Liga", dia, times[i], times[i + 1], 1, 0))
            dia = date.fromordinal(dia.toordinal() + 1)  # sabado, domingo, terca...

    grupos = rr._agrupar_por_data(
        sorted(rr._normalizar(jogos), key=lambda j: j["data"], reverse=True)
    )
    assert [len(lista) for _, lista, _, _ in grupos] == [3, 3, 3]


def test_agrupar_por_data_ainda_fecha_com_folga_grande():
    """Fim de temporada: quinze dias sem jogo. A folga tem que fechar a
    rodada mesmo com poucos jogos acumulados."""
    jogos = [
        _jogo("Liga", date(2026, 5, 1), "A", "B", 1, 0),
        _jogo("Liga", date(2026, 5, 2), "C", "D", 2, 1),
        _jogo("Liga", date(2026, 8, 1), "B", "C", 0, 0),  # 3 meses depois
    ]
    grupos = rr._agrupar_por_data(
        sorted(rr._normalizar(jogos), key=lambda j: j["data"], reverse=True)
    )
    assert len(grupos) == 2


# --------------------------------------------------------------------------
# Jogo sem numero de rodada, quando a maioria tem
# --------------------------------------------------------------------------


def test_jogo_sem_numero_entra_na_rodada_mais_proxima_em_data():
    jogos = [
        _jogo("Liga", date(2026, 9, 5), "A", "B", 1, 0, rodada=5, fixture_id=1),
        _jogo("Liga", date(2026, 9, 6), "C", "D", 0, 0, rodada=5, fixture_id=2),
        _jogo("Liga", date(2026, 8, 1), "E", "F", 2, 2, rodada=1, fixture_id=3),
        # Adiado da rodada 5, remarcado para perto da rodada 5 de verdade.
        _jogo("Liga", date(2026, 9, 7), "G", "H", 1, 1, rodada=None, fixture_id=4),
    ]
    grupos = rr._separar_em_rodadas(rr._normalizar(jogos))
    rodada_5 = next(lista for numero, lista, _, _ in grupos if numero == 5)
    assert {j["fixture_id"] for j in rodada_5} == {1, 2, 4}


def test_menos_da_metade_com_numero_cai_para_agrupamento_por_data():
    """
    A football-data.co.uk nao informa rodada. Exigir que todo jogo tenha
    numero jogaria o campeonato inteiro no modo aproximado por causa de
    uma minoria sem numero - o corte e por METADE, nao por "todos".
    """
    jogos = [_jogo("Liga", date(2026, 9, i), f"T{i}A", f"T{i}B", 1, 0)
             for i in range(1, 6)]  # nenhum com rodada
    jogos.append(_jogo("Liga", date(2026, 9, 6), "X", "Y", 0, 0, rodada=9))
    grupos = rr._separar_em_rodadas(rr._normalizar(jogos))
    assert all(not exata for _, _, exata, _ in grupos)


# --------------------------------------------------------------------------
# O resumo de uma rodada
# --------------------------------------------------------------------------


def test_resumo_calcula_as_quatro_perguntas():
    jogos = rr._normalizar([
        _jogo("Liga", date(2026, 9, 1), "A", "B", 2, 1),  # over 2.5, btts, casa
        _jogo("Liga", date(2026, 9, 1), "C", "D", 0, 0),  # under, sem btts, empate
    ])
    resumo = rr._resumo(jogos)
    assert resumo["jogos"] == 2
    assert resumo["gols_por_jogo"] == 1.5
    assert resumo["over_2_5"] == 0.5
    assert resumo["btts"] == 0.5
    assert resumo["casa_venceu"] == 0.5
    assert resumo["empates"] == 0.5


def test_media_da_temporada_ignora_temporada_anterior():
    jogos = rr._normalizar([
        _jogo("Liga", date(2025, 9, 1), "A", "B", 5, 5),  # ano passado, media alta
        _jogo("Liga", date(2026, 9, 1), "C", "D", 1, 0),  # temporada atual
        _jogo("Liga", date(2026, 9, 2), "E", "F", 1, 0),
    ])
    media = rr._media_da_temporada(jogos)
    # So os dois jogos de 2026 contam; o de 2025 nao pode inflar a media.
    assert media["gols_por_jogo"] == 1.0


# --------------------------------------------------------------------------
# De ponta a ponta
# --------------------------------------------------------------------------


def test_montar_devolve_so_as_rodadas_mais_recentes():
    times = ["A", "B", "C", "D"]
    jogos = []
    for rodada in range(1, 5):
        dia = date(2026, 8, rodada * 3)
        for i in range(0, 4, 2):
            jogos.append(_jogo("Liga", dia, times[i], times[i + 1], 1, 0,
                               rodada=rodada))

    resultado = rr.montar(jogos, _nada, rodadas=2)
    campeonato = resultado["campeonatos"][0]
    numeros = [r["numero"] for r in campeonato["rodadas"]]
    assert numeros == [4, 3]


def test_montar_ordena_campeonatos_pelo_jogo_mais_recente():
    jogos = [
        _jogo("Liga Antiga", date(2026, 8, 1), "A", "B", 1, 0, rodada=1),
        _jogo("Liga Nova", date(2026, 9, 20), "C", "D", 1, 0, rodada=1),
    ]
    resultado = rr.montar(jogos, _nada)
    assert resultado["campeonatos"][0]["liga"] == "Liga Nova"


def test_diferenca_de_gols_compara_rodada_com_a_propria_temporada():
    jogos = []
    # Tres rodadas normais (2 gols/jogo) e uma explosiva (6 gols/jogo).
    for rodada, gols in ((1, 2), (2, 2), (3, 2), (4, 6)):
        dia = date(2026, 8, rodada * 3)
        jogos.append(_jogo("Liga", dia, "A", "B", gols // 2, gols - gols // 2,
                           rodada=rodada))

    resultado = rr.montar(jogos, _nada, rodadas=1)
    rodada_4 = resultado["campeonatos"][0]["rodadas"][0]
    assert rodada_4["numero"] == 4
    assert rodada_4["diferenca_de_gols"] > 0


def test_previsao_aparece_junto_do_jogo_quando_existe(tmp_path):
    import banco
    from casos import resultados_recentes as com_o_banco

    db = tmp_path / "historico.db"
    banco.guardar_previsoes(db, [{
        "fixture_id": 1, "utc_date": "2026-09-01T18:00:00Z",
        "league": "Liga", "home": "A", "away": "B",
        "lambda_home": 1.5, "lambda_away": 1.2,
        "home_games": 10, "away_games": 10,
        "home_win": 0.5, "draw": 0.25, "away_win": 0.25,
        "over_1_5": 0.8, "over_2_5": 0.6, "over_3_5": 0.3,
        "btts": 0.5, "home_scores": 0.8, "away_scores": 0.6,
    }])

    jogos = [_jogo("Liga", date(2026, 9, 1), "A", "B", 2, 1, rodada=1,
                   fixture_id=1)]
    resultado = com_o_banco.montar(jogos, db, rodadas=1)
    jogo = resultado["campeonatos"][0]["rodadas"][0]["jogos"][0]
    assert jogo["previmos"]["gols_esperados"] == pytest.approx(2.7)


def test_sem_previsao_o_jogo_vai_sem_previmos():
    jogos = [_jogo("Liga", date(2026, 9, 1), "A", "B", 2, 1, rodada=1,
                   fixture_id=1)]
    resultado = rr.montar(jogos, _nada, rodadas=1)
    jogo = resultado["campeonatos"][0]["rodadas"][0]["jogos"][0]
    assert "previmos" not in jogo


# --------------------------------------------------------------------------
# Regressao (29/09/2026): fase, mata-mata e jogo sem numero longe demais
# --------------------------------------------------------------------------


def _rodada_cheia(liga, dia, n, rodada, fase=None, fixture_base=0):
    """n jogos de times diferentes no mesmo dia."""
    return [_jogo(liga, dia, f"C{i}", f"F{i}", 1, 0, rodada=rodada, fase=fase,
                  fixture_id=fixture_base + i) for i in range(n)]


def test_apertura_e_clausura_com_o_mesmo_numero_sao_rodadas_diferentes():
    # Paraguaio: a rodada 10 do Apertura e a 10 do Clausura, mesma temporada.
    jogos = (_rodada_cheia("Liga", date(2026, 4, 10), 3, 10, "Apertura")
             + _rodada_cheia("Liga", date(2026, 9, 10), 3, 10, "Clausura", 100))
    grupos = rr._separar_em_rodadas(rr._normalizar(jogos))
    assert [len(j) for _, j, _, _ in grupos] == [3, 3]
    assert grupos[0][1][0]["fase"] == "Clausura"          # o mais recente primeiro


def test_mata_mata_sem_numero_e_agrupado_pela_fase():
    jogos = (_rodada_cheia("Liga", date(2026, 3, 1), 4, 8)
             + _rodada_cheia("Liga", date(2026, 4, 1), 2, None, "Quarter-final", 100)
             + _rodada_cheia("Liga", date(2026, 5, 1), 1, None, "Final", 200))
    grupos = rr._separar_em_rodadas(rr._normalizar(jogos))
    assert [(len(j), j[0]["fase"]) for _, j, _, _ in grupos] == [
        (1, "Final"), (2, "Quarter-final"), (4, None)]


def test_jogos_sem_numero_longe_de_qualquer_rodada_nao_viram_uma_rodada_de_meses():
    # Colombiano: o Clausura inteiro sem numero na fonte ia para a ultima
    # rodada numerada (maio) e virava uma "rodada" de 129 jogos.
    jogos = _rodada_cheia("Liga", date(2026, 5, 1), 4, 19)
    for semana in range(8):
        dia = date(2026, 7, 1 + 3 * semana)
        jogos += _rodada_cheia("Liga", dia, 4, None, fixture_base=100 + 10 * semana)
    grupos = rr._separar_em_rodadas(rr._normalizar(jogos))
    assert max(len(j) for _, j, _, _ in grupos) <= 4
    assert str(grupos[0][1][0]["data"]) >= "2026-07-22"


def test_fase_e_rodada_do_fotmob():
    from fontes.fonte_fotmob.jogos import fase_e_rodada

    assert fase_e_rodada("7") == (None, 7)
    assert fase_e_rodada("Clausura - Round 7") == ("Clausura", 7)
    assert fase_e_rodada("Round 3") == (None, 3)
    assert fase_e_rodada("Round of 16") == ("Round of 16", None)
    assert fase_e_rodada(None) == (None, None)


def test_mata_mata_sai_com_o_nome_da_fase_em_portugues():
    assert rr._nome_da_fase("QUARTER_FINALS") == "Quartas de final"
    assert rr._nome_da_fase("8th Finals") == "Oitavas de final"
    assert rr._nome_da_fase("final") == rr._nome_da_fase("FINAL") == "Final"
    assert rr._nome_da_fase("REGULAR_SEASON") is None
    assert rr._nome_da_fase(None) is None
    # Fase que a tabela nao conhece vai arrumada, nunca vazia.
    assert rr._nome_da_fase("ROUND_OF_64") == "Round of 64"


def test_rodada_do_mata_mata_tem_nome_e_nao_numero():
    jogos = [{"fixture_id": i, "league": "Copa do Brasil", "season": 2026,
              "matchday": None, "stage": "8th Finals", "date": f"2026-09-{10 + i}",
              "home": f"A{i}", "away": f"B{i}", "home_goals": 1, "away_goals": 0}
             for i in range(4)]
    [camp] = rr.montar(jogos, lambda _ids: {})["campeonatos"]
    rodada = camp["rodadas"][0]
    assert rodada["numero"] is None
    assert rodada["fase"] == "Oitavas de final"
