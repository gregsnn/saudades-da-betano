"""
O servidor do painel (servidor/app.py): entrega o que o pipeline gravou,
sem deixar pedir arquivo fora da lista.
"""

import json

import pytest
from fastapi.testclient import TestClient

from nucleo import opcoes
from servidor import app as modulo_app
from servidor import nuvem
from servidor.ao_vivo import AoVivoSobDemanda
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
    monkeypatch.setattr(opcoes, "ESTADO_AO_VIVO", tmp_path / "estado.json")
    monkeypatch.delenv("SENHA_DO_PAINEL", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    # Nada de rede: sem monitor no PC, o ao vivo "le" isto.
    monkeypatch.setattr(
        modulo_app.ao_vivo_sob_demanda, "retrato", lambda: {"jogos": [], "lido": True}
    )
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
    # Sem o acompanhar.bat rodando, o proprio servidor le.
    assert http.get("/api/ao-vivo").json() == {"jogos": [], "lido": True}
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


def test_senha_protege_tudo_menos_a_saude(cliente, monkeypatch):
    import base64

    http, _ = cliente
    monkeypatch.setenv("SENHA_DO_PAINEL", "gol-de-placa")
    assert http.get("/api/meta").status_code == 401
    assert http.get("/").status_code == 401
    assert http.get("/saude").status_code == 200

    def com(senha):
        valor = base64.b64encode(f"qualquer:{senha}".encode()).decode()
        return {"Authorization": f"Basic {valor}"}

    assert http.get("/api/meta", headers=com("errada")).status_code == 401
    assert http.get("/api/meta", headers=com("gol-de-placa")).json() == {"jogos": 3}


def _leitura_falsa(monkeypatch, partidas_por_leitura, proxima):
    import acompanhar

    leituras = []

    def uma_leitura(_acompanhamento, agora):
        leituras.append(agora)
        return partidas_por_leitura

    monkeypatch.setattr(acompanhar, "uma_leitura", uma_leitura)
    monkeypatch.setattr(acompanhar, "proxima_leitura", lambda *_a: proxima)
    return leituras


def test_ao_vivo_sob_demanda_so_le_quando_passou_a_hora(tmp_path, monkeypatch):
    from datetime import UTC, datetime, timedelta

    monkeypatch.setattr(opcoes, "ESTADO_AO_VIVO", tmp_path / "estado.json")
    monkeypatch.setattr(opcoes, "CHAVE_DA_API", "chave-falsa")
    agora = datetime(2026, 9, 26, 20, 0, tzinfo=UTC)
    leituras = _leitura_falsa(monkeypatch, [], agora + timedelta(minutes=1))

    monitor = AoVivoSobDemanda()
    monitor.retrato(agora)
    monitor.retrato(agora + timedelta(seconds=30))   # ainda nao: mesmo retrato
    assert len(leituras) == 1
    monitor.retrato(agora + timedelta(seconds=61))   # passou a hora: le de novo
    assert len(leituras) == 2


def test_ao_vivo_sob_demanda_sem_chave_nao_le(tmp_path, monkeypatch):
    monkeypatch.setattr(opcoes, "ESTADO_AO_VIVO", tmp_path / "estado.json")
    monkeypatch.setattr(opcoes, "CHAVE_DA_API", None)
    leituras = _leitura_falsa(monkeypatch, [], None)
    assert AoVivoSobDemanda().retrato()["jogos"] == []
    assert leituras == []


def test_monitor_do_pc_rodando_tem_prioridade(cliente):
    http, tmp_path = cliente
    (tmp_path / "ao_vivo.js").write_text(
        'window.AO_VIVO = {"jogos": [{"id": 7}]};', encoding="utf-8"
    )
    # Arquivo recem-escrito: e o acompanhar.bat no PC, e ele vale.
    assert http.get("/api/ao-vivo").json() == {"jogos": [{"id": 7}]}


def test_nuvem_baixa_o_ramo_quando_o_commit_muda(tmp_path, monkeypatch):
    import io
    import tarfile

    monkeypatch.setenv("GITHUB_TOKEN", "token-de-teste")
    monkeypatch.setattr(nuvem.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(nuvem, "_estado", {"commit": None, "conferido": 0.0,
                                           "pasta": None, "erro": None})
    for nome in ("PASTA_DADOS", "BANCO", "PAGINA"):
        monkeypatch.setattr(opcoes, nome, getattr(opcoes, nome))

    def pacote(conteudo):
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
            dado = conteudo.encode()
            info = tarfile.TarInfo("dono-repo-abc/dados/meta.json")
            info.size = len(dado)
            tar.addfile(info, io.BytesIO(dado))
        return buffer.getvalue()

    pedidos = []

    class Resposta:
        status_code = 200

        def __init__(self, corpo):
            self.corpo = corpo
            self.content = corpo if isinstance(corpo, bytes) else b""

        def raise_for_status(self):
            pass

        def json(self):
            return self.corpo

    commit = {"sha": "a" * 40}

    def get(url, **_k):
        pedidos.append(url)
        if url.endswith("commits/dados"):
            return Resposta(dict(commit))
        return Resposta(pacote('{"jogos": 1}'))

    monkeypatch.setattr(nuvem.requests, "get", get)
    nuvem.sincronizar(agora=1000.0)
    assert (opcoes.PASTA_DADOS / "meta.json").read_text() == '{"jogos": 1}'
    assert sum("tarball" in u for u in pedidos) == 1

    nuvem.sincronizar(agora=1100.0)   # antes de 5 min: nem pergunta
    assert len(pedidos) == 2
    nuvem.sincronizar(agora=1400.0)   # mesmo commit: pergunta, nao baixa
    assert len(pedidos) == 3
    commit["sha"] = "b" * 40
    nuvem.sincronizar(agora=1800.0)   # commit novo: baixa
    assert sum("tarball" in u for u in pedidos) == 2
