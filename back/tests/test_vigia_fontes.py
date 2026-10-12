"""
O vigia das fontes de placar: duas fontes discordando e previsao aberta com o
placar em outra fonte (tabela jogos_fontes).
"""

import sqlite3
from datetime import UTC, datetime, timedelta

import banco
from casos import identidade
from ferramentas import vigia
from ferramentas.vigia_regras import AVISO, OK
from ferramentas.vigia_regras import fontes as regras
from fontes import identidade_do_jogo as idj

AGORA = datetime(2026, 10, 12, 12, 0, tzinfo=UTC)
QUANDO = AGORA - timedelta(hours=20)


def _niveis(achados):
    return {a.regra: a.nivel for a in achados}


def _lado_a_lado(tmp_path, placar_fotmob, placar_planilha):
    db = tmp_path / "h.db"
    conn = banco._abrir(db)
    banco.guardar_observacoes(db, [
        idj.observacao(idj.FOTMOB, "3000000001", "L", "Eyupspor", "Goztep",
                       QUANDO.isoformat(), placar_fotmob),
        idj.observacao(idj.PLANILHA, "900000001", "L", "Eyupspor", "Goztep",
                       QUANDO.isoformat(), placar_planilha)])
    identidade.unificar(db, [], agora=AGORA)
    conn.close()
    return db


def test_fontes_que_concordam_estao_em_ordem(tmp_path):
    db = _lado_a_lado(tmp_path, (0, 4), (0, 4))
    conn = sqlite3.connect(db)
    assert _niveis(regras.fontes_divergentes(conn, AGORA)) == {"fontes-divergentes": OK}


def test_fontes_que_discordam_viram_aviso_com_quem_disse_o_que(tmp_path):
    db = _lado_a_lado(tmp_path, (0, 4), (0, 3))
    conn = sqlite3.connect(db)
    achado = regras.fontes_divergentes(conn, AGORA)[0]
    assert achado.nivel == AVISO
    assert any("fotmob 0x4" in d and "planilha 0x3" in d for d in achado.detalhes)


def test_previsao_aberta_com_placar_em_outra_fonte_e_aviso(tmp_path):
    db = tmp_path / "h.db"
    conn = banco._abrir(db)
    conn.execute("INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, "
                 "data_jogo, liga, casa, fora) VALUES (900000001, 'x', 'x', ?, 'L', "
                 "'Eyupspor', 'Goztep')", (QUANDO.strftime("%Y-%m-%dT%H:%M:%SZ"),))
    conn.commit()
    banco.guardar_observacoes(db, [
        idj.observacao(idj.PLANILHA, "900000001", "L", "Eyupspor", "Goztep",
                       QUANDO.isoformat()),
        idj.observacao(idj.FOTMOB, "3000000001", "L", "Eyupspor", "Goztep",
                       QUANDO.isoformat(), (0, 4))])
    # Ligados, mas ainda nao conferidos (o que o vigia pega: a conferencia nao rodou).
    grupos = identidade._juntar(db, (AGORA - timedelta(days=3)).isoformat())
    assert len(grupos) == 1
    achado = regras.placar_em_outra_fonte(conn, AGORA)[0]
    assert achado.nivel == AVISO and "id 900000001" in achado.detalhes[0]
    # Conferida pela conferencia por jogo, o aviso some.
    prontos, _ = identidade.unificar(db, [], agora=AGORA)
    banco.conferir_previsoes(db, prontos)
    assert regras.placar_em_outra_fonte(conn, AGORA)[0].nivel == OK
    conn.close()


def test_o_vigia_inteiro_roda_as_regras_das_fontes_e_banco_antigo_vira_aviso(tmp_path):
    (tmp_path / "dados").mkdir()
    conn = sqlite3.connect(tmp_path / "historico.db")
    conn.execute("CREATE TABLE previsoes (fixture_id INTEGER)")
    conn.commit()
    conn.close()
    achados = vigia.conferir(tmp_path, AGORA)
    assert any(a.regra == "fontes_divergentes" and a.nivel == AVISO for a in achados)
