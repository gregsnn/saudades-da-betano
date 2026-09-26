"""
O servidor do painel (servidor/app.py): entrega o que o pipeline gravou,
sem deixar pedir arquivo fora da lista.
"""

import json

import pytest
from fastapi.testclient import TestClient

from nucleo import opcoes
from servidor.app import app


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    dados = tmp_path / "dados"
    dados.mkdir()
    (dados / "meta.json").write_text(json.dumps({"jogos": 3}), encoding="utf-8")
    (dados / "jogos.json").write_text("[]", encoding="utf-8")
    monkeypatch.setattr(opcoes, "PASTA_DADOS", dados)
    monkeypatch.setattr(opcoes, "ARQUIVO_AO_VIVO", tmp_path / "ao_vivo.js")
    monkeypatch.setattr(opcoes, "PAGINA", tmp_path / "jogos.html")
    return TestClient(app), tmp_path


def test_entrega_os_dados_da_aba(cliente):
    http, _ = cliente
    resposta = http.get("/api/meta")
    assert resposta.status_code == 200
    assert resposta.json() == {"jogos": 3}
    # O navegador precisa perguntar sempre: os arquivos mudam por baixo.
    assert resposta.headers["cache-control"] == "no-cache"


def test_aba_que_nao_existe_e_404(cliente):
    http, _ = cliente
    assert http.get("/api/qualquer").status_code == 404


def test_nao_deixa_pedir_arquivo_fora_da_lista(cliente):
    http, tmp_path = cliente
    (tmp_path / "segredo.json").write_text("{}", encoding="utf-8")
    for caminho in ("/api/..%2Fsegredo", "/api/../segredo", "/api/%2e%2e%2fsegredo"):
        assert http.get(caminho).status_code == 404


def test_aba_conhecida_sem_arquivo_explica_o_que_fazer(cliente):
    http, _ = cliente
    resposta = http.get("/api/revisao")
    assert resposta.status_code == 404
    assert "baixar_do_github" in resposta.json()["detail"]


def test_ao_vivo_vira_json(cliente):
    http, tmp_path = cliente
    assert http.get("/api/ao-vivo").json() == {"jogos": []}
    (tmp_path / "ao_vivo.js").write_text(
        'window.AO_VIVO = {"jogos": [{"id": 1}]};\n', encoding="utf-8"
    )
    assert http.get("/api/ao-vivo").json() == {"jogos": [{"id": 1}]}


def test_ao_vivo_no_meio_da_escrita_pede_para_tentar_de_novo(cliente):
    http, tmp_path = cliente
    pela_metade = 'window.AO_VIVO = {"jogos": ['
    (tmp_path / "ao_vivo.js").write_text(pela_metade, encoding="utf-8")
    assert http.get("/api/ao-vivo").status_code == 503


def test_estilo_e_a_tela(cliente):
    http, _ = cliente
    css = http.get("/estilo.css")
    assert css.status_code == 200 and ":root" in css.text and "<style>" not in css.text
    tela = http.get("/")
    assert tela.status_code == 200 and "importmap" in tela.text
    # Os .js da tela sao sempre conferidos: senao, depois de uma mudanca,
    # o navegador segue rodando a versao velha.
    assert http.get("/app.js").headers["cache-control"] == "no-cache"


def test_legado_so_quando_existe(cliente):
    http, tmp_path = cliente
    assert http.get("/legado").status_code == 404
    (tmp_path / "jogos.html").write_text("<html>velho</html>", encoding="utf-8")
    assert "velho" in http.get("/legado").text


def test_legado_acha_o_ao_vivo_ao_lado_dele(cliente):
    http, tmp_path = cliente
    assert http.get("/ao_vivo.js").status_code == 404
    (tmp_path / "ao_vivo.js").write_text("window.AO_VIVO = {};", encoding="utf-8")
    assert http.get("/ao_vivo.js").text == "window.AO_VIVO = {};"
