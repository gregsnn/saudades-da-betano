"""So as grandes ligas e copas viram previsao; as outras so dao forca aos times."""

from datetime import UTC, datetime, timedelta

from coleta import da_bsd
from coleta.da_bsd import ligas as coleta_ligas
from fontes import fonte_bsd as bsd
from fontes import fonte_football_data_uk as planilhas
from fontes import pares_bsd
from modelo import modelo_de_gols as previsao
from nucleo.foco import EM_FOCO, em_foco
from pipeline import coleta


def _jogo(id_, status, quando, casa="A", fora="B", **extra):
    return {"id": id_, "status": status, "event_date": quando.isoformat(),
            "home_team": casa, "home_team_id": 1, "away_team": fora,
            "away_team_id": 2, "round_number": 1, "stage": "regular-season", **extra}


def _coletar(monkeypatch, liga, nome, copas=()):
    agora = datetime.now(UTC)
    dados = {"temporada": "2026", "temporadas": ["2026"], "jogos": [
        _jogo(1, "finished", agora - timedelta(days=9), home_score=1, away_score=0),
        _jogo(2, "notstarted", agora + timedelta(days=1))]}
    escalados: list = []
    monkeypatch.setattr(bsd, "ligada", lambda: True)
    monkeypatch.setattr(bsd, "ler_ligas_escolhidas", lambda: [(liga, nome)])
    monkeypatch.setattr(bsd, "ids_de_copas", lambda: set(copas))
    monkeypatch.setattr(bsd, "temporada", lambda *_a, **_k: dados)
    monkeypatch.setattr(coleta_ligas, "escalar_arbitros", escalados.extend)
    return (*da_bsd.coletar_da_bsd(), escalados)


def test_liga_de_apoio_da_a_forca_e_nao_vira_previsao(monkeypatch):
    jogos, resultados, marcados, escalados = _coletar(
        monkeypatch, 80, "Campeonato Colombiano")
    assert len(jogos) == 2 and len(resultados) == 1      # uma linha por time
    assert marcados == [] and escalados == []            # nem gasta pedido


def test_copa_em_foco_vira_previsao(monkeypatch):
    _, resultados, marcados, escalados = _coletar(
        monkeypatch, 35, "Copa do Brasil", copas=[35])
    assert len(resultados) == 1
    assert [p["id"] for p in marcados] == [bsd.BASE_ID + 2]
    assert escalados == marcados


def test_sem_chave_a_coleta_avisa_e_segue(monkeypatch, caplog):
    monkeypatch.setattr(bsd, "ligada", lambda: False)
    assert da_bsd.coletar_da_bsd() == ([], [], [])
    assert "BSD_API_KEY" in caplog.text


# As ligas que so a BSD tem e o painel mostra.
SO_DA_BSD = {"Campeonato Argentino", "Campeonato Mexicano", "MLS", "Campeonato Saudita"}


def test_todo_nome_do_arquivo_de_producao_esta_no_lugar_certo():
    copas = bsd.ids_de_copas()
    for id_, nome in bsd.ler_ligas_escolhidas():
        assert em_foco(nome) == (id_ in copas or nome in SO_DA_BSD), nome
        # Sem isto, a copa nao usa o fator entre ligas.
        assert (nome in previsao.COMPETICOES_CONTINENTAIS) == (id_ in copas), nome
    assert all(em_foco(nome) for _, nome in bsd.ler_competicoes_de_selecoes())
    calendarios = bsd.ler_calendarios()
    das_planilhas = {n for n, _ in planilhas.NOVAS_LIGAS.values()}
    for id_, nome in calendarios:
        assert em_foco(nome) and pares_bsd.LIGAS[nome] == id_, nome
        assert nome in das_planilhas, nome
    daqui = {n for _, n in (*bsd.ler_ligas_escolhidas(), *calendarios,
                            *bsd.ler_competicoes_de_selecoes())}
    da_football_data = {
        "FIFA World Cup", "European Championship", *pares_bsd.LIGAS} - das_planilhas
    assert daqui | da_football_data >= EM_FOCO


def test_dois_torneios_com_o_mesmo_nome_sao_uma_liga(monkeypatch):
    """Apertura e Clausura: cada time numa linha so, com os jogos dos dois."""
    agora = datetime.now(UTC)
    monkeypatch.setattr(bsd, "ligada", lambda: True)
    monkeypatch.setattr(bsd, "ler_ligas_escolhidas", lambda: [
        (19, "Campeonato Mexicano"), (20, "Campeonato Mexicano")])
    monkeypatch.setattr(bsd, "ids_de_copas", set)
    monkeypatch.setattr(coleta_ligas, "escalar_arbitros", lambda _p: None)
    monkeypatch.setattr(bsd, "temporada", lambda liga, *_a, **_k: {
        "temporada": "2026", "temporadas": ["2026"], "jogos": [
            _jogo(liga, "finished", agora - timedelta(days=9),
                  home_score=1, away_score=0)]})
    jogos, _, _ = da_bsd.coletar_da_bsd()
    assert len(jogos) == 4
    assert {j["league_id"] for j in jogos} == {bsd.codigo(19)}


def _calendario(monkeypatch, jogos):
    monkeypatch.setattr(bsd, "ligada", lambda: True)
    monkeypatch.setattr(bsd, "ler_calendarios", lambda: [(11, "Campeonato Turco")])
    monkeypatch.setattr(bsd, "temporada", lambda *_a, **_k: {
        "temporada": "2026", "temporadas": ["2026"], "jogos": jogos})
    monkeypatch.setattr(pares_bsd, "nossos_por_id",
                        lambda _n: {1: "Galatasaray", 2: "Buyuksehyr"})
    monkeypatch.setattr(coleta_ligas, "escalar_arbitros", lambda _p: None)
    return da_bsd.coletar_calendarios({"Campeonato Turco": {"Galatasaray"}})


def test_calendario_traz_a_rodada_com_os_nomes_da_planilha(monkeypatch):
    agora = datetime.now(UTC)
    marcados, encerrados, lidas = _calendario(monkeypatch, [
        _jogo(1, "notstarted", agora + timedelta(days=1)),
        _jogo(2, "finished", agora - timedelta(days=2), home_score=2, away_score=1),
        # A planilha ja tem este placar.
        _jogo(3, "finished", agora - timedelta(days=60), home_score=0, away_score=0)])
    assert lidas == {"Campeonato Turco"}
    assert [(p["id"], p["homeTeam"]["name"], p["awayTeam"]["name"])
            for p in marcados] == [(bsd.BASE_ID + 1, "Galatasaray", "Buyuksehyr")]
    assert [(e["fixture_id"], e["home"], e["home_goals"], e["away_goals"])
            for e in encerrados] == [(bsd.BASE_ID + 2, "Galatasaray", 2, 1)]


def test_calendario_da_bsd_substitui_o_da_planilha(monkeypatch):
    def jogo(id_, liga):
        return {"id": id_, "competition": {"name": liga}}

    da_planilha = [jogo(1, "Campeonato Turco"), jogo(2, "Campeonato Belga")]
    monkeypatch.setattr(coleta, "coletar_calendarios", lambda _n: (
        [jogo(9, "Campeonato Turco")], ["placar"], {"Campeonato Turco"}))
    marcados, conferir = coleta._calendarios_da_bsd({}, da_planilha)
    assert [p["id"] for p in marcados] == [2, 9]
    assert conferir == ["placar"]


def test_calendario_fora_do_ar_deixa_o_da_planilha(monkeypatch):
    def cai(_nomes):
        raise RuntimeError("fora")

    monkeypatch.setattr(coleta, "coletar_calendarios", cai)
    assert coleta._calendarios_da_bsd({}, ["da planilha"]) == (["da planilha"], [])


def test_bsd_sem_rodada_nova_nao_tira_a_da_planilha(monkeypatch):
    marcados, encerrados, lidas = _calendario(monkeypatch, [
        _jogo(2, "finished", datetime.now(UTC) - timedelta(days=2),
              home_score=2, away_score=1)])
    assert (marcados, lidas, len(encerrados)) == ([], set(), 1)
