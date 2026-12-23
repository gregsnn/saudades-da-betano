"""So as grandes ligas e copas viram previsao; as outras so dao forca aos times."""

from datetime import UTC, datetime, timedelta

from coleta import da_bsd
from coleta.da_bsd import ligas as coleta_ligas
from fontes import fonte_bsd as bsd
from fontes import pares_bsd
from modelo import modelo_de_gols as previsao
from nucleo.foco import EM_FOCO, em_foco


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
        monkeypatch, 85, "Campeonato Argentino")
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


def test_todo_nome_do_arquivo_de_producao_esta_no_lugar_certo():
    copas = bsd.ids_de_copas()
    for id_, nome in bsd.ler_ligas_escolhidas():
        assert em_foco(nome) == (id_ in copas), nome
        # Sem isto, a copa nao usa o fator entre ligas.
        assert (nome in previsao.COMPETICOES_CONTINENTAIS) == (id_ in copas), nome
    assert all(em_foco(nome) for _, nome in bsd.ler_competicoes_de_selecoes())
    daqui = {n for _, n in bsd.ler_ligas_escolhidas()} | {
        n for _, n in bsd.ler_competicoes_de_selecoes()}
    da_football_data = {
        "FIFA World Cup", "European Championship", *pares_bsd.LIGAS}
    assert daqui | da_football_data >= EM_FOCO
