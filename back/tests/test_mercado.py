"""
A media das odds das casas: da odd ao placar mais provavel, a tabela
odds_do_mercado e a previsao que sai dela (modelo/mercado.py).
"""

import json
import sqlite3
from datetime import UTC, datetime, timedelta

import pytest

import banco
from coleta.da_bsd import odds as coleta_odds
from ferramentas.vigia_regras import AVISO, OK
from ferramentas.vigia_regras import fontes as vigia_das_fontes
from fontes import fonte_bsd as bsd
from fontes.fonte_bsd import odds as fonte_odds
from fontes.fonte_bsd import rede
from modelo import ao_vivo, mercado, regua
from modelo import modelo_de_gols as previsao
from modelo.bilhetes_automaticos import simples
from nucleo.poisson import chance_de_passar

AGORA = datetime.now(UTC)


def _iso(delta):
    return (AGORA + delta).strftime("%Y-%m-%dT%H:%M:%SZ")


def _odds(gols=(1.9, 0.8), margem=1.05, **outras):
    casa, empate, fora, mais = mercado.chances_da_grade(*gols)
    chances = {"casa": casa, "empate": empate, "fora": fora,
               "mais_2_5": mais, "menos_2_5": 1 - mais}
    return {"casas": 12, "visto_em": "2026-12-23T12:00:00+00:00",
            **{k: 1 / (p * margem) for k, p in chances.items()}, **outras}


# ---------------------------------------------------------------- a conta

def test_sem_margem_soma_um():
    assert sum(mercado.sem_margem(2.0, 3.4, 3.8)) == pytest.approx(1)


@pytest.mark.parametrize("gols", [(1.5, 1.2), (3.1, 0.5), (0.7, 2.2)])
def test_das_odds_voltam_os_gols_que_as_fizeram(gols):
    r = mercado.comparar(_odds(gols), (1.0, 1.0))
    assert (r["gols_casa"], r["gols_fora"]) == pytest.approx(gols, abs=0.01)


def test_placares_em_ordem_e_prontos_para_o_json():
    r = mercado.comparar(_odds(), (1.0, 1.0))
    chances = [p["p"] for p in r["placares"]]
    assert len(chances) == mercado.PLACARES
    assert chances == sorted(chances, reverse=True)
    assert r["placares"][0]["casa"] > r["placares"][0]["fora"]
    json.dumps(r)


@pytest.mark.parametrize("odds", [
    None, _odds(casas=0), _odds(casas=None), _odds(empate=None),
    _odds(mais_2_5=-9.4), _odds(margem=1.6), _odds(margem=0.8)])
def test_odds_que_nao_servem_deixam_o_jogo_com_o_app(odds):
    assert mercado.comparar(odds, (1.0, 1.0)) is None


def _linhas(gols=(1.9, 0.8), margem=1.08, longe=0.0):
    """As odds de 1.5 e 3.5 do mesmo jogo, com a chance `longe` da tabela."""
    precos = {}
    for nome, linha in mercado.LINHAS_DE_FORA.items():
        passa = chance_de_passar(sum(gols), linha) + longe
        precos |= {f"mais_{nome}": 1 / (passa * margem),
                   f"menos_{nome}": 1 / ((1 - passa) * margem)}
    return precos


def test_linhas_de_1_5_e_3_5_so_comparam_nao_mudam_a_previsao():
    sem = mercado.comparar(_odds(), (1.0, 1.0))
    com = mercado.comparar(_odds(**_linhas()), (1.0, 1.0))
    assert sem["over_1_5"] is None and not mercado.tem_odd(sem, "under_1_5")
    assert com["over_1_5"] == pytest.approx(chance_de_passar(2.7, 1.5), abs=0.04)
    assert mercado.chance_nas_odds(com, "under_3_5") == pytest.approx(
        1 - com["over_3_5"])
    assert {**com, "over_1_5": None, "over_3_5": None} == sem
    assert not mercado.tem_odd(com, "over_0_5")
    assert not mercado.tem_odd(com, "ht_over_1_5")


@pytest.mark.parametrize("linhas", [
    _linhas(margem=0.9), _linhas(longe=-0.12),
    {**_linhas(), "menos_1_5": None, "mais_3_5": 1.0}])
def test_odd_de_linha_que_nao_conversa_com_as_outras_fica_de_fora(linhas):
    # 656674, 23/12/2026: mais de 3.5 a 1,16 e menos a 6,53, 11 pontos longe.
    lido = mercado.comparar(_odds(**linhas), (1.0, 1.0))
    assert lido["over_1_5"] is None and lido["over_3_5"] is None


# ---------------------------------------------------------------- a previsao

def _prever(odds):
    partida = {"id": 7, "utcDate": _iso(timedelta(days=1)),
               "homeTeam": {"name": "A"}, "awayTeam": {"name": "B"},
               "competition": {"name": "Copa", "code": "C"}}
    externo = {7: {"lambdas": (1.2, 1.2), "base": (1.4, 1.1), "erro": (0.2, 0.2),
                   "texto": "Elo"}}
    import pandas as pd
    return previsao.montar_previsoes(
        pd.DataFrame(columns=["team", "league"]), [partida],
        {"Copa": {"over_2_5": 0.5, "matches": 100}},
        lambdas_externos=externo, odds=odds)[0][0]


def test_com_odds_a_previsao_sai_delas_sem_calibracao():
    p = _prever({7: _odds((1.9, 0.8))})
    assert p["versao"] == mercado.VERSAO
    assert (p["lambda_home"], p["lambda_away"]) == pytest.approx((1.9, 0.8), abs=0.01)
    assert p["over_2_5"] == pytest.approx(p["mercado"]["over_2_5"], abs=1e-4)
    # O 1X2 e o das odds, nao o da tabela de placares, que tira do empate.
    assert p["draw"] == p["mercado"]["draw"]
    assert p["home_or_draw"] == pytest.approx(1 - p["away_win"])
    assert p["confidence"] == "alta" and "12 casas" in p["confidence_text"]
    # O calculo do app fica ao lado, para comparar.
    do_app = mercado.placares_mais_provaveis(1.2, 1.2)
    assert p["mercado"]["placares_do_modelo"] == do_app


def test_sem_odds_a_previsao_e_a_do_app():
    p = _prever({})
    assert p["versao"] == previsao.MODEL_VERSION
    assert p["lambda_home"] == 1.2 and p["mercado"] is None


# ---------------------------------------------------------------- a fonte

def _linha(evento, mercado_, resultado, odd, fechamento=None):
    return {"event_id": evento, "market": mercado_, "outcome": resultado,
            "decimal_odds": odd, "opening_decimal_odds": odd + 0.1,
            "closing_decimal_odds": fechamento, "bookmaker_count": 9}


def test_as_linhas_da_bsd_viram_um_jogo(monkeypatch):
    respostas = {
        "1x2": [_linha(5, "1x2", "HOME", 2.0, 1.9), _linha(5, "1x2", "DRAW", 3.3),
                _linha(5, "1x2", "AWAY", 3.9)],
        "over_under_25": [_linha(5, "over_under_25", "over", 1.8),
                          _linha(5, "over_under_25", "under", 2.0)]}
    respostas |= {"over_under_15": [], "over_under_35": [
        _linha(5, "over_under_35", "over", 3.0)]}
    monkeypatch.setattr(rede, "buscar_tudo", lambda _c, f: respostas[f["market"]])
    jogo = fonte_odds.medias_das_casas()[5]
    assert jogo["casas"] == 9
    assert jogo["atual"] == pytest.approx({"casa": 2.0, "empate": 3.3, "fora": 3.9,
                                           "mais_2_5": 1.8, "menos_2_5": 2.0,
                                           "mais_3_5": 3.0})
    assert jogo["abertura"]["casa"] == pytest.approx(2.1)
    assert jogo["fechamento"] == pytest.approx({"casa": 1.9})


def test_os_grupos_de_casas_do_mesmo_jogo_viram_uma_media():
    # Coventry x Chelsea, 23/12/2026: 41 casas, 14 e 9; valia so a ultima linha.
    grupos = [{**_linha(5, "1x2", r, odd), "bookmaker_count": n}
              for r in ("HOME", "DRAW", "AWAY")
              for odd, n in ((4.0, 30), (5.0, 10))]
    jogo = fonte_odds._juntar(grupos)[5]
    assert jogo["casas"] == 40
    assert jogo["atual"]["casa"] == pytest.approx(4.25)
    assert jogo["abertura"]["casa"] == pytest.approx(4.35)


def test_uma_casa_so_ja_e_a_previsao():
    p = _prever({7: _odds(casas=1)})
    assert p["versao"] == mercado.VERSAO
    assert "odds de 1 casa" in p["confidence_text"]


def test_as_casas_sao_as_do_vencedor():
    tudo = [_linha(5, "1x2", r, 3.0) for r in ("HOME", "DRAW", "AWAY")]
    gols = [{**_linha(5, "over_under_25", r, 2.0), "bookmaker_count": 1}
            for r in ("over", "under")]
    assert fonte_odds._juntar(tudo + gols)[5]["casas"] == 9
    assert fonte_odds._juntar(gols)[5]["casas"] is None


def test_leitura_parcial_nao_apaga_as_casas(tmp_path):
    db = tmp_path / "h.db"
    jogo = [{"fixture_id": 1, "utc_date": _iso(timedelta(hours=5))}]
    banco.guardar_odds(db, jogo, {10: _media()}, {1: 10})
    banco.guardar_odds(db, jogo, {10: {**_media(), "casas": None}}, {1: 10})
    assert banco.odds_dos_proximos(db)[1]["casas"] == 12
    banco.guardar_odds(db, jogo, {10: {**_media(), "casas": 2}}, {1: 10})
    assert banco.odds_dos_proximos(db)[1]["casas"] == 12


def test_bsd_fora_do_ar_nao_derruba_a_previsao(monkeypatch):
    def cai():
        raise bsd.ErroDaBsd("fora")
    monkeypatch.setattr(bsd, "ligada", lambda: True)
    monkeypatch.setattr(bsd, "medias_das_casas", cai)
    assert coleta_odds.odds_dos_jogos([{"fixture_id": 1}]) == ({}, {})


def test_o_id_da_bsd_vem_do_jogo_ou_do_par(monkeypatch):
    monkeypatch.setattr(bsd, "ligada", lambda: True)
    monkeypatch.setattr(bsd, "medias_das_casas", dict)
    monkeypatch.setattr(coleta_odds.pares_bsd, "ids_dos_jogos",
                        lambda jogos, _liga: {j["fixture_id"]: 99 for j in jogos})
    jogo = {"utc_date": "x", "league": "PL", "home": "A", "away": "B"}
    _, ids = coleta_odds.odds_dos_jogos([
        {**jogo, "fixture_id": bsd.BASE_ID + 5}, {**jogo, "fixture_id": 10}])
    assert ids == {bsd.BASE_ID + 5: 5, 10: 99}


# ---------------------------------------------------------------- o banco

def _media(fechamento=None, **atual):
    precos = {k: v for k, v in _odds().items() if k in banco.odds.PRECOS}
    return {"casas": 12, "atual": {**precos, **atual}, "abertura": precos,
            "fechamento": fechamento or {}}


def test_depois_do_apito_nao_guarda_leitura(tmp_path):
    db = tmp_path / "h.db"
    jogos = [{"fixture_id": 1, "utc_date": _iso(timedelta(hours=5))},
             {"fixture_id": 2, "utc_date": _iso(timedelta(hours=-1))}]
    banco.guardar_odds(db, jogos, {10: _media(), 20: _media()}, {1: 10, 2: 20})
    lidas = banco.odds_dos_proximos(db)
    assert set(lidas) == {1}
    assert mercado.comparar(lidas[1], (1, 1))["casas"] == 12


def test_jogo_que_comecou_segue_com_a_leitura_de_antes(tmp_path):
    # 16h05 e a fonte ainda diz "marcado": sem isto a previsao virava a do app.
    db = tmp_path / "h.db"
    banco.guardar_odds(db, [{"fixture_id": 1, "utc_date": _iso(timedelta(hours=5))}],
                       {10: _media()}, {1: 10})
    conn = banco._abrir(db)
    with conn:
        conn.execute("UPDATE odds_do_mercado SET data_jogo = ?",
                     (_iso(timedelta(minutes=-5)),))
    assert set(banco.odds_dos_proximos(db)) == {1}


def test_leitura_parcial_nao_apaga_preco_bom(tmp_path):
    db = tmp_path / "h.db"
    jogo = [{"fixture_id": 1, "utc_date": _iso(timedelta(hours=5))}]
    banco.guardar_odds(db, jogo, {10: _media()}, {1: 10})
    antes = banco.odds_dos_proximos(db)[1]["mais_2_5"]
    so_1x2 = {"casa": 1.5, "empate": 4.0, "fora": 6.0}
    banco.guardar_odds(db, jogo, {10: {**_media(), "atual": so_1x2}}, {1: 10})
    lida = banco.odds_dos_proximos(db)[1]
    assert lida["casa"] == 1.5 and lida["mais_2_5"] == antes


def test_leitura_so_de_gols_nao_renova_a_hora_do_vencedor(tmp_path):
    db = tmp_path / "h.db"
    jogo = [{"fixture_id": 1, "utc_date": _iso(timedelta(hours=5))}]
    so_gols = {"mais_2_5": 1.8, "menos_2_5": 2.0, **_linhas()}
    assert banco.guardar_odds(db, jogo, {10: {**_media(), "atual": so_gols}},
                              {1: 10}) == 0
    assert banco.odds_dos_proximos(db) == {}
    assert banco.guardar_odds(db, jogo, {10: _media(**_linhas())}, {1: 10}) == 1
    assert banco.odds_dos_proximos(db)[1]["menos_3_5"] == _linhas()["menos_3_5"]


def test_linha_que_nao_veio_sai_em_vez_de_envelhecer(tmp_path):
    db = tmp_path / "h.db"
    jogo = [{"fixture_id": 1, "utc_date": _iso(timedelta(hours=5))}]
    banco.guardar_odds(db, jogo, {10: _media(**_linhas())}, {1: 10})
    banco.guardar_odds(db, jogo, {10: _media()}, {1: 10})
    lida = banco.odds_dos_proximos(db)[1]
    assert lida["mais_1_5"] is None and lida["mais_2_5"] is not None


@pytest.mark.parametrize(("fora_do_ar", "cai"), [
    ("over_under_35", False), ("over_under_25", True)])
def test_so_a_falha_no_mercado_principal_derruba_a_leitura(
        monkeypatch, fora_do_ar, cai):
    def buscar(_caminho, filtros):
        if filtros["market"] == fora_do_ar:
            raise bsd.ErroDaBsd("fora")
        return [_linha(5, "1x2", "HOME", 2.0)] if filtros["market"] == "1x2" else []
    monkeypatch.setattr(rede, "buscar_tudo", buscar)
    if cai:
        with pytest.raises(bsd.ErroDaBsd):
            fonte_odds.medias_das_casas()
    else:
        assert fonte_odds.medias_das_casas()[5]["atual"] == {"casa": 2.0}


def test_falha_na_leitura_nova_usa_as_odds_guardadas(tmp_path, monkeypatch):
    from pipeline import prever

    db = tmp_path / "h.db"
    monkeypatch.setattr(prever.opcoes, "BANCO", db)
    banco.guardar_odds(db, [{"fixture_id": 7, "utc_date": _iso(timedelta(hours=5))}],
                       {10: _media()}, {7: 10})

    def cai(_jogos):
        raise ValueError("odd que nao e numero")
    monkeypatch.setattr(prever, "odds_dos_jogos", cai)
    assert set(prever._media_das_odds([])) == {7}


def test_no_ao_vivo_so_o_calculo_do_app_encolhe_para_a_liga():
    medias = {"L": 2.6}
    das_odds = {"liga": "L", "versao": mercado.VERSAO}
    do_app = {"liga": "L", "versao": previsao.MODEL_VERSION}
    assert ao_vivo.media_para_encolher(das_odds, medias) is None
    assert ao_vivo.media_para_encolher(do_app, medias) == 2.6


def test_linha_longe_do_normal_so_sai_do_bilhete_no_calculo_do_app():
    jogo = {"base_completa": {"over_2_5": 0.5}}
    assert simples._exagerada(jogo, "over_2_5", 0.6)
    assert not simples._exagerada({**jogo, "mercado": {"casas": 9}}, "over_2_5", 0.6)


def test_o_acerto_separa_as_odds_do_calculo_do_app(tmp_path):
    db = tmp_path / "h.db"
    conn = banco._abrir(db)
    with conn:
        for fid, versao in ((1, mercado.VERSAO), (2, "v9"), (3, None)):
            conn.execute(
                "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, "
                "data_jogo, versao, p_over_2_5, gols_casa, gols_fora) "
                "VALUES (?, 'x', 'x', 'x', ?, 0.6, 2, 1)", (fid, versao))

    def jogos(das_odds=None):
        return [m["jogos"] for m in banco.acerto_do_modelo(db, das_odds)]
    assert (jogos(), jogos(True), jogos(False)) == ([3], [1], [2])


def test_a_regua_nao_mede_o_mercado_contra_ele_mesmo():
    jogo = {"gols_casa": 1, "gols_fora": 0, "p_casa": 0.5, "p_empate": 0.3,
            "p_fora": 0.2, "p_over_2_5": 0.5}
    odds = {"home_win": 0.6, "draw": 0.2, "away_win": 0.2}
    r = regua.medir([{**jogo, "fixture_id": 1, "versao": mercado.VERSAO},
                     {**jogo, "fixture_id": 2, "versao": "v9"}], {1: odds, 2: odds})
    assert r["jogos"] == 1


def test_a_leitura_nova_troca_a_velha_e_o_fechamento_entra_uma_vez(tmp_path):
    db = tmp_path / "h.db"
    jogo = [{"fixture_id": 1, "utc_date": _iso(timedelta(hours=5))}]
    banco.guardar_odds(db, jogo, {10: _media()}, {1: 10})
    banco.guardar_odds(db, jogo, {10: _media(casa=1.5)}, {1: 10})
    assert banco.odds_dos_proximos(db)[1]["casa"] == 1.5
    # O jogo ja saiu dos proximos: o fechamento chega pelo id da BSD.
    banco.guardar_odds(db, [], {10: _media(fechamento={"casa": 1.4})}, {})
    banco.guardar_odds(
        db, [], {10: _media(fechamento={"casa": 9.9, "mais_2_5": 1.7})}, {})
    conn = sqlite3.connect(db)
    assert conn.execute(
        "SELECT casa, casa_fechamento, mais_2_5_fechamento FROM odds_do_mercado"
    ).fetchall() == [(1.5, 1.4, 1.7)]


# ---------------------------------------------------------------- o vigia

def test_vigia_avisa_do_jogo_grande_sem_odds(tmp_path):
    db = tmp_path / "h.db"
    conn = banco._abrir(db)
    for fid, liga in ((1, "Premier League"), (2, "Liga Pequena")):
        conn.execute("INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, "
                     "data_jogo, liga, casa, fora) "
                     "VALUES (?, 'x', 'x', ?, ?, 'A', 'B')",
                     (fid, _iso(timedelta(hours=9)), liga))
    conn.commit()
    achado = vigia_das_fontes.jogos_sem_odds(conn, AGORA)[0]
    assert achado.nivel == AVISO and "1 de 1" in achado.titulo
    banco.guardar_odds(db, [{"fixture_id": 1, "utc_date": _iso(timedelta(hours=9))}],
                       {10: _media()}, {1: 10})
    # Ter as odds guardadas nao basta: a previsao tem de ter saido delas.
    assert vigia_das_fontes.jogos_sem_odds(conn, AGORA)[0].nivel == AVISO
    assert vigia_das_fontes.VERSAO_DAS_ODDS == mercado.VERSAO
    conn.execute("UPDATE previsoes SET versao = ?", (mercado.VERSAO,))
    assert vigia_das_fontes.jogos_sem_odds(conn, AGORA)[0].nivel == OK
