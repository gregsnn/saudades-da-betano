"""Fonte que nao responde: a execucao segue, com o ultimo dado bom."""

import json
import os
import time
from datetime import UTC, datetime, timedelta

import pytest

from coleta import principais
from fontes import fonte_bsd as bsd
from fontes import fonte_football_data_org as api
from fontes import fonte_understat as understat
from fontes import reserva_bsd
from fontes.fonte_bsd import rede, temporadas
from nucleo import opcoes
from servidor import ao_vivo


def _daqui_a(horas):
    return (datetime.now(UTC) + timedelta(hours=horas)).strftime("%Y-%m-%dT%H:%M:%SZ")


class Resposta:
    def __init__(self, codigo, corpo=None, cabecalhos=None, texto=""):
        self.text = texto
        self.status_code, self.corpo = codigo, corpo
        self.headers = cabecalhos or {}

    def raise_for_status(self):
        pass

    def json(self):
        return self.corpo


@pytest.fixture
def respostas(monkeypatch):
    """A fila do que a football-data.org responde, e as esperas pedidas."""
    fila, esperas = [], []
    monkeypatch.setattr(api.sessao, "get", lambda *_a, **_k: fila.pop(0))
    monkeypatch.setattr(api, "ritmo", api.ControleDeRitmo(1000))
    monkeypatch.setattr(api.time, "sleep", esperas.append)
    return fila, esperas


def test_429_espera_o_que_a_api_pede_e_repete(respostas):
    fila, esperas = respostas
    fila += [Resposta(429, cabecalhos={"X-RequestCounter-Reset": "12"}),
             Resposta(429), Resposta(200, {"matches": []})]
    assert api.buscar("/x", repeticoes=3) == {"matches": []}
    assert esperas == [12.5, 60.5]          # sem cabecalho, a janela inteira


def test_429_sem_fim_nao_derruba_a_execucao(respostas):
    fila, _ = respostas
    fila += [Resposta(429), Resposta(429)]
    with pytest.raises(api.ErroDeCota):
        api.buscar("/x")
    assert not issubclass(api.ErroDeCota, api.ErroQueInterrompeTudo)


def test_so_a_chave_errada_para_tudo(respostas):
    fila, _ = respostas
    fila += [Resposta(403), Resposta(400, texto="Your API token is invalid.")]
    with pytest.raises(api.ErroDeUmaCompeticao):
        api.buscar("/x")                    # fora do plano: so esta liga
    with pytest.raises(api.ErroQueInterrompeTudo):
        api.buscar("/x")


def test_ao_vivo_com_a_cota_cheia_segue_com_o_ultimo_retrato(monkeypatch):
    painel = ao_vivo.AoVivoSobDemanda()

    def cota_cheia(*_a):
        raise api.ErroDeCota("429")

    monkeypatch.setattr(opcoes, "CHAVE_DA_API", "x")
    monkeypatch.setattr(ao_vivo.leitura_ao_vivo, "uma_leitura", cota_cheia)
    monkeypatch.setattr(ao_vivo.leitura_ao_vivo, "gravar_estado", lambda *_a: None)
    agora = datetime.now(UTC)
    assert painel._ler(agora)["jogos"] == []
    assert painel._proxima > agora


def _sem_ninguem(monkeypatch, erro):
    def org_fora(*_a):
        raise erro

    def fotmob_fora(*_a, **_k):
        raise bsd.ErroDaBsd("401")

    monkeypatch.setattr(principais.api, "buscar_temporada", org_fora)
    monkeypatch.setattr(reserva_bsd, "temporada", fotmob_fora)


def test_sem_ninguem_vale_a_ultima_copia(tmp_path, monkeypatch):
    monkeypatch.setattr(opcoes, "CACHE_DA_API", tmp_path)
    monkeypatch.setattr(api, "copias_antigas", [])
    (tmp_path / "PL_2026_em_andamento.json").write_text(json.dumps({"matches": [
        {"id": 1, "status": "FINISHED", "utcDate": _daqui_a(-200)},
        {"id": 2, "status": "TIMED", "utcDate": _daqui_a(-50)},
        {"id": 3, "status": "TIMED", "utcDate": _daqui_a(50)}]}), encoding="utf-8")
    _sem_ninguem(monkeypatch, api.ErroDeCota("429"))
    resposta, do_disco = principais._temporada_com_reserva("PL", 2026, False)
    assert do_disco and [p["id"] for p in resposta["matches"]] == [1, 3]
    assert api.copias_antigas == ["PL"]


def test_chave_invalida_continua_parando_tudo(monkeypatch):
    _sem_ninguem(monkeypatch, api.ErroQueInterrompeTudo("chave"))
    with pytest.raises(api.ErroQueInterrompeTudo):
        principais._temporada_com_reserva("PL", 2026, False)


def test_bsd_barrada_serve_a_ultima_copia(tmp_path, monkeypatch):
    monkeypatch.setattr(opcoes, "CACHE_DA_BSD", tmp_path)
    monkeypatch.setattr(temporadas, "copias_antigas", [])
    monkeypatch.setattr(temporadas, "_na_memoria", {})
    monkeypatch.setattr(rede, "PAUSA", 0)
    monkeypatch.setattr(rede, "_parado_ate", 0.0)
    pedidos = []
    monkeypatch.setattr(rede.sessao, "get",
                        lambda *a, **_k: pedidos.append(a) or Resposta(401))
    monkeypatch.setattr(rede, "_restam", None)
    monkeypatch.setattr(opcoes, "CHAVE_DA_BSD", "x")
    copia = tmp_path / "9_atual.json"
    copia.write_text(json.dumps({"temporada": "2026", "temporadas": [], "jogos": [
        {"id": 1, "event_date": _daqui_a(-300), "status": "finished"},
        {"id": 2, "event_date": _daqui_a(-50), "status": "notstarted"},
        {"id": 3, "event_date": _daqui_a(50), "status": "notstarted"}]}),
        encoding="utf-8")
    ontem = time.time() - 30 * 3600
    os.utime(copia, (ontem, ontem))
    dados = temporadas.temporada(9)
    assert [p["id"] for p in dados["jogos"]] == [1, 3]
    assert temporadas.copias_antigas == [9]
    with pytest.raises(rede.ErroDaBsd):
        temporadas.temporada(999)           # sem copia, o erro segue
    assert len(pedidos) == 1                # o 401 tambem para de insistir


def test_understat_fora_usa_a_copia_vencida(tmp_path, monkeypatch):
    monkeypatch.setattr(understat, "CACHE", tmp_path)
    monkeypatch.setattr(understat, "_velho", lambda *_a: True)

    class PaginaEmVezDeJson(Resposta):
        def json(self):
            raise ValueError("Expecting value")

    monkeypatch.setattr(understat.requests, "get",
                        lambda *_a, **_k: PaginaEmVezDeJson(200))
    ano = opcoes.TEMPORADA_ATUAL
    with pytest.raises(ValueError, match="Expecting"):
        understat.baixar("EPL", ano)
    (tmp_path / f"EPL_{ano}.json").write_text('{"dates": []}', encoding="utf-8")
    assert understat.baixar("EPL", ano) == {"dates": []}
