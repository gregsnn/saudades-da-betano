"""
A validacao cruzada do vigia: o que as fontes acertam sozinhas e a juncao
estraga (TRA United em dois jogos no mesmo horario, bilhete com a perna repetida).
Cada regra tem um caso que dispara e um que nao.
"""

import sqlite3
from datetime import UTC, datetime, timedelta

import banco
from ferramentas import vigia
from ferramentas.vigia_regras import ALERTA, AVISO, OK, consistencia

AGORA = datetime(2026, 10, 12, 18, 0, tzinfo=UTC)   # 15h em Brasilia


def _iso(delta):
    return (AGORA + delta).strftime("%Y-%m-%dT%H:%M:%SZ")


def _h(horas):
    return timedelta(hours=horas)


def _conn(tmp_path):
    return banco._abrir(tmp_path / "historico.db")


def _jogo(conn, fixture_id, casa, fora, quando, placar=None, liga="Liga",
          criado="2026-10-01T00:00:00+00:00"):
    conn.execute(
        "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo, "
        "liga, casa, fora, gols_casa, gols_fora) VALUES (?, ?, 'x', ?, ?, ?, ?, ?, ?)",
        (fixture_id, criado, _iso(quando), liga, casa, fora, *(placar or (None, None))))
    conn.commit()


def _regras(achados):
    return {a.regra: a for a in achados}


# 1. mesmo jogo duplicado ------------------------------------------------------

def test_mesmo_par_no_mesmo_dia_com_ids_diferentes_e_duplicado(tmp_path):
    conn = _conn(tmp_path)
    _jogo(conn, 1, "São Paulo", "Santos", _h(24))
    _jogo(conn, 2, "Santos", "Sao Paulo", _h(25))   # invertido, sem acento, +1h

    achados = consistencia.jogo_duplicado(conn, AGORA)

    assert [(a.nivel, a.regra) for a in achados] == [
        (AVISO, "consistencia-jogo-duplicado")]
    assert "ids 1, 2" in achados[0].detalhes[0]


def test_mesmo_par_em_dias_ou_ligas_diferentes_nao_e_duplicado(tmp_path):
    conn = _conn(tmp_path)
    _jogo(conn, 1, "A", "B", _h(24))
    _jogo(conn, 2, "A", "B", _h(24 * 8))              # volta, outro dia
    _jogo(conn, 3, "A", "B", _h(24), liga="Copa")     # outra competicao

    assert consistencia.jogo_duplicado(conn, AGORA) == []


# 2. mesmo time em dois jogos ---------------------------------------------------

def test_time_em_dois_jogos_no_mesmo_horario(tmp_path):
    conn = _conn(tmp_path)
    _jogo(conn, 1, "TRA United", "Young Africans", _h(10))
    _jogo(conn, 2, "Singida Black Stars", "TRA United", _h(10))
    _jogo(conn, 3, "Outro", "Mais um", _h(10))

    achados = consistencia.time_em_dois_jogos(conn, AGORA)

    assert len(achados) == 1 and achados[0].nivel == AVISO
    assert "TRA United em" in achados[0].detalhes[0]
    assert "Young Africans" in achados[0].detalhes[0]


def test_time_com_jogos_afastados_ou_em_outra_liga_nao_dispara(tmp_path):
    conn = _conn(tmp_path)
    _jogo(conn, 1, "Al-Arabi", "A", _h(10), liga="Catar")
    _jogo(conn, 2, "Al-Arabi", "B", _h(10), liga="Kuwait")   # outro Al-Arabi
    _jogo(conn, 3, "C", "D", _h(10))
    _jogo(conn, 4, "C", "E", _h(12.5))                       # 2h30 depois: cabe
    _jogo(conn, 5, "F", "G", _h(30))
    _jogo(conn, 6, "G", "F", _h(30.5))                       # duplicata (regra 1)

    assert consistencia.time_em_dois_jogos(conn, AGORA) == []


# 3. placar impossivel --------------------------------------------------------

def test_gols_negativos_ou_acima_de_15_e_alerta(tmp_path):
    conn = _conn(tmp_path)
    _jogo(conn, 1, "A", "B", _h(-5), placar=(16, 0))
    _jogo(conn, 2, "C", "D", _h(-5), placar=(-1, 0))
    _jogo(conn, 3, "E", "F", _h(-5), placar=(15, 2))     # goleada real: pode

    achados = consistencia.placar_impossivel(conn, AGORA)

    assert [a.nivel for a in achados] == [ALERTA]
    assert achados[0].titulo.startswith("2 jogo(s)")


def test_lance_com_placar_maior_que_o_final_e_alerta(tmp_path):
    conn = _conn(tmp_path)
    _jogo(conn, 1, "A", "B", _h(-5), placar=(1, 0))
    _jogo(conn, 2, "C", "D", _h(-5), placar=(2, 1))
    conn.executemany(
        "INSERT INTO lances (fixture_id, ordem, tipo, lado, minuto, placar_casa, "
        "placar_fora) VALUES (?, ?, 'gol', 'casa', '10', ?, ?)",
        [(1, 0, 1, 0), (1, 1, 2, 0), (2, 0, 1, 0), (2, 1, 2, 1)])
    conn.commit()

    achados = consistencia.placar_impossivel(conn, AGORA)

    assert len(achados) == 1 and achados[0].nivel == ALERTA
    assert "A x B" in achados[0].detalhes[0] and "2x0" in achados[0].detalhes[0]


def test_placar_com_data_adiante_e_aviso_e_ao_vivo_nao(tmp_path):
    conn = _conn(tmp_path)
    _jogo(conn, 1, "A", "B", _h(60), placar=(0, 3))     # dia 15: o caso Paraguai
    _jogo(conn, 2, "C", "D", _h(-1), placar=(1, 0))     # rolando
    _jogo(conn, 3, "E", "F", _h(2), placar=(0, 0))      # comeca ja: tolerancia

    achados = consistencia.placar_impossivel(conn, AGORA)

    assert [(a.nivel, a.regra) for a in achados] == [
        (AVISO, "consistencia-placar-adiantado")]
    assert "A x B" in achados[0].detalhes[0]


# 4. jogo sem placar entre 3h e 26h ----------------------------------------------

def test_tres_jogos_sem_placar_apos_3h_e_aviso(tmp_path):
    conn = _conn(tmp_path)
    for numero in range(3):
        _jogo(conn, numero, f"A{numero}", "B", _h(-5))

    achados = consistencia.sem_placar_atrasado(conn, AGORA)

    assert [a.nivel for a in achados] == [AVISO]


def test_sem_placar_poucos_recentes_ou_fora_de_jogo_nao_dispara(tmp_path):
    conn = _conn(tmp_path)
    _jogo(conn, 1, "A", "B", _h(-5))
    _jogo(conn, 2, "C", "D", _h(-5))
    _jogo(conn, 3, "E", "F", _h(-5))
    _jogo(conn, 4, "G", "H", _h(-1))                       # ainda rolando
    _jogo(conn, 5, "I", "J", _h(-30))                      # >26h: regra 'sem-placar'
    conn.execute("INSERT INTO jogos_fora_de_jogo VALUES (3, 'POSTPONED', ?, 'x')",
                 (_iso(_h(-5)),))
    conn.commit()

    assert consistencia.sem_placar_atrasado(conn, AGORA) == []   # so 2 contam


# 5. bilhetes --------------------------------------------------------------------

def _bilhete(conn, dia, ordem, selecoes, origem="automatico"):
    conn.execute(
        "INSERT INTO bilhetes (dia, ordem, nome, tipo, origem) "
        "VALUES (?, ?, ?, 'x', ?)",
        (dia, ordem, f"B{ordem}", origem))
    for numero, (fixture_id, chave, prob) in enumerate(selecoes):
        conn.execute(
            "INSERT INTO bilhete_selecoes (dia, bilhete, ordem, fixture_id, chave, "
            "jogo, prob) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (dia, ordem, numero, fixture_id, chave, f"Jogo {fixture_id}", prob))
    conn.commit()


def test_perna_repetida_recente_e_alerta_e_antiga_e_aviso(tmp_path):
    conn = _conn(tmp_path)
    _bilhete(conn, "2026-10-12", 0, [(1, "over_2_5", 0.6), (1, "over_2_5", 0.6)])
    _bilhete(conn, "2026-09-28", 0, [(2, "btts", 0.5), (2, "btts", 0.5)])

    achados = consistencia.bilhete_incoerente(conn, AGORA)

    assert sorted(a.nivel for a in achados) == [ALERTA, AVISO]


def test_duas_selecoes_do_mesmo_jogo_so_no_automatico(tmp_path):
    conn = _conn(tmp_path)
    _bilhete(conn, "2026-10-12", 0, [(1, "over_2_5", 0.6), (1, "btts", 0.5)])
    _bilhete(conn, "2026-10-12", 1, [(2, "over_2_5", 0.6), (2, "btts", 0.5)],
             origem="manual")
    _bilhete(conn, "2026-10-12", 2, [(3, "over_2_5", 0.6), (4, "over_2_5", 0.6)])

    achados = consistencia.bilhete_incoerente(conn, AGORA)

    assert len(achados) == 1 and achados[0].nivel == ALERTA
    assert "Jogo 1" in achados[0].detalhes[0]
    assert all("Jogo 2" not in d and "Jogo 3" not in d for d in achados[0].detalhes)


def test_chance_fora_de_zero_a_um(tmp_path):
    conn = _conn(tmp_path)
    _bilhete(conn, "2026-10-12", 0, [(1, "over_2_5", 1.0), (2, "btts", 1.2)])
    _bilhete(conn, "2026-10-12", 1, [(3, "over_2_5", 0.0), (4, "btts", None)])

    achados = consistencia.bilhete_incoerente(conn, AGORA)

    assert [a.regra for a in achados] == ["consistencia-bilhete-prob"]
    assert achados[0].titulo.startswith("3 seleção")      # 1.2, 0.0 e None; 1.0 vale


# 6. mercado x placar ------------------------------------------------------------

def _mercado(conn, fixture_id, chave, bateu, prob=0.5):
    conn.execute("INSERT INTO mercados VALUES (?, ?, ?, ?)",
                 (fixture_id, chave, prob, bateu))
    conn.commit()


def test_mercado_conferido_contra_o_placar_e_alerta(tmp_path):
    conn = _conn(tmp_path)
    _jogo(conn, 1, "A", "B", _h(-30), placar=(2, 1))
    _mercado(conn, 1, "over_2_5", 1)      # 3 gols: bateu, certo
    _mercado(conn, 1, "home_win", 1)      # certo
    _mercado(conn, 1, "btts", 0)          # ambos marcaram: errado
    _mercado(conn, 1, "ht_over_0_5", 0)   # depende do intervalo: fora
    _mercado(conn, 1, "escanteios_over_9_5", 0)   # outra familia: fora

    achados = consistencia.mercado_x_placar(conn, AGORA)

    assert [(a.nivel, a.regra) for a in achados] == [
        (ALERTA, "consistencia-mercado-contra-placar")]
    assert "btts" in achados[0].detalhes[0]
    assert achados[0].titulo.startswith("1 mercado")


def test_mercado_conferido_de_jogo_sem_placar_e_alerta(tmp_path):
    conn = _conn(tmp_path)
    _jogo(conn, 1, "A", "B", _h(-30))
    _mercado(conn, 1, "over_2_5", 1)
    _jogo(conn, 2, "C", "D", _h(-30))
    _mercado(conn, 2, "over_2_5", None)     # esperando: normal

    achados = consistencia.mercado_x_placar(conn, AGORA)

    assert [a.regra for a in achados] == ["consistencia-mercado-sem-placar"]
    assert "A x B" in achados[0].detalhes[0]


# 7. previsao reescrita ----------------------------------------------------------

def test_gols_de_um_lado_so_e_alerta(tmp_path):
    conn = _conn(tmp_path)
    _jogo(conn, 1, "A", "B", _h(-5))
    conn.execute("UPDATE previsoes SET gols_casa = 2 WHERE fixture_id = 1")
    conn.commit()

    achados = consistencia.previsao_reescrita(conn, AGORA)

    assert [(a.nivel, a.regra) for a in achados] == [
        (ALERTA, "consistencia-placar-pela-metade")]


def test_previsao_criada_depois_do_jogo_e_aviso_e_a_normal_nao(tmp_path):
    conn = _conn(tmp_path)
    _jogo(conn, 1, "A", "B", _h(-100), placar=(1, 0),
          criado=(AGORA - _h(10)).isoformat())     # 4 dias depois do jogo
    _jogo(conn, 2, "C", "D", _h(-5), placar=(1, 0),
          criado=(AGORA - _h(40)).isoformat())     # criada antes: normal
    _jogo(conn, 3, "E", "F", _h(-20), placar=(1, 0),
          criado=(AGORA - _h(10)).isoformat())     # 10h depois: <1 dia, tolera

    achados = consistencia.previsao_reescrita(conn, AGORA)

    assert [(a.nivel, a.regra) for a in achados] == [
        (AVISO, "consistencia-previsao-reescrita")]
    assert "A x B" in achados[0].detalhes[0]


# O conjunto ----------------------------------------------------------------------

def test_banco_limpo_vira_um_ok_so(tmp_path):
    conn = _conn(tmp_path)
    _jogo(conn, 1, "A", "B", _h(-30), placar=(1, 1))
    _mercado(conn, 1, "draw", 1)

    achados = consistencia.validacao_cruzada(conn, AGORA)

    assert [(a.nivel, a.regra) for a in achados] == [(OK, "consistencia")]


def test_banco_sem_as_tabelas_so_avisa_e_o_vigia_registra_a_regra(tmp_path):
    conn = sqlite3.connect(tmp_path / "velho.db")   # sem nenhuma tabela

    achados = consistencia.validacao_cruzada(conn, AGORA)

    assert {a.nivel for a in achados} == {AVISO}
    assert len(achados) == len(consistencia.REGRAS)
    assert vigia.validacao_cruzada is consistencia.validacao_cruzada


def test_duplicata_com_a_hora_virando_o_dia_e_defeito_velho_sai_da_conta(tmp_path):
    conn = _conn(tmp_path)
    _jogo(conn, 1, "A", "B", _h(5.5))      # 23h30 em Brasilia
    _jogo(conn, 2, "A", "B", _h(6.5))      # 00h30 do dia seguinte
    _jogo(conn, 3, "C", "D", _h(-24 * 40), placar=(20, 0))   # 40 dias atras
    _jogo(conn, 4, "E", "F", _h(10))
    _jogo(conn, 5, "E", "G", _h(10.5))
    _jogo(conn, 6, "H", "E", _h(11))       # E em tres jogos a menos de 2h

    assert len(consistencia.jogo_duplicado(conn, AGORA)) == 1
    assert consistencia.placar_impossivel(conn, AGORA) == []
    assert consistencia.time_em_dois_jogos(conn, AGORA)[0].titulo.startswith("3 caso")
