"""
O mesmo jogo em varias fontes, no banco (casos/identidade.py,
banco/identidade.py): a previsao de uma fonte conferida pelo placar de outra,
sem reescrever o que ja estava conferido, sem juntar duas vezes.
"""

import sqlite3
from datetime import UTC, datetime, timedelta

import pytest

import banco
from banco import conexao, migracoes
from casos import identidade, resultados_recentes
from coleta import do_flashscore
from fontes import fonte_bsd as bsd
from fontes import identidade_do_jogo as idj

AGORA = datetime(2026, 10, 12, 12, 0, tzinfo=UTC)
ORG, PLANILHA, FOTMOB = 564698, 926475334, 3_005_868_088


def _estrutura(caminho):
    conn = sqlite3.connect(caminho)
    try:
        return sorted(conn.execute(
            "SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL"
        ).fetchall())
    finally:
        conn.close()


# --------------------------------------------------------------------------
# A migracao
# --------------------------------------------------------------------------


@pytest.mark.parametrize("parar_em", range(1, 8))
def test_banco_parado_em_qualquer_passo_chega_a_mesma_estrutura(
        tmp_path, monkeypatch, parar_em):
    parado = tmp_path / "parado.db"
    todas = list(migracoes.MIGRACOES)
    monkeypatch.setattr(migracoes, "MIGRACOES", todas[:parar_em])
    conexao._abrir(parado).close()
    monkeypatch.setattr(migracoes, "MIGRACOES", todas)
    conexao._abrir(parado).close()
    novo = tmp_path / "novo.db"
    conexao._abrir(novo).close()
    assert _estrutura(parado) == _estrutura(novo)


def test_o_passo_8_acrescenta_a_tabela_e_a_coluna_sem_tocar_nas_previsoes(
        tmp_path, monkeypatch):
    caminho = tmp_path / "h.db"
    monkeypatch.setattr(migracoes, "MIGRACOES", migracoes.MIGRACOES[:7])
    conn = conexao._abrir(caminho)
    conn.execute("INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, "
                 "data_jogo, gols_casa, gols_fora) VALUES (7, 'a', 'a', 'd', 2, 1)")
    conn.commit()
    conn.close()
    monkeypatch.undo()
    conn = conexao._abrir(caminho)
    assert conn.execute("SELECT gols_casa, gols_fora, fonte_do_placar "
                        "FROM previsoes").fetchall() == [(2, 1, None)]
    assert conn.execute("SELECT COUNT(*) FROM jogos_fontes").fetchone() == (0,)
    conn.close()


# --------------------------------------------------------------------------
# Conferir pelo jogo
# --------------------------------------------------------------------------


def _previsao(db, fixture_id, liga, casa, fora, quando, placar=None):
    conn = conexao._abrir(db)
    with conn:
        conn.execute(
            "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo, "
            "liga, casa, fora, gols_casa, gols_fora) "
            "VALUES (?, 'x', 'x', ?, ?, ?, ?, ?, ?)",
            (fixture_id, quando.strftime("%Y-%m-%dT%H:%M:%SZ"), liga, casa, fora,
             *(placar or (None, None))))
        conn.executemany("INSERT INTO mercados VALUES (?, ?, 0.6, NULL)",
                         [(fixture_id, "over_2_5"), (fixture_id, "btts")])
    conn.close()


def _resultado(fixture_id, liga, casa, fora, quando, gols, ht=None, **mais):
    return {"fixture_id": fixture_id, "league": liga, "home": casa, "away": fora,
            "date": quando.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "home_goals": gols[0], "away_goals": gols[1],
            "home_goals_ht": ht[0] if ht else None,
            "away_goals_ht": ht[1] if ht else None, "referee": None, **mais}


def _barca_na_bsd(quando):
    """O jogo da conferencia, como o FotMob o escreve (e com o id dele)."""
    return _resultado(FOTMOB, "Primera Division", "Barcelona", "Getafe", quando,
                      (3, 0))


def _conferir(db, resultados, **kw):
    prontos, resumo = identidade.unificar(db, resultados, agora=AGORA, **kw)
    return (banco.conferir_previsoes(db, prontos),
            banco.conferir_mercados(db, prontos), prontos, resumo)


def _placar(db, fixture_id):
    conn = sqlite3.connect(db)
    try:
        return conn.execute("SELECT gols_casa, gols_fora, fonte_do_placar FROM "
                            "previsoes WHERE fixture_id = ?", (fixture_id,)).fetchone()
    finally:
        conn.close()


def test_previsao_da_football_data_org_e_conferida_pelo_placar_da_bsd(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, ORG, "Primera Division", "FC Barcelona", "Getafe CF", quando)
    fotmob = _barca_na_bsd(quando)
    conferidas, mercados, _, resumo = _conferir(db, [fotmob])
    assert (conferidas, mercados) == (1, 2)
    assert _placar(db, ORG) == (3, 0, "fotmob")
    assert [x["fixture_id"] for x in resumo["de_outra_fonte"]] == [ORG]
    # E a previsao do proprio FotMob, se houvesse, fica com a marca dele.


def test_antes_da_mudanca_o_mesmo_caso_ficava_em_aberto(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, ORG, "Primera Division", "FC Barcelona", "Getafe CF", quando)
    fotmob = _barca_na_bsd(quando)
    # So pelo id, como a conferencia fazia ate 12/10/2026:
    assert banco.conferir_previsoes(db, [fotmob]) == 0
    assert _placar(db, ORG) == (None, None, None)


def test_placar_com_o_id_proprio_continua_como_era(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, FOTMOB, "Primera Division", "Barcelona", "Getafe", quando)
    fotmob = _barca_na_bsd(quando)
    conferidas, _, prontos, resumo = _conferir(db, [fotmob])
    assert conferidas == 1
    assert prontos == [fotmob]               # a mesma linha, sem mexer
    assert resumo["de_outra_fonte"] == []
    assert _placar(db, FOTMOB) == (3, 0, "fotmob")


def test_o_calendario_k_traz_placar_da_bsd_com_id_de_planilha(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, PLANILHA, "Campeonato Turco", "Eyupspor", "Goztep", quando)
    k = _resultado(PLANILHA, "Campeonato Turco", "Eyupspor", "Goztep", quando, (0, 4),
                   fonte_do_placar="fotmob")
    _conferir(db, [k])
    assert _placar(db, PLANILHA) == (0, 4, "fotmob")


def test_placar_da_planilha_com_o_proprio_id_diz_que_veio_da_planilha(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, PLANILHA, "Campeonato Turco", "Eyupspor", "Goztep", quando)
    _conferir(db, [_resultado(PLANILHA, "Campeonato Turco", "Eyupspor", "Goztep",
                              quando, (0, 4))])
    assert _placar(db, PLANILHA) == (0, 4, idj.PLANILHA)


def test_previsao_ja_conferida_nunca_e_reescrita_nem_por_fonte_de_maior_precedencia(
        tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, PLANILHA, "Campeonato Turco", "Eyupspor", "Goztep", quando, (0, 3))
    conferidas, _, _, _ = _conferir(db, [
        _resultado(FOTMOB, "Campeonato Turco", "Eyupspor", "Goztep", quando, (0, 4))])
    assert conferidas == 0
    assert _placar(db, PLANILHA)[:2] == (0, 3)


def test_fontes_que_discordam_valem_pela_precedencia_e_ficam_registradas(
        tmp_path, caplog):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, PLANILHA, "Campeonato Turco", "Eyupspor", "Goztep", quando)
    com_o_id_da_planilha = _resultado(PLANILHA, "Campeonato Turco", "Eyupspor",
                                      "Goztep", quando, (0, 3))
    da_bsd = _resultado(FOTMOB, "Campeonato Turco", "Eyupspor", "Goztep", quando,
                           (0, 4))
    with caplog.at_level("WARNING"):
        _, _, _, resumo = _conferir(db, [com_o_id_da_planilha, da_bsd])
    assert _placar(db, PLANILHA) == (0, 4, "fotmob")        # FotMob > planilha
    assert resumo["divergencias"] == 1
    assert "discordam" in caplog.text and "0x3" in caplog.text
    conn = sqlite3.connect(db)
    placares = conn.execute("SELECT fonte, gols_casa, gols_fora FROM jogos_fontes "
                            "ORDER BY fonte").fetchall()
    conn.close()
    assert placares == [("fotmob", 0, 4), ("planilha", 0, 3)]   # as duas ficam


def test_intervalo_vem_da_fonte_que_o_tem_e_decide_o_mercado_de_tempo(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, ORG, "Primera Division", "FC Barcelona", "Getafe CF", quando)
    conn = sqlite3.connect(db)
    conn.execute("INSERT INTO mercados VALUES (?, 'ht_over_0_5', 0.5, NULL)", (ORG,))
    conn.commit()
    conn.close()
    fotmob = _resultado(FOTMOB, "Primera Division", "Barcelona", "Getafe", quando,
                        (3, 0), ht=(1, 0))
    _, mercados, prontos, _ = _conferir(db, [fotmob])
    assert mercados == 3                                  # inclusive o do 1o tempo
    alias = next(r for r in prontos if r["fixture_id"] == ORG)
    assert alias["id_de_origem"] == str(FOTMOB)


def test_jogo_sem_placar_em_nenhuma_fonte_fica_aberto(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, ORG, "Primera Division", "FC Barcelona", "Getafe CF", quando)
    conferidas, _, _, resumo = _conferir(db, [])
    assert conferidas == 0
    assert resumo["de_outra_fonte"] == []


def test_outro_jogo_do_mesmo_dia_nao_empresta_placar(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, ORG, "Primera Division", "FC Barcelona", "Getafe CF", quando)
    outro = _resultado(FOTMOB, "Primera Division", "Real Madrid", "Villarreal",
                       quando, (1, 0))
    assert _conferir(db, [outro])[0] == 0


def test_juntar_duas_vezes_nao_duplica_nem_muda_nada(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, ORG, "Primera Division", "FC Barcelona", "Getafe CF", quando)
    fotmob = _barca_na_bsd(quando)

    def tabela():
        conn = sqlite3.connect(db)
        try:
            return conn.execute(
                "SELECT * FROM jogos_fontes ORDER BY fonte, id_na_fonte").fetchall()
        finally:
            conn.close()

    identidade.unificar(db, [fotmob], agora=AGORA)
    primeira = tabela()
    identidade.unificar(db, [fotmob], agora=AGORA)
    identidade.unificar(db, [], agora=AGORA)        # a fonte some da lista: fica
    assert tabela() == primeira
    assert len(primeira) == 2
    assert len({linha[2] for linha in primeira}) == 1       # um jogo_id so


def test_placar_que_a_fonte_ja_nao_lista_continua_valendo_nas_proximas_rodadas(
        tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, ORG, "Primera Division", "FC Barcelona", "Getafe CF", quando)
    identidade.unificar(db, [_resultado(FOTMOB, "Primera Division", "Barcelona",
                                        "Getafe", quando, (3, 0))], agora=AGORA)
    # Na rodada seguinte o FotMob nao trouxe a linha (saiu da janela dele).
    prontos, _ = identidade.unificar(db, [], agora=AGORA)
    assert [(r["fixture_id"], r["home_goals"]) for r in prontos] == [(ORG, 3)]


def test_jogo_fora_de_jogo_nao_e_aberto(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, ORG, "Primera Division", "Rayo", "Athletic Club", quando)
    banco.guardar_fora_de_jogo(db, [(ORG, "POSTPONED", quando.isoformat())])
    assert banco.previsoes_vistas(db, (AGORA - timedelta(days=3)).isoformat(),
                                  AGORA.isoformat())[0]["aberta"] is False


def test_adiado_que_ganhou_horario_novo_volta_a_ser_aberto(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, ORG, "Primera Division", "Getafe", "Levante", quando)
    banco.guardar_fora_de_jogo(
        db, [(ORG, "POSTPONED", (quando - timedelta(hours=17)).isoformat())])
    assert banco.previsoes_vistas(db, (AGORA - timedelta(days=3)).isoformat(),
                                  AGORA.isoformat())[0]["aberta"] is True


def test_ids_do_mesmo_jogo_acha_o_irmao_da_bsd(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, PLANILHA, "Campeonato Turco", "Eyupspor", "Goztep", quando)
    identidade.unificar(db, [_resultado(FOTMOB, "Campeonato Turco", "Eyupspor",
                                        "Goztep", quando, (0, 4))], agora=AGORA)
    assert banco.ids_do_mesmo_jogo(db, [PLANILHA, 1], idj.FOTMOB) == {
        PLANILHA: str(FOTMOB)}


def test_resultado_da_planilha_acha_a_previsao_feita_com_o_id_da_bsd(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    da_bsd = bsd.BASE_ID + 7
    _previsao(db, da_bsd, "Campeonato Turco", "Eyupspor", "Goztep", quando)
    identidade.unificar(db, [_resultado(PLANILHA, "Campeonato Turco", "Eyupspor",
                                        "Goztep", quando, (0, 4))], agora=AGORA)
    assert set(resultados_recentes._previsto(db, [PLANILHA, 1])) == {PLANILHA}


def test_linha_igual_nao_e_reescrita(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    o = idj.observacao(idj.FOTMOB, "3000000001", "L", "A", "B", quando.isoformat(),
                       (1, 0))
    assert len(banco.guardar_observacoes(db, [o])) == 1
    conn = sqlite3.connect(db)
    conn.execute("UPDATE jogos_fontes SET mudou_em = 'antes'")
    conn.commit()
    # A mesma observacao, e outra sem placar nenhum: nada muda, e o placar fica.
    assert banco.guardar_observacoes(db, [o]) == []
    banco.guardar_observacoes(db, [idj.observacao(
        idj.FOTMOB, "3000000001", "L", "A", "B", quando.isoformat())])
    linha = conn.execute("SELECT gols_casa, gols_fora, mudou_em FROM jogos_fontes"
                         ).fetchone()
    conn.close()
    assert linha == (1, 0, "antes")


def test_quem_deixa_de_ser_o_mesmo_jogo_ganha_jogo_id_proprio(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    desde = (AGORA - timedelta(days=15)).isoformat()
    banco.guardar_observacoes(db, [
        idj.observacao(idj.FOOTBALL_DATA_ORG, "1", "L", "Torino", "Genoa",
                       quando.isoformat()),
        idj.observacao(idj.FOTMOB, "3000000001", "L", "Torino", "Genoa",
                       quando.isoformat())])

    def jogos():
        identidade._juntar(db, desde)
        return {o["fonte"]: o["jogo_id"] for o in banco.observacoes_desde(db, desde)}

    ligados = jogos()
    assert ligados[idj.FOOTBALL_DATA_ORG] == ligados[idj.FOTMOB]
    assert jogos() == ligados                      # de novo: nada muda
    # O FotMob corrige o dia do jogo: deixam de ser o mesmo.
    banco.guardar_observacoes(db, [idj.observacao(
        idj.FOTMOB, "3000000001", "L", "Torino", "Genoa",
        (quando + timedelta(days=4)).isoformat())])
    separados = jogos()
    assert separados[idj.FOOTBALL_DATA_ORG] != separados[idj.FOTMOB]


def test_id_de_texto_do_flashscore_nao_confunde_o_irmao_de_ninguem(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    banco.guardar_observacoes(db, [
        idj.observacao(idj.FOTMOB, "3000000001", "L", "A", "B", quando.isoformat(),
                       (1, 0)),
        idj.observacao(idj.FLASHSCORE, "123456ab", "L", "A", "B", quando.isoformat(),
                       (1, 0))])
    identidade._juntar(db, (AGORA - timedelta(days=15)).isoformat())
    assert banco.ids_do_mesmo_jogo(db, [123456], idj.FOTMOB) == {}


def test_placar_so_do_flashscore_nao_derruba_a_busca_do_intervalo(
        tmp_path, monkeypatch):
    from coleta.da_bsd import historico
    from fontes import fonte_bsd
    from nucleo import opcoes
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, FOTMOB + 5, "Campeonato Uruguaio", "Nacional", "Penarol", quando)
    conn = sqlite3.connect(db)
    conn.execute("INSERT INTO mercados VALUES (?, 'ht_over_0_5', 0.5, NULL)",
                 (FOTMOB + 5,))
    conn.commit()
    conn.close()

    def reserva(_pendentes):
        return [idj.observacao(idj.FLASHSCORE, "8tZ2dcNb", "Campeonato Uruguaio",
                               "Nacional", "Penarol", quando.isoformat(), (2, 2))]

    prontos = identidade.unificar(db, [], reserva=reserva, agora=AGORA)[0]
    assert prontos[0]["id_de_origem"] == "8tZ2dcNb"
    monkeypatch.setattr(opcoes, "BANCO", str(db))
    monkeypatch.setattr(fonte_bsd, "detalhes", lambda _id: pytest.fail("pediu"))
    historico.completar_com_detalhes_da_bsd(prontos)      # nao levanta


def test_rodizio_das_ligas_do_flashscore_cobre_todas_com_o_tempo(monkeypatch):
    ligas = ["Campeonato Uruguaio", "Campeonato Esloveno", "Campeonato Cazaque",
             "Campeonato Lituano", "Campeonato Georgiano", "Campeonato Albanês"]
    lidas = set()
    monkeypatch.setattr(do_flashscore.flashscore, "jogos_da_temporada",
                        lambda liga, _ano: lidas.add(liga) or [])
    pendentes = [{"fixture_id": n, "league": liga, "date": AGORA.isoformat()}
                 for n, liga in enumerate(ligas)]
    for rodada in range(len(ligas)):
        do_flashscore.observacoes_de_reserva(pendentes, AGORA + timedelta(
            seconds=rodada * do_flashscore.SEGUNDOS_ENTRE_EXECUCOES))
    assert lidas == set(ligas)


def test_a_tabela_perde_o_que_passou_de_60_dias(tmp_path):
    db = tmp_path / "h.db"
    velho = AGORA - timedelta(days=90)
    banco.guardar_observacoes(db, [idj.observacao(
        idj.FOTMOB, "3000000009", "L", "A", "B", velho.isoformat(), (1, 0))])
    identidade.unificar(db, [], agora=AGORA)
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT COUNT(*) FROM jogos_fontes").fetchone() == (0,)
    conn.close()


# --------------------------------------------------------------------------
# O Flashscore como ultimo recurso
# --------------------------------------------------------------------------


def test_flashscore_so_e_perguntado_quando_nenhuma_outra_fonte_tem_placar(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, FOTMOB + 5, "Campeonato Uruguaio", "Nacional", "Penarol", quando)
    _previsao(db, ORG, "Primera Division", "FC Barcelona", "Getafe CF", quando)
    perguntas = []

    def reserva(pendentes):
        perguntas.append([p["fixture_id"] for p in pendentes])
        return [idj.observacao(idj.FLASHSCORE, "AbCd", "Campeonato Uruguaio",
                               "Club Nacional", "CA Penarol", quando.isoformat(),
                               (2, 2))]

    fotmob = _barca_na_bsd(quando)
    conferidas, _, _, resumo = _conferir(db, [fotmob], reserva=reserva)
    # A do Barcelona ja tinha placar do FotMob: so a do Uruguaio vai ao Flashscore.
    assert perguntas == [[FOTMOB + 5]]
    assert conferidas == 2 and _placar(db, FOTMOB + 5) == (2, 2, "flashscore")
    assert resumo["por_fonte"] == {"flashscore": 1, "fotmob": 1}


def test_flashscore_perde_para_qualquer_outra_fonte(tmp_path):
    db = tmp_path / "h.db"
    quando = AGORA - timedelta(hours=20)
    _previsao(db, PLANILHA, "Campeonato Uruguaio", "Nacional", "Penarol", quando)
    banco.guardar_observacoes(db, [idj.observacao(
        idj.FLASHSCORE, "AbCd", "Campeonato Uruguaio", "Club Nacional", "CA Penarol",
        quando.isoformat(), (2, 2))])
    _conferir(db, [_resultado(PLANILHA, "Campeonato Uruguaio", "Nacional", "Penarol",
                              quando, (2, 1))])
    assert _placar(db, PLANILHA) == (2, 1, idj.PLANILHA)


def test_reserva_que_falha_nao_derruba_a_conferencia(tmp_path, caplog):
    db = tmp_path / "h.db"
    _previsao(db, FOTMOB, "Campeonato Uruguaio", "Nacional", "Penarol",
              AGORA - timedelta(hours=20))

    def quebrada(_pendentes):
        raise RuntimeError("Flashscore fora")

    with caplog.at_level("WARNING"):
        conferidas = _conferir(db, [], reserva=quebrada)[0]
    assert conferidas == 0 and "Flashscore fora" in caplog.text


def test_jogo_que_ainda_nao_acabou_ou_e_antigo_demais_nao_vai_ao_flashscore(tmp_path):
    db = tmp_path / "h.db"
    _previsao(db, FOTMOB, "Campeonato Uruguaio", "Nacional", "Penarol",
              AGORA - timedelta(hours=1))
    _previsao(db, FOTMOB + 1, "Campeonato Uruguaio", "Danubio", "Wanderers",
              AGORA - timedelta(days=15))
    perguntas = []
    _conferir(db, [], reserva=lambda p: perguntas.append(p) or [])
    assert perguntas == []


def test_observacoes_do_flashscore_so_das_ligas_e_dias_pedidos(monkeypatch):
    liga = "Campeonato Uruguaio"
    quando = AGORA - timedelta(hours=20)
    chamadas = []

    def jogos(da_liga, ano):
        chamadas.append((da_liga, ano))
        return [{"id": "a", "inicio": quando.isoformat(), "casa": "Nacional",
                 "fora": "Penarol", "gols": [1, 0]},
                {"id": "b", "inicio": (quando - timedelta(days=30)).isoformat(),
                 "casa": "Danubio", "fora": "Wanderers", "gols": [0, 0]}]

    monkeypatch.setattr(do_flashscore.flashscore, "jogos_da_temporada", jogos)
    pendentes = [{"fixture_id": 1, "league": liga, "date": quando.isoformat()},
                 {"fixture_id": 2, "league": "Premier League",
                  "date": quando.isoformat()}]
    saida = do_flashscore.observacoes_de_reserva(pendentes)
    assert [o["id"] for o in saida] == ["a"] and len(chamadas) == 1
    assert saida[0]["fonte"] == idj.FLASHSCORE and saida[0]["gols"] == (1, 0)


def test_flashscore_fora_do_ar_devolve_o_que_ja_leu(monkeypatch, caplog):
    def jogos(_liga, _ano):
        raise do_flashscore.flashscore.ErroDoFlashscore("sem resposta")

    monkeypatch.setattr(do_flashscore.flashscore, "jogos_da_temporada", jogos)
    with caplog.at_level("WARNING"):
        saida = do_flashscore.observacoes_de_reserva([{
            "fixture_id": 1, "league": "Campeonato Uruguaio",
            "date": AGORA.isoformat()}])
    assert saida == [] and "Flashscore fora" in caplog.text
