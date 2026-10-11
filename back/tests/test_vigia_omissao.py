"""
O vigia de omissao: o que deveria estar no painel e nao esta (08/10/2026: a
Super Lig e mais seis divisoes com rodada no dia seguinte e nenhum jogo, sem
aviso nenhum).
"""

from datetime import UTC, datetime, timedelta

import banco
from ferramentas import vigia
from ferramentas.vigia_regras import AVISO, OK, omissao
from nucleo import opcoes

AGORA = datetime(2026, 10, 11, 15, 0, tzinfo=UTC)
LIGAS = {
    71: ("Campeonato Turco", "K"),
    73: ("Europa League", "C"),
    114: ("Amistosos de seleções", "S"),
}


def _banco(tmp_path):
    return banco._abrir(tmp_path / "historico.db")


def _jogo(conn, fixture_id, liga, casa, fora, quando, placar=None):
    conn.execute(
        "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo, "
        "liga, casa, fora, gols_casa, gols_fora) "
        "VALUES (?, 'x', 'x', ?, ?, ?, ?, ?, ?)",
        (fixture_id, quando.strftime("%Y-%m-%dT%H:%M:%SZ"), liga, casa, fora,
         *(placar or (None, None))))
    conn.commit()


def _niveis(achados):
    return {a.regra: a.nivel for a in achados}


def test_config_de_producao_tem_a_super_lig_e_as_copas():
    ligas = omissao.ligas_do_fotmob()
    assert ligas[71] == ("Campeonato Turco", "K")
    assert ligas[73][1] == "C"
    assert ligas[114][1] == "S"


def test_os_dias_conferidos_cabem_na_janela_de_previsao():
    assert max(omissao.DIAS_A_CONFERIR) < opcoes.DIAS_A_FRENTE


def test_jogos_do_fotmob_conta_por_dia_e_liga_sem_os_cancelados():
    def jogo(quando, cancelado=False):
        return {"status": {"utcTime": quando, "cancelled": cancelado}}

    pedidos = []

    def buscar(dia):
        pedidos.append(dia)
        if dia != "20261012":
            return {"leagues": []}
        return {"leagues": [{"primaryId": 71, "matches": [
            jogo("2026-10-12T17:00:00Z"), jogo("2026-10-12T19:00:00Z"),
            jogo("2026-10-12T20:00:00Z", cancelado=True), {"status": {}}]}]}

    contagem = omissao.jogos_do_fotmob(AGORA, buscar)

    assert pedidos == ["20261012", "20261013"]
    assert contagem == {("2026-10-12", 71): 2}


def test_liga_com_menos_jogos_no_painel_que_no_fotmob_e_aviso(tmp_path):
    conn = _banco(tmp_path)
    amanha = AGORA + timedelta(days=1)
    _jogo(conn, 1, "Campeonato Turco", "A", "B", amanha)
    fotmob = {("2026-10-12", 71): 3, ("2026-10-12", 999): 5}   # 999: liga nossa? nao

    achados = omissao.jogos_ausentes(conn, fotmob, LIGAS)

    assert _niveis(achados) == {"omissao-jogos": AVISO}
    assert "Campeonato Turco (2026-10-12): o FotMob mostra 3 jogo(s), temos 1" in (
        achados[0].detalhes[0])
    assert len(achados[0].detalhes) == 1      # a liga 999 nao e nossa


def test_painel_com_todos_os_jogos_do_fotmob_esta_ok(tmp_path):
    conn = _banco(tmp_path)
    _jogo(conn, 1, "Campeonato Turco", "A", "B", AGORA + timedelta(days=1))

    achados = omissao.jogos_ausentes(conn, {("2026-10-12", 71): 1}, LIGAS)

    assert _niveis(achados) == {"omissao-jogos": OK}


def test_fotmob_fora_do_ar_e_aviso_e_nunca_tudo_ok(tmp_path):
    achados = omissao.jogos_ausentes(_banco(tmp_path), "OSError: 403", LIGAS)

    assert _niveis(achados) == {"omissao-fotmob": AVISO}
    assert achados[0].detalhes == ["OSError: 403"]


def test_liga_que_jogou_e_nao_tem_jogo_na_semana_e_aviso(tmp_path):
    conn = _banco(tmp_path)
    _jogo(conn, 1, "Brasileirão Série C", "A", "B", AGORA - timedelta(days=1), (1, 0))
    _jogo(conn, 2, "Campeonato Turco", "C", "D", AGORA - timedelta(days=2), (0, 0))
    _jogo(conn, 3, "Campeonato Turco", "E", "F", AGORA + timedelta(days=2))
    # Selecao para na data FIFA: nao e liga muda.
    _jogo(conn, 4, "Amistosos de seleções", "G", "H", AGORA - timedelta(days=5), (1, 1))

    achados = omissao.liga_muda(conn, AGORA, LIGAS)

    assert _niveis(achados) == {"liga-muda": AVISO}
    assert len(achados[0].detalhes) == 2        # Serie C + a nota
    assert achados[0].detalhes[0].startswith("Brasileirão Série C: último jogo em "
                                            "2026-10-10")


def test_liga_com_jogo_na_semana_nao_e_muda(tmp_path):
    conn = _banco(tmp_path)
    _jogo(conn, 1, "Campeonato Turco", "C", "D", AGORA - timedelta(days=2), (0, 0))
    _jogo(conn, 2, "Campeonato Turco", "E", "F", AGORA + timedelta(days=6))

    assert _niveis(omissao.liga_muda(conn, AGORA, LIGAS)) == {"liga-muda": OK}


def test_time_de_copa_sem_a_liga_nacional_e_aviso(tmp_path):
    conn = _banco(tmp_path)
    _jogo(conn, 1, "Europa League", "Celtic", "Galatasaray", AGORA + timedelta(days=4))
    _jogo(conn, 2, "Campeonato Turco", "Galatasaray", "X", AGORA + timedelta(days=2))
    # Copa do Brasil tem time de divisao que nao acompanhamos: fora da regra.
    _jogo(conn, 3, "Copa do Brasil", "Sem Liga FC", "Y", AGORA + timedelta(days=3))

    achados = omissao.copas_sem_liga(conn, AGORA, LIGAS)

    assert _niveis(achados) == {"copas-sem-liga": AVISO}
    assert achados[0].detalhes[0] == "Celtic (Europa League)"
    assert all("Sem Liga" not in d for d in achados[0].detalhes)


def test_jogo_da_copa_do_brasil_nao_conta_como_liga_nacional(tmp_path):
    conn = _banco(tmp_path)
    _jogo(conn, 1, "Copa Libertadores", "Flamengo", "Y", AGORA + timedelta(days=3))
    _jogo(conn, 2, "Copa do Brasil", "Flamengo", "Z", AGORA + timedelta(days=5))

    achados = omissao.copas_sem_liga(conn, AGORA, LIGAS)

    assert achados[0].detalhes[0] == "Flamengo (Copa Libertadores)"


def test_fotmob_que_falha_vira_texto_para_o_aviso():
    def cai(_dia):
        raise OSError("403")

    def quebra(_dia):
        jogo = {"status": {"utcTime": "2026-10-12T10:00Z"}}
        return {"leagues": [{"matches": [jogo]}]}    # sem primaryId

    assert vigia._jogos_de_amanha_no_fotmob(AGORA, cai) == "OSError: 403"
    assert vigia._jogos_de_amanha_no_fotmob(AGORA, quebra).startswith("KeyError")


def test_copa_com_todos_os_times_em_liga_esta_ok(tmp_path):
    conn = _banco(tmp_path)
    _jogo(conn, 1, "Europa League", "Celtic", "Galatasaray", AGORA + timedelta(days=4))
    _jogo(conn, 2, "Campeonato Turco", "Galatasaray", "X", AGORA + timedelta(days=2))
    _jogo(conn, 3, "Campeonato Escocês", "Celtic", "Z", AGORA + timedelta(days=2))

    assert _niveis(omissao.copas_sem_liga(conn, AGORA, LIGAS)) == {"copas-sem-liga": OK}


def test_conferir_junta_as_regras_de_omissao_so_com_o_fotmob_na_mao(tmp_path):
    banco._abrir(tmp_path / "historico.db").close()

    sem = {a.regra for a in vigia.conferir(tmp_path, AGORA)}
    com = {a.regra for a in vigia.conferir(tmp_path, AGORA, fotmob="OSError: 403")}

    assert "omissao-fotmob" not in sem and "omissao-jogos" not in sem
    assert {"liga-muda", "copas-sem-liga"} <= sem
    assert "omissao-fotmob" in com


def test_a_previsao_refeita_leva_o_nome_traduzido_do_time(tmp_path):
    """Os nomes do time ficavam os do primeiro dia (Galatasaray SK, nao Galatasaray)."""
    from modelo import modelo_de_gols as previsao
    from tests.test_modelo_de_gols import jogo, times_de_teste

    db = tmp_path / "historico.db"
    previsoes, _ = previsao.montar_previsoes(
        times_de_teste(), [jogo(91, "Time A", "Time B")])
    banco.guardar_previsoes(db, previsoes)
    renomeada = {**previsoes[0], "home": "Time A (renomeado)"}

    banco.guardar_previsoes(db, [renomeada])

    conn = banco._abrir(db)
    consulta = "SELECT casa FROM previsoes WHERE fixture_id = 91"
    casa = conn.execute(consulta).fetchone()[0]
    assert casa == "Time A (renomeado)"


def _csv(*datas):
    return "Div,Date,HomeTeam\n" + "".join(f"E0,{d},X\n" for d in datas)


def test_a_temporada_da_planilha_comeca_em_julho():
    assert omissao.temporada_da_planilha(AGORA) == "2627"
    assert omissao.temporada_da_planilha(datetime(2027, 3, 1, tzinfo=UTC)) == "2627"
    assert omissao.temporada_da_planilha(datetime(2027, 7, 1, tzinfo=UTC)) == "2728"


def test_a_ultima_data_da_planilha_le_dia_mes_ano_com_dois_ou_quatro_digitos():
    pedidos = []

    def buscar(url):
        pedidos.append(url)
        return _csv("15/08/2026", "20/09/26", "")

    ultima = omissao.ultima_data_da_planilha(AGORA, buscar)

    assert ultima.isoformat() == "2026-09-20"
    assert pedidos[0].endswith("/2627/E0.csv")


def test_planilha_sem_nenhuma_data_e_erro():
    import pytest

    with pytest.raises(ValueError):
        omissao.ultima_data_da_planilha(AGORA, lambda _url: "Div,Date\n")


def test_planilha_parada_com_a_liga_jogando_e_aviso(tmp_path):
    conn = _banco(tmp_path)
    _jogo(conn, 1, "Premier League", "A", "B", AGORA - timedelta(days=1), (1, 0))

    achados = omissao.planilha_parada(conn, AGORA, datetime(2026, 9, 20).date())

    assert _niveis(achados) == {"planilha-parada": AVISO}
    assert "parou há 21 dias" in achados[0].titulo


def test_planilha_parada_no_verao_nao_e_aviso(tmp_path):
    conn = _banco(tmp_path)       # a Premier nao joga

    achados = omissao.planilha_parada(conn, AGORA, datetime(2026, 5, 24).date())

    assert _niveis(achados) == {"planilha-parada": OK}


def test_planilha_em_dia_e_ok_e_erro_vira_aviso(tmp_path):
    conn = _banco(tmp_path)
    _jogo(conn, 1, "Premier League", "A", "B", AGORA - timedelta(days=1), (1, 0))

    assert _niveis(omissao.planilha_parada(
        conn, AGORA, datetime(2026, 10, 10).date())) == {"planilha-parada": OK}
    assert _niveis(omissao.planilha_parada(conn, AGORA, "OSError: 403")) == {
        "planilha-fora": AVISO}
    assert vigia._ultima_linha_da_planilha(AGORA, lambda _u: "Div,Date\n").startswith(
        "ValueError")


def test_o_mesmo_jogo_com_ids_de_duas_fontes_e_aviso(tmp_path):
    conn = banco._abrir(tmp_path / "historico.db")
    quando = AGORA + timedelta(days=1)
    _jogo(conn, 558588, "Serie A", "Genoa CFC", "ACF Fiorentina", quando)
    _jogo(conn, 3005749693, "Serie A", "Genoa", "Fiorentina", quando)
    _jogo(conn, 558582, "Serie A", "FC Internazionale Milano", "Parma Calcio 1913",
          quando + timedelta(hours=3))
    _jogo(conn, 3005749694, "Serie A", "Inter", "Parma", quando + timedelta(hours=3))

    achados = omissao.jogos_duplicados(conn, AGORA)

    assert _niveis(achados) == {"jogos-duplicados": AVISO}
    assert achados[0].titulo.startswith("2 jogo(s)")
    primeiro = achados[0].detalhes[0]
    assert "Genoa CFC x ACF Fiorentina (ids 558588 e 3005749693" in primeiro


def test_dois_jogos_diferentes_na_mesma_hora_nao_sao_duplicata(tmp_path):
    conn = banco._abrir(tmp_path / "historico.db")
    quando = AGORA + timedelta(days=1)
    _jogo(conn, 1, "Bundesliga", "Borussia Dortmund", "SV Werder Bremen", quando)
    _jogo(conn, 2, "Bundesliga", "Borussia Monchengladbach", "FC Augsburg", quando)

    assert _niveis(omissao.jogos_duplicados(conn, AGORA)) == {"jogos-duplicados": OK}


def test_palavra_comum_de_time_nao_faz_duplicata(tmp_path):
    """City, United, Town: Bristol City x Sheffield United nao e Swansea x West Ham."""
    conn = banco._abrir(tmp_path / "historico.db")
    quando = AGORA + timedelta(days=1)
    _jogo(conn, 1, "Championship", "Bristol City FC", "Sheffield United FC", quando)
    _jogo(conn, 2, "Championship", "Swansea City AFC", "West Ham United FC", quando)

    assert _niveis(omissao.jogos_duplicados(conn, AGORA)) == {"jogos-duplicados": OK}
