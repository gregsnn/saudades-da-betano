import json
import sqlite3

import pytest

import banco
from banco import conexao, migracoes


def _estrutura(caminho):
    conn = sqlite3.connect(caminho)
    try:
        return sorted(conn.execute(
            "SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL"
        ).fetchall())
    finally:
        conn.close()


def test_banco_novo_sai_na_ultima_versao(tmp_path):
    conn = conexao._abrir(tmp_path / "h.db")
    assert migracoes.versao(conn) == migracoes.MIGRACOES[-1][0]
    conn.close()


def test_abrir_de_novo_nao_refaz_nada(tmp_path):
    caminho = tmp_path / "h.db"
    conexao._abrir(caminho).close()
    antes = _estrutura(caminho)
    conn = sqlite3.connect(caminho)
    assert migracoes.migrar(conn) == 0
    conn.close()
    assert _estrutura(caminho) == antes


def test_os_numeros_sobem_de_um_em_um():
    assert [n for n, _, _ in migracoes.MIGRACOES] == list(
        range(1, len(migracoes.MIGRACOES) + 1))


def test_banco_de_antes_das_migracoes_fica_igual_a_um_novo(tmp_path):
    # Como era o banco em 30/09/2026: tabelas criadas ao abrir, sem
    # user_version, com mercados ainda no formato velho de 8 colunas.
    velho = tmp_path / "velho.db"
    conn = sqlite3.connect(velho)
    conn.executescript("""
        CREATE TABLE previsoes (fixture_id INTEGER PRIMARY KEY,
            criado_em TEXT NOT NULL, atualizado_em TEXT NOT NULL,
            data_jogo TEXT NOT NULL, liga TEXT, casa TEXT, fora TEXT,
            lambda_casa REAL, lambda_fora REAL, jogos_casa REAL,
            jogos_fora REAL, versao TEXT, arbitro TEXT, p_casa REAL,
            p_empate REAL, p_fora REAL, p_over_1_5 REAL, p_over_2_5 REAL,
            p_over_3_5 REAL, p_btts REAL, p_casa_marca REAL,
            p_fora_marca REAL, gols_casa INTEGER, gols_fora INTEGER);
        CREATE TABLE mercados (fixture_id INTEGER, chave TEXT, prob REAL,
            bateu INTEGER, liga TEXT, data_jogo TEXT, versao TEXT, faixa INTEGER);
        CREATE TABLE entradas (x);
        INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo)
            VALUES (7, 'a', 'a', '2026-09-01T15:00:00Z');
        INSERT INTO mercados VALUES (7, 'over_2_5', 0.6, 1, 'PL', 'd', 'v', 6);
    """)
    conn.close()

    conexao._abrir(velho).close()
    novo = tmp_path / "novo.db"
    conexao._abrir(novo).close()

    assert _estrutura(velho) == _estrutura(novo)
    conn = sqlite3.connect(velho)
    assert conn.execute("SELECT * FROM mercados").fetchall() == [
        (7, "over_2_5", 0.6, 1)]
    conn.close()


def test_passo_que_falha_desfaz_tudo_e_nao_avanca(tmp_path, monkeypatch):
    caminho = tmp_path / "h.db"
    monkeypatch.setattr(migracoes, "MIGRACOES", migracoes.MIGRACOES[:1])
    conexao._abrir(caminho).close()

    monkeypatch.setattr(migracoes, "MIGRACOES", [
        *migracoes.MIGRACOES,
        (2, "quebra no meio",
         "CREATE TABLE nova (x); INSERT INTO nao_existe VALUES (1);"),
    ])
    conn = sqlite3.connect(caminho)
    with pytest.raises(sqlite3.OperationalError):
        migracoes.migrar(conn)
    assert migracoes.versao(conn) == 1
    assert not conn.execute(
        "SELECT 1 FROM sqlite_master WHERE name = 'nova'").fetchone()
    conn.close()


# --------------------------------------------------------------------------
# Os bilhetes em tabelas (passo 4)
# --------------------------------------------------------------------------

DE_ANTES = {
    "nome": "Múltipla barbada 1", "estrategia": "Múltipla barbada", "tipo": "multipla",
    "origem": "automatico", "criado_em": "2026-09-30T09:00:00Z", "comentario": "c",
    "valor": 10.0, "selecoes": [
        {"fixture_id": 1, "chave": "home_win+over_2_5", "jogo": "A x B", "liga": "L",
         "inicio": "2026-09-30T18:00:00Z", "escudos": ["a.png", None],
         "mercado": "A vence + Mais de 2.5", "prob": 0.31,
         "partes": [{"chave": "home_win", "mercado": "A vence"},
                    {"chave": "over_2_5", "mercado": "Mais de 2.5"}],
         "aproximada": False},
        {"fixture_id": 2, "chave": "btts", "jogo": "C x D", "liga": "L",
         "inicio": "2026-09-30T20:00:00Z", "mercado": "Ambas marcam", "prob": 0.55},
    ],
}
AO_VIVO = {
    "nome": "Ao vivo 1", "estrategia": "Ao vivo barbada", "tipo": "ao_vivo",
    "origem": "automatico", "criado_em": "2026-09-30T19:00:00Z", "comentario": "c",
    "valor": 10.0, "selecoes": [
        {"fixture_id": 3, "chave": "under_2_5", "jogo": "E x F", "liga": "L",
         "inicio": "2026-09-30T18:00:00Z", "mercado": "Menos de 2.5 (aos 57')",
         "prob": 0.71, "escudos": ["e.png", "f.png"],
         "ao_vivo": {"minuto": 57, "placar": [0, 1], "momento": "2º tempo"}},
    ],
}


def test_bilhete_volta_igual_ate_na_ordem_das_chaves(tmp_path):
    db = tmp_path / "h.db"
    banco.gravar_bilhetes(db, "2026-09-30", [DE_ANTES, AO_VIVO])
    lidos = [b for _, b in banco.bilhetes_gravados(db, "2026-09-30")]
    assert json.dumps(lidos, ensure_ascii=False) == json.dumps(
        [DE_ANTES, AO_VIVO], ensure_ascii=False)


def test_regravar_a_mesma_ordem_troca_as_selecoes(tmp_path):
    db = tmp_path / "h.db"
    banco.gravar_bilhetes(db, "2026-09-30", [DE_ANTES])
    banco.gravar_bilhetes(db, "2026-09-30", [AO_VIVO])
    assert [b for _, b in banco.bilhetes_gravados(db)] == [AO_VIVO]


def test_campo_sem_coluna_e_recusado(tmp_path):
    novo = {**AO_VIVO, "selecoes": [{**AO_VIVO["selecoes"][0], "odd": 1.9}]}
    with pytest.raises(ValueError, match="odd"):
        banco.gravar_bilhetes(tmp_path / "h.db", "2026-09-30", [novo])


def test_bilhetes_em_json_viram_tabelas(tmp_path, monkeypatch):
    db = tmp_path / "h.db"
    monkeypatch.setattr(migracoes, "MIGRACOES", migracoes.MIGRACOES[:3])
    conn = conexao._abrir(db)
    conn.executemany("INSERT INTO bilhetes_automaticos VALUES (?, ?, ?)", [
        ("2026-09-30", 0, json.dumps(DE_ANTES, ensure_ascii=False)),
        ("2026-09-30", 1, json.dumps(AO_VIVO, ensure_ascii=False))])
    conn.commit()
    conn.close()
    monkeypatch.undo()

    assert [b for _, b in banco.bilhetes_gravados(db)] == [DE_ANTES, AO_VIVO]


def test_bilhete_em_json_com_campo_desconhecido_nao_migra(tmp_path, monkeypatch):
    db = tmp_path / "h.db"
    monkeypatch.setattr(migracoes, "MIGRACOES", migracoes.MIGRACOES[:3])
    conn = conexao._abrir(db)
    conn.execute("INSERT INTO bilhetes_automaticos VALUES (?, ?, ?)",
                 ("2026-09-30", 0, json.dumps({**AO_VIVO, "odd": 2})))
    conn.commit()
    conn.close()
    monkeypatch.undo()

    with pytest.raises(sqlite3.DataError, match="odd"):
        conexao._abrir(db)
    conn = sqlite3.connect(db)
    assert migracoes.versao(conn) == 3
    conn.close()


def test_ja_tem_ao_vivo_le_o_banco_de_antes_da_migracao(tmp_path, monkeypatch):
    from datetime import UTC, datetime

    from ferramentas import ja_tem_ao_vivo

    db = tmp_path / "h.db"
    monkeypatch.setattr(migracoes, "MIGRACOES", migracoes.MIGRACOES[:3])
    conn = conexao._abrir(db)
    conn.execute("INSERT INTO bilhetes_automaticos VALUES (?, ?, ?)",
                 ("2026-09-30", 0, json.dumps(AO_VIVO)))
    conn.commit()
    conn.close()
    agora = datetime(2026, 9, 30, 19, 0, tzinfo=UTC)
    assert ja_tem_ao_vivo._tipos_do_dia(db, agora) == ["ao_vivo"]
