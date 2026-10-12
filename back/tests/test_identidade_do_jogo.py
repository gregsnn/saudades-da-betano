"""
O mesmo jogo em varias fontes (fontes/identidade_do_jogo.py): quem e quem,
quem tem razao no placar e o que nunca pode ser juntado.
"""

from hypothesis import given, settings
from hypothesis import strategies as st

from fontes import fonte_football_data_uk as planilhas
from fontes import fonte_fotmob as fotmob
from fontes import identidade_do_jogo as idj
from nucleo import nomes_de_times as nomes


def obs(fonte, id_, casa, fora, data="2026-10-10T14:00:00Z", gols=None, liga="L",
        gols_ht=None, placar_de=None):
    return idj.observacao(fonte, id_, liga, casa, fora, data, gols, gols_ht,
                          placar_de)


# --------------------------------------------------------------------------
# O nome do time
# --------------------------------------------------------------------------


def test_nome_igual_vale_mais_que_nome_que_so_contem_o_outro():
    assert nomes.semelhanca("Dundee", "Dundee") == 1.0
    assert 0.5 < nomes.semelhanca("Dundee", "Dundee United") < 1.0
    assert nomes.semelhanca("FC Barcelona", "Barcelona") == 1.0
    assert nomes.semelhanca("FC Barcelona", "RCD Espanyol de Barcelona") < 0.8
    assert nomes.semelhanca("Espanyol", "RCD Espanyol de Barcelona") > 0.7


def test_niger_nao_e_nigeria_e_paris_fc_nao_e_o_paris_saint_germain():
    assert nomes.semelhanca("Niger", "Nigeria") < 0.5
    assert nomes.semelhanca("Paris FC", "Paris Saint-Germain") < 0.8
    assert nomes.semelhanca("Paris FC", "Paris FC") == 1.0


def test_abreviatura_de_palavra_vale_se_a_outra_e_inteira():
    assert nomes.semelhanca("Central Esp.", "Central Español") > 0.7
    assert nomes.semelhanca("U. Católica", "Universidad Católica") > 0.7
    # So um comeco de palavra, sem nenhuma inteira, nao basta.
    assert nomes.semelhanca("Niger", "Nigeria") < 0.5


def test_o_manual_vale_nos_dois_sentidos():
    assert nomes.semelhanca("Man City", "Manchester City FC") == 1.0
    assert nomes.semelhanca("Manchester City FC", "Man City") == 1.0


# --------------------------------------------------------------------------
# Juntar o mesmo jogo
# --------------------------------------------------------------------------


def _grupos(observacoes):
    return [[(observacoes[i]["fonte"], observacoes[i]["id"]) for i in g]
            for g in idj.agrupar(observacoes)]


def test_liga_o_mesmo_jogo_de_duas_fontes_por_liga_dia_e_nome():
    grupos = _grupos([
        obs(idj.FOOTBALL_DATA_ORG, "10", "Sporting Clube de Portugal", "SC Braga"),
        obs(idj.FOTMOB, "3000000010", "Sporting CP", "Braga",
            "2026-10-10T14:00:00+00:00"),
    ])
    assert grupos == [[(idj.FOOTBALL_DATA_ORG, "10"), (idj.FOTMOB, "3000000010")]]


def test_o_dundee_e_o_dundee_united_ficam_cada_um_no_seu_jogo():
    """O nome igual vence o que so contem o outro, venha o decoy primeiro ou nao."""
    for ordem in (0, 1):
        a = [obs(idj.FOOTBALL_DATA_ORG, "1", "Dundee United", "Hearts"),
             obs(idj.FOOTBALL_DATA_ORG, "2", "Dundee", "St Mirren")]
        b = [obs(idj.FOTMOB, "3000000001", "Dundee United", "Hearts"),
             obs(idj.FOTMOB, "3000000002", "Dundee", "St Mirren")]
        todas = a + b if ordem else b + a
        grupos = _grupos(todas)
        assert sorted(sorted(g) for g in grupos) == [
            [(idj.FOOTBALL_DATA_ORG, "1"), (idj.FOTMOB, "3000000001")],
            [(idj.FOOTBALL_DATA_ORG, "2"), (idj.FOTMOB, "3000000002")]]


def test_barcelona_e_espanyol_de_barcelona_nao_se_confundem():
    org = [obs(idj.FOOTBALL_DATA_ORG, "1", "FC Barcelona", "Getafe CF"),
           obs(idj.FOOTBALL_DATA_ORG, "2", "RCD Espanyol de Barcelona", "Girona FC")]
    fm = [obs(idj.FOTMOB, "3000000002", "Espanyol", "Girona"),
          obs(idj.FOTMOB, "3000000001", "Barcelona", "Getafe")]
    grupos = _grupos(org + fm)
    assert [(idj.FOOTBALL_DATA_ORG, "1"), (idj.FOTMOB, "3000000001")] in grupos
    assert [(idj.FOOTBALL_DATA_ORG, "2"), (idj.FOTMOB, "3000000002")] in grupos


def test_niger_e_nigeria_em_jogos_diferentes_no_mesmo_dia_nao_se_juntam():
    assert all(len(g) == 1 for g in _grupos([
        obs(idj.FOOTBALL_DATA_ORG, "1", "Niger", "Mali", liga="Amistosos"),
        obs(idj.FOTMOB, "3000000001", "Nigeria", "Ghana", liga="Amistosos"),
    ]))


def test_paris_fc_e_psg_no_mesmo_dia_ficam_separados():
    org = [obs(idj.FOOTBALL_DATA_ORG, "1", "Paris FC", "Lille OSC"),
           obs(idj.FOOTBALL_DATA_ORG, "2", "Paris Saint-Germain FC",
               "Olympique de Marseille")]
    fm = [obs(idj.FOTMOB, "3000000002", "Paris Saint-Germain", "Marseille"),
          obs(idj.FOTMOB, "3000000001", "Paris FC", "Lille")]
    grupos = _grupos(org + fm)
    assert [(idj.FOOTBALL_DATA_ORG, "1"), (idj.FOTMOB, "3000000001")] in grupos
    assert [(idj.FOOTBALL_DATA_ORG, "2"), (idj.FOTMOB, "3000000002")] in grupos


def test_time_abreviado_de_um_lado_so_junta_se_o_outro_e_o_mesmo():
    # Brest x Angers: o Brest abrevia, o Angers e o mesmo - mesmo jogo.
    assert len(_grupos([
        obs(idj.FOOTBALL_DATA_ORG, "1", "Stade Brestois 29", "Angers SCO"),
        obs(idj.FOTMOB, "3000000001", "Brest", "Angers")])) == 1
    # Os dois lados diferentes: dois jogos.
    assert len(_grupos([
        obs(idj.FOOTBALL_DATA_ORG, "1", "Stade Brestois 29", "Lyon"),
        obs(idj.FOTMOB, "3000000001", "Brest", "Angers")])) == 2


def test_liga_diferente_ou_dois_dias_depois_nao_junta():
    assert len(_grupos([
        obs(idj.FOOTBALL_DATA_ORG, "1", "Torino", "Genoa", liga="Serie A"),
        obs(idj.FOTMOB, "3000000001", "Torino", "Genoa", liga="Coppa")])) == 2
    assert len(_grupos([
        obs(idj.FOOTBALL_DATA_ORG, "1", "Torino", "Genoa"),
        obs(idj.FOTMOB, "3000000001", "Torino", "Genoa",
            "2026-10-12T14:00:00Z")])) == 2


def test_um_dia_de_folga_serve_para_o_fuso_e_a_planilha_so_tem_o_dia():
    assert len(_grupos([
        obs(idj.PLANILHA, "900000001", "Torino", "Genoa", "2026-10-10T00:00:00Z"),
        obs(idj.FOTMOB, "3000000001", "Torino", "Genoa", "2026-10-10T23:30:00Z")])) == 1


def test_placar_diferente_exige_nome_quase_igual():
    # Nomes que so se parecem + placares diferentes: provavelmente outro jogo.
    assert len(_grupos([
        obs(idj.FOOTBALL_DATA_ORG, "1", "Dundee", "Hearts", gols=(1, 0)),
        obs(idj.FOTMOB, "3000000001", "Dundee United", "Hearts", gols=(2, 2))])) == 2
    # Nomes iguais com placares diferentes: o mesmo jogo, e discordam.
    assert len(_grupos([
        obs(idj.FOOTBALL_DATA_ORG, "1", "Dundee", "Hearts", gols=(1, 0)),
        obs(idj.FOTMOB, "3000000001", "Dundee", "Hearts", gols=(2, 2))])) == 1


def test_um_grupo_tem_no_maximo_uma_observacao_por_fonte():
    grupos = _grupos([
        obs(idj.FOOTBALL_DATA_ORG, "1", "Torino", "Genoa"),
        obs(idj.FOTMOB, "3000000001", "Torino", "Genoa"),
        obs(idj.FOTMOB, "3000000002", "Torino FC", "Genoa CFC")])
    assert all(len({fonte for fonte, _ in g}) == len(g) for g in grupos)


def test_nada_fica_ligado_de_uma_vez_para_outra():
    """O grupo sai dos dados de agora: um casamento que os dados nao sustentam some."""
    ligados = [obs(idj.FOOTBALL_DATA_ORG, "1", "Torino", "Genoa"),
               obs(idj.FOTMOB, "3000000001", "Torino", "Genoa")]
    assert len(_grupos(ligados)) == 1
    # O FotMob corrigiu o jogo para outro dia: agora sao dois.
    ligados[1] = obs(idj.FOTMOB, "3000000001", "Torino", "Genoa",
                     "2026-10-14T14:00:00Z")
    assert len(_grupos(ligados)) == 2


def test_apelido_escrito_a_mao_liga_os_times():
    assert len(_grupos([
        obs(idj.FOOTBALL_DATA_ORG, "1", "CA Mineiro", "Santos FC"),
        obs(idj.FOTMOB, "3000000001", "Atlético-MG", "Santos")])) == 1


nomes_de_time = st.sampled_from([
    "Dundee", "Dundee United", "Hearts", "FC Barcelona", "Espanyol", "Niger",
    "Nigeria", "Paris FC", "Paris Saint-Germain", "Lens", "Lyon", "Brest"])


@given(st.lists(st.tuples(
    st.sampled_from([idj.FOOTBALL_DATA_ORG, idj.FOTMOB, idj.PLANILHA, idj.FLASHSCORE]),
    nomes_de_time, nomes_de_time, st.integers(10, 12)), min_size=1, max_size=14))
@settings(max_examples=150, deadline=None)
def test_agrupar_e_igual_nas_duas_vezes_e_respeita_uma_fonte_por_grupo(linhas):
    todas = [obs(f, str(i), c, o, f"2026-10-{dia}T14:00:00Z")
             for i, (f, c, o, dia) in enumerate(linhas)]
    grupos = idj.agrupar(todas)
    assert sorted(i for g in grupos for i in g) == list(range(len(todas)))
    for g in grupos:
        assert len({todas[i]["fonte"] for i in g}) == len(g)
    # Juntar de novo os mesmos dados da o mesmo resultado.
    assert idj.agrupar(todas) == grupos
    # E cada observacao so entra num grupo com quem tem nota para ela.
    for g in grupos:
        for i in g[1:]:
            assert any(idj.nota_do_par(todas[i], todas[j]) for j in g if j != i)


# --------------------------------------------------------------------------
# Quem tem razao
# --------------------------------------------------------------------------


def test_a_precedencia_do_placar_esta_escrita():
    assert idj.PRECEDENCIA_DO_PLACAR == (
        idj.FOOTBALL_DATA_ORG, idj.FOTMOB, idj.PLANILHA, idj.FLASHSCORE)
    assert idj.PRECEDENCIA_DAS_ESTATISTICAS == (
        idj.FOTMOB, idj.FLASHSCORE, idj.PLANILHA)


def test_placar_vem_da_fonte_de_maior_precedencia_com_placar():
    membros = [obs(idj.FLASHSCORE, "f", "A", "B", gols=(1, 1)),
               obs(idj.PLANILHA, "900000001", "A", "B", gols=(2, 1)),
               obs(idj.FOTMOB, "3000000001", "A", "B", gols=(2, 1)),
               obs(idj.FOOTBALL_DATA_ORG, "1", "A", "B")]      # sem placar ainda
    escolha = idj.escolher_placar(membros)
    assert (escolha["gols"], escolha["fonte"]) == ((2, 1), idj.FOTMOB)
    assert escolha["id"] == "3000000001"
    # O Flashscore discorda e fica registrado, nao escondido.
    assert escolha["divergencias"] == [(idj.FLASHSCORE, (1, 1))]


def test_org_ganha_do_fotmob_que_ganha_da_planilha_que_ganha_do_flashscore():
    ordem = [idj.FOOTBALL_DATA_ORG, idj.FOTMOB, idj.PLANILHA, idj.FLASHSCORE]
    ids = {idj.FOOTBALL_DATA_ORG: "1", idj.FOTMOB: "3000000001",
           idj.PLANILHA: "900000001", idj.FLASHSCORE: "f"}
    for n in range(len(ordem)):
        presentes = ordem[n:]
        membros = [obs(f, ids[f], "A", "B", gols=(n, 0)) for f in reversed(presentes)]
        assert idj.escolher_placar(membros)["fonte"] == ordem[n]


def test_sem_placar_em_nenhuma_fonte_nao_escolhe_nada():
    assert idj.escolher_placar([obs(idj.FOTMOB, "3000000001", "A", "B")]) is None


def test_placar_de_quem_deu_manda_na_precedencia_e_nao_o_id():
    # O calendario K: id de planilha, placar do FotMob.
    escolha = idj.escolher_placar([
        obs(idj.PLANILHA, "900000001", "A", "B", gols=(1, 0), placar_de=idj.FOTMOB),
        obs(idj.FLASHSCORE, "f", "A", "B", gols=(1, 0))])
    assert escolha["fonte"] == idj.FOTMOB


def test_intervalo_e_o_da_primeira_fonte_que_tem():
    escolha = idj.escolher_placar([
        obs(idj.FOOTBALL_DATA_ORG, "1", "A", "B", gols=(2, 1)),
        obs(idj.FOTMOB, "3000000001", "A", "B", gols=(2, 1), gols_ht=(1, 0))])
    assert escolha["fonte"] == idj.FOOTBALL_DATA_ORG
    assert escolha["gols_ht"] == (1, 0)


def test_estatisticas_o_fotmob_primeiro_depois_flashscore_depois_planilha():
    todas = {idj.PLANILHA: (3, 4), idj.FLASHSCORE: (5, 6), idj.FOTMOB: (7, 8)}
    assert idj.por_precedencia(todas) == (idj.FOTMOB, (7, 8))
    del todas[idj.FOTMOB]
    assert idj.por_precedencia(todas) == (idj.FLASHSCORE, (5, 6))
    del todas[idj.FLASHSCORE]
    assert idj.por_precedencia(todas) == (idj.PLANILHA, (3, 4))
    assert idj.por_precedencia({idj.FOTMOB: None}) is None
    # Fonte fora da ordem nao vale.
    assert idj.por_precedencia({idj.FOOTBALL_DATA_ORG: (1, 1)}) is None


def test_zero_e_um_valor_nao_e_falta():
    assert idj.por_precedencia({idj.FOTMOB: (0, 0), idj.PLANILHA: (9, 9)}) == (
        idj.FOTMOB, (0, 0))


def test_a_fonte_de_um_id_pela_faixa_dele():
    assert idj.fonte_do_id(564698) == idj.FOOTBALL_DATA_ORG
    assert idj.fonte_do_id(planilhas.id_do_jogo("T1", "2026-10-10", "A", "B")) == (
        idj.PLANILHA)
    assert idj.fonte_do_id(fotmob.BASE_ID + 55) == idj.FOTMOB
    assert idj.fonte_do_id(4_000_013_237) == idj.FOTMOB


def test_a_marca_da_linha_vale_mais_que_a_faixa_do_id():
    assert idj.fonte_do_placar({"fixture_id": 900_000_001}) == idj.PLANILHA
    assert idj.fonte_do_placar(
        {"fixture_id": 900_000_001, "fonte_do_placar": idj.FOTMOB}) == idj.FOTMOB


def test_contagens_dos_jogos_seguem_a_precedencia_das_estatisticas(monkeypatch):
    """O FotMob vale o que tem; a planilha so completa o que falta."""
    import banco
    from pipeline import extras

    monkeypatch.setattr(banco, "jogos_com_extra_pendente", lambda _db: [
        {"fixture_id": 1}])
    monkeypatch.setattr(banco, "contagens_do_fotmob", lambda _db, _ids: {
        1: {"escanteios": (9, 1)}})
    linha = {"HC": 5, "AC": 4, "HY": 2, "AY": 3}
    monkeypatch.setattr(extras.planilhas_publicas, "casar_com_previsoes",
                        lambda _p, _h: {1: linha})
    monkeypatch.setattr(extras.escanteios_e_cartoes, "defesas_derivadas",
                        lambda ln: ln)
    monkeypatch.setattr(extras, "COLUNAS_DAS_CONTAGENS", {
        "escanteios": ("HC", "AC"), "cartoes": ("HY", "AY")})
    contagem = extras.contagens_dos_jogos([])[1]
    assert contagem == {"escanteios": (9, 1), "cartoes": (2, 3)}
