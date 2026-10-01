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


def test_roteiro_da_selecao_volta_igual(tmp_path):
    # Em 01/10/2026 o primeiro roteiro do dia barrou a gravacao de todos.
    db = tmp_path / "h.db"
    com_roteiro = {**DE_ANTES, "selecoes": [
        {**DE_ANTES["selecoes"][1], "roteiro": "Jogo aberto"}]}
    banco.gravar_bilhetes(db, "2026-09-30", [com_roteiro])
    lidos = [b for _, b in banco.bilhetes_gravados(db)]
    assert json.dumps(lidos) == json.dumps([com_roteiro])


def test_todo_campo_do_bilhete_guardado_tem_coluna():
    # O tipo do bilhete (modelo/bilhetes/tipos.py) e o que o gerador pode por:
    # campo novo nele sem coluna no banco reprova aqui, e nao na producao.
    from banco import bilhetes_do_dia
    from modelo.bilhetes import tipos
    so_dos_feitos_a_mao = {"linha", "chance"}
    assert set(tipos.Selecao.__annotations__) - so_dos_feitos_a_mao <= (
        bilhetes_do_dia.CAMPOS_DA_SELECAO)
    assert set(tipos.Bilhete.__annotations__) - so_dos_feitos_a_mao <= {
        *bilhetes_do_dia.CAMPOS_DO_BILHETE, "selecoes", "dia"}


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


# --------------------------------------------------------------------------
# O antes e o depois dos jogos e os extras em tabelas (passo 5)
# --------------------------------------------------------------------------

DESFALQUES = {"casa": [{"jogador": "A", "motivo": "lesao", "volta": "dúvida"}],
              "fora": []}
ESCALACAO = {"tipo": "confirmada",
             "casa": {"formacao": "4-3-3", "titulares": ["G", "Z1", "Z2"]},
             "fora": {"formacao": "3-5-2", "titulares": ["H"]}}
LANCES = [{"tipo": "gol", "lado": "casa", "minuto": "16'", "jogador": "",
           "placar": [1, 0]},
          {"tipo": "amarelo", "lado": "fora", "minuto": "30'", "jogador": "B",
           "placar": [1, 0]}]
ESTATISTICAS = {"escanteios": [6, 3], "xg": [1.0, 0.64],
                "por_tempo": {"1t": {"escanteios": [2, 0], "xg": [0.0, 0.2]},
                              "2t": {"escanteios": [4, 3], "xg": [1.0, 0.44]}},
                "versao": 3}


def _previsao(db, fixture_id=1):
    conn = conexao._abrir(db)
    conn.execute("INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, "
                 "data_jogo, gols_casa, gols_fora) VALUES (?, 'x', 'x', "
                 "'2026-09-30T18:00:00Z', 1, 0)", (fixture_id,))
    conn.commit()
    conn.close()


def test_detalhe_do_jogo_volta_igual(tmp_path):
    db = tmp_path / "h.db"
    _previsao(db)
    banco.guardar_antes_do_jogo(db, [{
        "fixture_id": 1, "league": "L", "utc_date": "2099-01-01T00:00:00Z",
        "desfalques": DESFALQUES, "escalacao": ESCALACAO}])
    banco.guardar_depois_do_jogo(db, {1: {"lances": LANCES,
                                          "estatisticas": ESTATISTICAS,
                                          "escalacao": ESCALACAO}})
    jogo = banco.jogo_guardado(db, 1)
    assert json.dumps([jogo["desfalques"], jogo["escalacao_prevista"], jogo["lances"],
                       jogo["estatisticas"], jogo["escalacao"]]) == json.dumps(
        [DESFALQUES, ESCALACAO, LANCES, ESTATISTICAS, ESCALACAO])
    assert banco.placar_e_xg(db, [1]) == {1: ((1, 0), [1.0, 0.64])}


def test_sem_lance_nenhum_e_diferente_de_nao_ter_lido(tmp_path):
    db = tmp_path / "h.db"
    _previsao(db, 1)
    _previsao(db, 2)
    banco.guardar_depois_do_jogo(db, {1: {"lances": []}, 2: {"lances": None}})
    assert banco.jogo_guardado(db, 1)["lances"] == []
    assert banco.jogo_guardado(db, 2)["lances"] is None


def test_lance_com_campo_sem_coluna_e_recusado(tmp_path):
    db = tmp_path / "h.db"
    with pytest.raises(ValueError, match="assistencia"):
        banco.guardar_depois_do_jogo(db, {1: {"lances": [
            {**LANCES[0], "assistencia": "C"}]}})


def test_detalhes_em_json_viram_tabelas(tmp_path, monkeypatch):
    db = tmp_path / "h.db"
    monkeypatch.setattr(migracoes, "MIGRACOES", migracoes.MIGRACOES[:4])
    _previsao(db)
    conn = sqlite3.connect(db)
    conn.execute("UPDATE previsoes SET extras = ?",
                 (json.dumps({"escanteios": [6.2, 4.4, 1.5],
                              "cartoes": [2.1, 2.7, 1.0]}),))
    conn.execute("INSERT INTO antes_do_jogo VALUES (1, 'L', 'd', 'v', ?, ?)",
                 (json.dumps(DESFALQUES), json.dumps(ESCALACAO)))
    conn.execute("INSERT INTO depois_do_jogo VALUES (1, 'g', ?, ?, 'null')",
                 (json.dumps(LANCES), json.dumps(ESTATISTICAS)))
    conn.commit()
    conn.close()
    monkeypatch.undo()

    conexao._abrir(db).close()  # como o pipeline: migra antes de ler
    jogo = banco.jogo_guardado(db, 1)
    assert jogo["desfalques"] == DESFALQUES
    assert jogo["escalacao_prevista"] == ESCALACAO
    assert jogo["escalacao"] is None
    assert json.dumps(jogo["lances"]) == json.dumps(LANCES)
    assert json.dumps(jogo["estatisticas"]) == json.dumps(ESTATISTICAS)
    assert banco.previsoes_dos_jogos(db, [1])[1]["extras"] == {
        "escanteios": [6.2, 4.4, 1.5], "cartoes": [2.1, 2.7, 1.0]}
