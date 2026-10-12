"""
A previsao orfa: o jogo que a fonte deixou de listar (27/09/2026: a Serie A
listada por duas fontes, uma parou e 18 previsoes ficaram para sempre sem
placar). O que nao pode acontecer e apagar o jogo de verdade que so espera o
resultado, o que tem bilhete e o adiado.
"""

from datetime import UTC, datetime, timedelta

import banco
from banco import orfas

AGORA = datetime(2026, 10, 11, 20, 0, tzinfo=UTC)


def _iso(delta):
    return (AGORA + delta).strftime("%Y-%m-%dT%H:%M:%SZ")


def _jogo(conn, fixture_id, inicio, atualizado, placar=None, liga="Serie A"):
    conn.execute(
        "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo, "
        "liga, casa, fora, gols_casa, gols_fora) "
        "VALUES (?, ?, ?, ?, ?, 'A', 'B', ?, ?)",
        (fixture_id, _iso(atualizado), _iso(atualizado), _iso(inicio), liga,
         *(placar or (None, None))))
    conn.execute("INSERT INTO mercados (fixture_id, chave, prob) VALUES (?, 'x', 0.5)",
                 (fixture_id,))
    conn.commit()


def _liga_viva(conn, liga="Serie A"):
    """Outro jogo da liga, refeito hoje: a liga segue sendo listada."""
    _jogo(conn, 900, timedelta(days=3), timedelta(hours=-1), liga=liga)


def _ids(db):
    conn = banco._abrir(db)
    try:
        return {r[0] for r in conn.execute("SELECT fixture_id FROM previsoes")}
    finally:
        conn.close()


def test_orfa_futura_e_passada_saem_com_os_mercados(tmp_path):
    db = tmp_path / "h.db"
    conn = banco._abrir(db)
    _liga_viva(conn)
    # Listada no dia 27 e nunca mais: o jogo e daqui a 5 dias.
    _jogo(conn, 1, timedelta(days=5), timedelta(days=-14))
    # O mesmo, ja passado e sem placar.
    _jogo(conn, 2, timedelta(days=-1), timedelta(days=-14))

    removidas = orfas.remover_previsoes_orfas(db, AGORA)

    assert {o["fixture_id"] for o in removidas} == {1, 2}
    assert _ids(db) == {900}
    conn = banco._abrir(db)
    assert conn.execute("SELECT COUNT(*) FROM mercados").fetchone()[0] == 1  # o da 900


def test_jogo_de_verdade_que_espera_o_resultado_fica(tmp_path):
    """Refeito ate o apito: a ultima atualizacao esta a horas do inicio."""
    db = tmp_path / "h.db"
    conn = banco._abrir(db)
    _jogo(conn, 1, timedelta(days=-5), timedelta(days=-5, hours=-2))
    _jogo(conn, 2, timedelta(days=-3), timedelta(days=-3, hours=-1))

    assert orfas.remover_previsoes_orfas(db, AGORA) == []
    assert _ids(db) == {1, 2}


def test_jogo_com_placar_refeito_hoje_e_com_bilhete_ou_adiado_ficam(tmp_path):
    db = tmp_path / "h.db"
    conn = banco._abrir(db)
    _liga_viva(conn)
    _jogo(conn, 1, timedelta(days=-10), timedelta(days=-20), placar=(1, 0))
    _jogo(conn, 2, timedelta(days=5), timedelta(hours=-2))          # refeito hoje
    _jogo(conn, 3, timedelta(days=5), timedelta(days=-14))          # tem bilhete
    conn.execute(
        "INSERT INTO bilhete_selecoes (dia, bilhete, ordem, fixture_id, chave, "
        "ao_vivo) VALUES ('2026-10-10', 1, 1, 3, 'x', 0)")
    _jogo(conn, 4, timedelta(days=5), timedelta(days=-14))          # adiado
    conn.execute("INSERT INTO jogos_fora_de_jogo (fixture_id, status, visto_em) "
                 "VALUES (4, 'POSTPONED', 'x')")
    _jogo(conn, 5, timedelta(days=5), timedelta(days=-14))          # esta e orfa
    conn.commit()

    removidas = orfas.remover_previsoes_orfas(db, AGORA)

    assert [o["fixture_id"] for o in removidas] == [5]
    assert _ids(db) == {1, 2, 3, 4, 900}


def test_muita_orfa_de_uma_vez_e_fonte_fora_do_ar_e_nao_apaga_nada(tmp_path):
    db = tmp_path / "h.db"
    conn = banco._abrir(db)
    _liga_viva(conn)
    for i in range(orfas.MAXIMO_POR_EXECUCAO + 1):
        _jogo(conn, 100 + i, timedelta(days=5), timedelta(days=-14))

    assert orfas.remover_previsoes_orfas(db, AGORA) == []
    assert len(_ids(db)) == orfas.MAXIMO_POR_EXECUCAO + 2


def test_liga_inteira_parada_nao_vira_orfa(tmp_path):
    """Pipeline ou fonte fora do ar: nenhum jogo da liga foi refeito, nenhum e orfa."""
    db = tmp_path / "h.db"
    conn = banco._abrir(db)
    _jogo(conn, 1, timedelta(days=5), timedelta(days=-3))
    _jogo(conn, 2, timedelta(days=-1), timedelta(days=-3))

    assert orfas.remover_previsoes_orfas(db, AGORA) == []
    assert _ids(db) == {1, 2}


def test_selecao_presa_a_orfa_passa_para_o_gemeo_com_placar(tmp_path):
    """Como x Roma (11/10/2026): bilhete ao vivo com o id da fonte que parou."""
    db = tmp_path / "h.db"
    conn = banco._abrir(db)
    _liga_viva(conn)
    _jogo(conn, 1, timedelta(days=-1), timedelta(days=-14))                 # orfa
    _jogo(conn, 2, timedelta(days=-1), timedelta(days=-1, hours=-3), placar=(0, 0))
    conn.execute("UPDATE previsoes SET casa = 'Como 1907', fora = 'AS Roma' "
                 "WHERE fixture_id = 2")
    conn.execute("UPDATE previsoes SET casa = 'Como', fora = 'Roma' "
                 "WHERE fixture_id = 1")
    conn.execute(
        "INSERT INTO bilhete_selecoes (dia, bilhete, ordem, fixture_id, chave, "
        "ao_vivo) VALUES ('2026-10-10', 1, 0, 1, 'x', 1)")
    conn.commit()

    assert orfas.remover_previsoes_orfas(db, AGORA) == []        # tinha bilhete
    conn = banco._abrir(db)
    assert conn.execute("SELECT fixture_id FROM bilhete_selecoes").fetchone() == (2,)
    conn.close()
    # Sem bilhete agora, a orfa sai na rodada seguinte.
    assert [o["fixture_id"] for o in orfas.remover_previsoes_orfas(db, AGORA)] == [1]
