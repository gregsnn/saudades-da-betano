"""
A BSD pela metade: jogo sem pagina, numeros que ainda nao sairam, cota que
vira com o dia, status novo, duas temporadas no mesmo ano (a revisao de
23/12/2026). Nada disso pode parar o resto nem ficar guardado errado.
"""
from datetime import UTC, datetime, timedelta

import pytest

from coleta import da_bsd
from coleta.da_bsd import ligas as ligas_da_bsd
from fontes import fonte_bsd as bsd
from fontes import pares_bsd
from fontes.fonte_bsd import jogos, nomes, rede, temporadas
from nucleo import opcoes
from pipeline import coleta


@pytest.fixture(autouse=True)
def _limpo(tmp_path, monkeypatch):
    monkeypatch.setattr(opcoes, "CACHE_DA_BSD", tmp_path)
    monkeypatch.setattr(opcoes, "CHAVE_DA_BSD", "x")
    monkeypatch.setattr(temporadas, "_na_memoria", {})
    monkeypatch.setattr(nomes, "_guardados", {})
    monkeypatch.setattr(rede, "_restam", None)
    monkeypatch.setattr(rede, "_parado_ate", 0.0)
    monkeypatch.setattr(rede, "PAUSA", 0)


class _Resposta:
    def __init__(self, status, corpo=None):
        self.status_code, self._corpo = status, corpo
        self.headers = {"Ratelimit": '"football";r=900;t=10'}

    def json(self):
        return self._corpo


def _responde(monkeypatch, status, corpo=None):
    monkeypatch.setattr(rede.sessao, "get", lambda *_a, **_k: _Resposta(status, corpo))


def test_jogo_sem_pagina_nao_para_a_fila(monkeypatch):
    _responde(monkeypatch, 404)
    assert bsd.numeros(7)["estatisticas"] == {}
    assert bsd.detalhes_em_cache(7) is not None      # nao se pede de novo
    assert bsd.proximo_jogo(8)["escalacao"] is None
    _responde(monkeypatch, 500)
    with pytest.raises(bsd.ErroDaBsd):
        bsd.numeros(9)


def test_numeros_que_ainda_nao_sairam_sao_pedidos_de_novo(monkeypatch):
    _responde(monkeypatch, 200, {"stats": {}})
    bsd.numeros(7, acabou_de_jogar=True)
    assert bsd.detalhes_em_cache(7) is None
    bsd.numeros(7)                                   # velho: vazio e a resposta
    assert bsd.detalhes_em_cache(7) is not None


def test_resumo_so_com_numeros_e_completado(monkeypatch):
    bsd.guardar_resumo(7, {"estatisticas": {}})
    _responde(monkeypatch, 200, {"status": "finished", "home_score_ht": 1,
                                 "away_score_ht": 0})
    assert bsd.detalhes(7)["intervalo"] == [1, 0]


def test_a_cota_vira_com_o_dia(monkeypatch):
    _responde(monkeypatch, 200, {})
    rede.buscar("/leagues/")
    assert not bsd.cabem(1_500) and bsd.cabem(800)
    ontem = datetime.now(UTC).date() - timedelta(days=1)
    monkeypatch.setattr(rede, "_restam", (ontem, 0))
    assert bsd.cabem(1_500)


@pytest.mark.parametrize(("status", "esperado"), [
    ("awarded", "FINISHED"), ("penalties", "IN_PLAY"), ("2nd_half", "IN_PLAY"),
    ("delayed", None), ("", None),
])
def test_status_que_nao_diz_que_esta_rolando_fica_de_fora(status, esperado):
    assert jogos._status({"id": 1, "status": status}) == esperado


def test_apertura_e_clausura_sao_a_mesma_temporada(monkeypatch):
    def buscar(caminho, filtros=None):
        if caminho.endswith("/seasons/"):
            return {"seasons": [{"id": i, "year": 2025, "stages": [{"matches": 1}]}
                                for i in (1636, 1637)]}
        return {"count": 1, "results": [{"id": filtros["season_id"]}]}

    monkeypatch.setattr(rede, "buscar", buscar)
    assert [j["id"] for j in bsd.temporada(85)["jogos"]] == [1636, 1637]


def test_o_arbitro_do_historico_sai_da_lista(monkeypatch):
    pedidos = []

    def buscar_tudo(caminho):
        pedidos.append(caminho)
        return [{"id": 5, "name": "Fulano"}]

    monkeypatch.setattr(rede, "buscar_tudo", buscar_tudo)
    bsd.aprender_arbitros()
    bsd.aprender_arbitros()
    assert pedidos == ["/referees/"]                 # vale uma semana
    partida = bsd.como_partida({
        "id": 1, "status": "finished", "event_date": "2026-09-26T19:30:00+00:00",
        "home_team": "A", "away_team": "B", "home_score": 1, "away_score": 0,
        "referee_id": 5}, "BSD35", "Copa do Brasil")
    assert partida["referees"] == [{"type": "REFEREE", "name": "Fulano"}]
    assert nomes.arbitro_conhecido(6) is None


def test_sem_a_bsd_o_ao_vivo_fica_vazio_em_vez_de_cair(monkeypatch, tmp_path):
    monkeypatch.setattr(opcoes, "CHAVE_DA_BSD", None)
    agora = datetime(2026, 12, 26, 15, 0, tzinfo=UTC)
    assert da_bsd.partidas_ao_vivo(agora, tmp_path / "h.db") == []


def test_jogo_da_reserva_tambem_ganha_escalacao(monkeypatch):
    amanha = (datetime.now(UTC) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    partida = {"id": bsd.BASE_ID + 9, "utcDate": amanha, "status": "TIMED",
               "competition": {"name": "Premier League"},
               "homeTeam": {"name": "A"}, "awayTeam": {"name": "B"}}
    anotados = []
    monkeypatch.setattr(pares_bsd, "ids_dos_jogos", lambda *_a: {})
    monkeypatch.setattr(ligas_da_bsd, "anotar_antes_do_jogo",
                        lambda _p, id_: anotados.append(id_))
    da_bsd.escalar_arbitros_da_football_data([partida])
    assert anotados == [9]


def test_xg_antigo_e_completado_aos_poucos(monkeypatch):
    pedidos = []

    def numeros(id_, _acabou_de_jogar):
        pedidos.append(id_)
        return {"xg": [1.0, 0.5]}

    monkeypatch.setattr(bsd, "numeros", numeros)
    resultados = [{"fixture_id": bsd.BASE_ID + i, "league": "Eredivisie",
                   "date": f"2024-0{i}-10T20:00:00Z", "home": "A", "away": "B"}
                  for i in (1, 2, 3)]
    assert len(da_bsd.xg_da_bsd(resultados, historico_ate=2)) == 2
    assert pedidos == [3, 2]


def test_adiado_de_liga_fora_do_foco_ainda_anula_o_bilhete():
    def jogo(liga, status):
        return {"competition": {"name": liga}, "status": status}

    fica = [jogo("Premier League", "TIMED"), jogo("Campeonato Colombiano", "POSTPONED")]
    assert coleta.so_do_foco([*fica, jogo("Campeonato Colombiano", "TIMED")]) == fica
