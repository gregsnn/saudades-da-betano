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
    monkeypatch.setattr(opcoes, "ESTADO_AO_VIVO", tmp_path / "estado.json")
    monkeypatch.delenv("SENHA_DO_PAINEL", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    # Cada teste com o limite de senha zerado (ele guarda os erros).
    from servidor import seguranca
    monkeypatch.setattr(modulo_app, "tentativas", seguranca.LimiteDeTentativas())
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


def test_aba_vai_comprimida_e_responde_304_quando_nao_mudou(cliente):
    http, tmp_path = cliente
    grande = {"ligas": [{"liga": f"Liga {i}"} for i in range(500)], "jogos": 1}
    arquivo = tmp_path / "dados" / "revisao.json"
    arquivo.write_text(json.dumps(grande), encoding="utf-8")
    resposta = http.get("/api/revisao", headers={"Accept-Encoding": "gzip"})
    assert resposta.headers["content-encoding"] == "gzip"
    assert resposta.json() == grande
    etiqueta = resposta.headers["etag"]
    igual = http.get("/api/revisao", headers={"If-None-Match": etiqueta})
    assert igual.status_code == 304 and igual.content == b""
    # Mudou o arquivo: etiqueta nova, conteudo novo.
    arquivo.write_text('{"ligas": [], "jogos": 0}', encoding="utf-8")
    nova = http.get("/api/revisao", headers={"If-None-Match": etiqueta})
    assert nova.status_code == 200 and nova.json() == {"ligas": [], "jogos": 0}


def test_lista_de_jogos_leva_so_o_card_fechado_e_o_jogo_vem_inteiro(cliente):
    http, tmp_path = cliente
    jogos = [{"fixture_id": i, "home": "A", "away": "B", "intervals": {"x": i},
              "over_0_5": 0.9} for i in range(3)]
    arquivo = tmp_path / "dados" / "jogos.json"
    arquivo.write_text(json.dumps(jogos), encoding="utf-8")
    lista = http.get("/api/jogos").json()
    assert lista == [{"fixture_id": i, "home": "A", "away": "B"} for i in range(3)]
    assert http.get("/api/jogos/2").json() == jogos[2]
    assert http.get("/api/jogos/99").status_code == 404
    # Arquivo novo: a lista e o jogo inteiro acompanham.
    arquivo.write_text(json.dumps(jogos[:1]), encoding="utf-8")
    assert len(http.get("/api/jogos").json()) == 1
    assert http.get("/api/jogos/2").status_code == 404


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
    assert "pipeline ainda não rodou" in resposta.json()["detail"]


def test_ao_vivo_vira_json(cliente):
    http, tmp_path = cliente
    # O proprio servidor le.
    # (e "bilhetes": o estado de agora dos que aguardam - nenhum aqui).
    esperado = {"jogos": [], "lido": True, "bilhetes": {}}
    assert http.get("/api/ao-vivo").json() == esperado


@pytest.mark.skipif(
    not (modulo_app.TELA / "index.html").exists(),
    reason="tela nao compilada (cd painel && npm run build)",
)
def test_tela_compilada(cliente):
    http, _ = cliente
    tela = http.get("/")
    assert tela.status_code == 200 and 'id="app"' in tela.text
    # O index.html e sempre conferido; os arquivos com hash, guardados.
    assert tela.headers["cache-control"] == "no-cache"
    import re

    js = re.search(r'src="(/assets/[^"]+\.js)"', tela.text).group(1)
    assert "immutable" in http.get(js).headers["cache-control"]


def test_painel_antigo_nao_existe_mais(cliente):
    http, _ = cliente
    assert http.get("/legado").status_code == 404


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
    from servidor import leitura_ao_vivo as acompanhar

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
    monkeypatch.setattr(opcoes, "INTERVALO_AO_VIVO", 30)
    leituras = _leitura_falsa(monkeypatch, [], agora + timedelta(seconds=30))

    monitor = AoVivoSobDemanda()
    primeiro = monitor.retrato(agora)                 # a primeira espera a leitura
    assert len(leituras) == 1
    monitor.retrato(agora + timedelta(seconds=20))   # ainda nao: mesmo retrato
    assert len(leituras) == 1
    # Passou a hora: devolve na hora o que ja tinha e le em segundo plano.
    assert monitor.retrato(agora + timedelta(seconds=45)) is primeiro
    monitor.esperar_leitura()
    assert len(leituras) == 2


def test_ao_vivo_velho_espera_a_leitura_nova(tmp_path, monkeypatch):
    # 05/10/2026: a aba voltava do segundo plano (ou a pagina recarregava) e
    # recebia o placar de minutos atras; o novo so no pedido seguinte.
    from datetime import UTC, datetime, timedelta

    monkeypatch.setattr(opcoes, "ESTADO_AO_VIVO", tmp_path / "estado.json")
    monkeypatch.setattr(opcoes, "CHAVE_DA_API", "chave-falsa")
    monkeypatch.setattr(opcoes, "INTERVALO_AO_VIVO", 30)
    agora = datetime(2026, 9, 26, 20, 0, tzinfo=UTC)
    leituras = _leitura_falsa(monkeypatch, [], agora + timedelta(seconds=30))

    monitor = AoVivoSobDemanda()
    monitor.retrato(agora)
    depois = agora + timedelta(minutes=5)             # mais de dois intervalos
    novo = monitor.retrato(depois)
    assert len(leituras) == 2
    assert novo["atualizado_em"] == depois.isoformat()


def test_ao_vivo_sob_demanda_sem_chave_nao_le(tmp_path, monkeypatch):
    monkeypatch.setattr(opcoes, "ESTADO_AO_VIVO", tmp_path / "estado.json")
    monkeypatch.setattr(opcoes, "CHAVE_DA_API", None)
    leituras = _leitura_falsa(monkeypatch, [], None)
    assert AoVivoSobDemanda().retrato()["jogos"] == []
    assert leituras == []


def test_nuvem_baixa_o_ramo_quando_o_commit_muda(tmp_path, monkeypatch):
    import io
    import tarfile

    monkeypatch.setenv("GITHUB_TOKEN", "token-de-teste")
    monkeypatch.setattr(nuvem.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(nuvem, "_estado", {"commit": None, "conferido": 0.0,
                                           "pasta": None, "erro": None})
    for nome in ("PASTA_DADOS", "BANCO"):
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

    # O pedido de quem navega nao espera o GitHub: a conferida vai para uma
    # thread, e ele segue com a versao que ja tem.
    import threading
    import time as relogio

    solta = threading.Event()
    lento = get

    def get_lento(url, **k):
        solta.wait(5)
        return lento(url, **k)

    monkeypatch.setattr(nuvem.requests, "get", get_lento)
    monkeypatch.setattr(nuvem.time, "time", lambda: 5000.0)
    antes = relogio.perf_counter()
    nuvem.sincronizar_sem_esperar()
    assert relogio.perf_counter() - antes < 1
    nuvem.sincronizar_sem_esperar()   # ja tem uma em andamento: nao abre outra
    solta.set()
    for thread in threading.enumerate():
        if thread.name == "sincronizar-dados":
            thread.join(5)
    assert sum("commits" in u for u in pedidos) == 4


def test_sem_tela_compilada_a_api_segue_de_pe(cliente, monkeypatch):
    # Como nos testes do Python no GitHub, que nao rodam o build do Node: o
    # que nao e /api responde 404 em vez de derrubar o pedido.
    http, tmp_path = cliente
    (tela,) = [r for r in app.routes if getattr(r, "name", "") == "tela"]
    monkeypatch.setattr(tela.app, "directory", str(tmp_path / "sem_build"))
    assert http.get("/qualquer-coisa").status_code == 404
    assert http.get("/api/meta").json() == {"jogos": 3}


def test_instalar_no_celular_nao_pede_senha(cliente, monkeypatch):
    # O navegador busca manifesto, icones e service worker sozinho, sem a
    # senha: esses (e so esses) ficam livres. Nenhum tem dado.
    http, _ = cliente
    monkeypatch.setenv("SENHA_DO_PAINEL", "gol-de-placa")
    for livre in ("/manifest.webmanifest", "/sw.js", "/icone-192.png"):
        assert http.get(livre).status_code != 401, livre
    assert http.get("/api/jogos").status_code == 401


def test_jogo_encerrado_junta_previsao_mercados_e_lances(
    cliente, tmp_path, monkeypatch
):
    import banco

    http, _ = cliente
    db = tmp_path / "h.db"
    monkeypatch.setattr(opcoes, "BANCO", db)
    conexao = banco._abrir(db)
    conexao.execute(
        "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo, liga,"
        " casa, fora, lambda_casa, lambda_fora, p_casa, p_empate, p_fora,"
        " gols_casa, gols_fora) VALUES (7, 'x', 'x', '2026-09-26T19:00:00Z', 'L',"
        " 'A', 'B', 1.2, 0.9, 0.45, 0.28, 0.27, 2, 1)"
    )
    conexao.commit()
    conexao.close()
    banco.guardar_mercados(db, [{"fixture_id": 7, "over_2_5": 0.48, "btts": 0.5}])
    banco.guardar_depois_do_jogo(db, {7: {
        "lances": [{"tipo": "gol", "lado": "casa", "minuto": "10'",
                    "jogador": "Fulano", "placar": [1, 0]}],
        "estatisticas": {"escanteios": [3, 2]}, "escalacao": None,
    }})

    resposta = http.get("/api/jogo/7").json()
    assert resposta["placar"] == [2, 1]
    assert resposta["lances"][0]["jogador"] == "Fulano"
    assert {m["chave"] for m in resposta["mercados"]} == {"over_2_5", "btts"}
    assert resposta["mercados"][0]["rotulo"] == "Ambas equipes marcam"
    assert resposta["destaques"] == ["btts"] and resposta["escudos"] == [None, None]
    assert http.get("/api/jogo/8").status_code == 404
    # Um id maior que o inteiro do SQLite dava erro 500 (12/10/2026): agora 422.
    assert http.get("/api/jogo/99999999999999999999999").status_code == 422
    assert http.get("/api/jogos/99999999999999999999999").status_code == 422


def test_jogo_de_banco_velho_sem_tabelas_novas(cliente, tmp_path, monkeypatch):
    import banco

    http, _ = cliente
    db = tmp_path / "h.db"
    monkeypatch.setattr(opcoes, "BANCO", db)
    conexao = banco._abrir(db)
    conexao.execute(
        "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo)"
        " VALUES (9, 'x', 'x', '2026-09-26T19:00:00Z')"
    )
    conexao.commit()
    conexao.close()
    resposta = http.get("/api/jogo/9").json()
    assert resposta["mercados"] == [] and resposta["lances"] is None


def test_telemetria_recebe_erros_e_medidas_e_resume(cliente, monkeypatch):
    from collections import deque

    from servidor import telemetria

    monkeypatch.setattr(telemetria, "_eventos", deque(maxlen=10))
    http, _ = cliente
    for valor, nota in ((1200, "good"), (1800, "good"), (3000, "needs-improvement"),
                        (5000, "poor")):
        resposta = http.post("/api/telemetria", json={
            "tipo": "medida", "nome": "LCP", "valor": valor, "nota": nota,
            "pagina": "#jogos"})
        assert resposta.status_code == 204
    http.post("/api/telemetria", json={
        "tipo": "erro", "onde": "card de jogo", "mensagem": "x is undefined",
        "pagina": "#jogos"})
    # Fora do formato (nome inventado, texto enorme): recusado, nada guardado.
    assert http.post("/api/telemetria", json={
        "tipo": "medida", "nome": "XYZ", "valor": 1, "nota": "good",
        "pagina": "#"}).status_code == 422
    assert http.post("/api/telemetria", json={
        "tipo": "erro", "onde": "a", "mensagem": "m" * 5000,
        "pagina": "#"}).status_code == 422

    resumo = http.get("/api/telemetria").json()
    assert resumo["medidas"]["LCP"] == {"visitas": 4, "p75": 5000, "boas": 0.5}
    assert resumo["erros_por_lugar"] == {"card de jogo": 1}
    assert resumo["ultimos_erros"][0]["mensagem"] == "x is undefined"


def test_senha_errada_demais_bloqueia_o_endereco(cliente, monkeypatch):
    import base64

    http, _ = cliente
    monkeypatch.setenv("SENHA_DO_PAINEL", "gol-de-placa")

    def com(senha):
        valor = base64.b64encode(f"x:{senha}".encode()).decode()
        return {"Authorization": f"Basic {valor}"}

    # Sem senha nenhuma (o primeiro pedido de toda visita) nao conta.
    for _ in range(15):
        assert http.get("/api/meta").status_code == 401
    for _ in range(10):
        assert http.get("/api/meta", headers=com("chute")).status_code == 401
    bloqueado = http.get("/api/meta", headers=com("gol-de-placa"))
    assert bloqueado.status_code == 429 and int(bloqueado.headers["retry-after"]) > 0
    # Outro endereco (atras do proxy do Render) segue podendo.
    outro = {**com("gol-de-placa"), "X-Forwarded-For": "200.1.2.3"}
    assert http.get("/api/meta", headers=outro).status_code == 200


def test_toda_resposta_leva_os_cabecalhos_de_seguranca(cliente):
    http, _ = cliente
    for caminho in ("/api/meta", "/saude", "/api/docs"):
        cabecalhos = http.get(caminho).headers
        assert cabecalhos["x-content-type-options"] == "nosniff"
        assert cabecalhos["x-frame-options"] == "DENY"
    politica = http.get("/api/meta").headers["content-security-policy"]
    assert "script-src 'self'" in politica and "frame-ancestors 'none'" in politica
    # O Swagger vem de um CDN: a documentacao fica sem a politica.
    assert "content-security-policy" not in http.get("/api/docs").headers


def test_escudo_pelo_servidor_so_dos_sites_de_escudo(cliente, monkeypatch):
    # 05/10/2026: a foto do bilhete precisa dos escudos pelo proprio painel.
    from servidor import escudos

    class Resposta:
        status_code = 200
        headers = {"content-type": "image/png"}
        content = b"\x89PNG..."

    pedidos = []
    monkeypatch.setattr(escudos, "_guardados", escudos.OrderedDict())
    monkeypatch.setattr(escudos.requests, "get",
                        lambda url, **_k: pedidos.append(url) or Resposta())
    c, _ = cliente
    url = "https://images.fotmob.com/image_resources/logo/teamlogo/5890.png"
    r = c.get("/api/escudo", params={"url": url})
    assert r.status_code == 200 and r.content == Resposta.content
    assert r.headers["content-type"] == "image/png"
    c.get("/api/escudo", params={"url": url})
    assert pedidos == [url]                       # a segunda veio da memoria
    for fora in ("https://exemplo.com/x.png", "http://images.fotmob.com/x.png",
                 "https://images.fotmob.com.exemplo.com/x.png"):
        assert c.get("/api/escudo", params={"url": fora}).status_code == 400

    Resposta.headers = {"content-type": "text/html"}
    outro = "https://crests.football-data.org/1.png"
    assert c.get("/api/escudo", params={"url": outro}).status_code == 400


def test_dados_novos_na_nuvem_sao_aquecidos_fora_do_pedido(monkeypatch):
    """Commit novo -> a lista e as abas montadas na thread da conferencia."""
    from servidor import nuvem

    chamadas = []
    monkeypatch.setattr(nuvem, "DEPOIS_DE_BAIXAR", [lambda: chamadas.append("ok")])
    nuvem._aquecer()
    assert chamadas == ["ok"]

    def quebra():
        raise RuntimeError("sem disco")

    monkeypatch.setattr(
        nuvem, "DEPOIS_DE_BAIXAR", [quebra, lambda: chamadas.append("depois")])
    nuvem._aquecer()  # a falha de uma tarefa nao impede a outra nem sobe
    assert chamadas == ["ok", "depois"]


def test_bilhetes_gravados_sem_a_banca_sao_completados_na_hora():
    """O arquivo de antes de 11/10/2026 nao tem estado.colocado e voltou."""
    antigo = {"bilhetes": [{
        "nome": "B", "dia": "2026-09-28", "criado_em": "2026-09-28T09:00:00Z",
        "valor": 10, "aposta": 2.0, "chance": 0.5, "situacao": "bateu",
        "tipo": "simples", "origem": "automatico",
        "selecoes": [{"fixture_id": 1, "chave": "over_2_5", "prob": 0.5,
                      "situacao": "bateu", "inicio": "2026-09-28T12:00:00Z"}],
    }]}
    bruto = json.dumps(antigo).encode()

    pronto = json.loads(modulo_app.bilhetes_de_antes_completos(bruto))

    estado = pronto["bilhetes"][0]["estado"]
    assert (estado["colocado"], estado["voltou"]) == (2.0, 4.0)
    # Completo, os bytes passam intactos.
    completo = json.dumps(pronto).encode()
    assert modulo_app.bilhetes_de_antes_completos(completo) is completo


def test_telemetria_com_infinito_no_corpo_e_recusada_nao_derruba(cliente):
    """12/10/2026: 1e999 no corpo dava erro 500 na resposta do 422."""
    http = cliente[0] if isinstance(cliente, tuple) else cliente
    corpo = '{"tipo":"medida","nome":"LCP","valor":1e999}'
    resposta = http.post("/api/telemetria", content=corpo,
                         headers={"Content-Type": "application/json"})
    assert resposta.status_code == 422


def test_ao_vivo_com_bilhetes_json_cortado_nao_da_500(cliente):
    """Falha injetada (12/10/2026): o arquivo cortado derrubava o ao vivo."""
    http, tmp_path = cliente
    arquivo = tmp_path / "dados" / "bilhetes.json"
    arquivo.write_text('{"bilhetes": [{"id": "a"', encoding="utf-8")
    assert http.get("/api/ao-vivo").status_code == 200
    arquivo.write_text("", encoding="utf-8")
    assert http.get("/api/ao-vivo").status_code == 200
