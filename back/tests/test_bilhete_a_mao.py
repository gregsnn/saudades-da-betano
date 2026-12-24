"""O bilhete que o dono monta: a conta, as recusas e a ida e volta pelo servidor."""

import json
import math
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

import banco
from casos import bilhete_a_mao, bilhetes, bilhetes_automaticos
from modelo.bilhetes import a_mao
from modelo.gols.tempos import half_time_probabilities
from nucleo import opcoes, poisson
from saida.contrato import PalpitesDoJogo, PreviaDoBilhete
from servidor.app import app

AGORA = datetime(2026, 12, 23, 22, 0, tzinfo=UTC)


def _jogo(fid=1, inicio="2026-12-24T17:00:00Z", **mudar):
    lc, lf = 1.6, 1.1
    return {"fixture_id": fid, "home": f"Casa{fid}", "away": f"Fora{fid}",
            "league": "Liga", "utc_date": inicio, "lambda_home": lc,
            "lambda_away": lf, "home_win": 0.48, "draw": 0.25, "away_win": 0.27,
            "over_1_5": poisson.chance_de_passar(lc + lf, 1.5),
            "under_1_5": 1 - poisson.chance_de_passar(lc + lf, 1.5),
            "over_2_5": poisson.chance_de_passar(lc + lf, 2.5),
            "under_2_5": 1 - poisson.chance_de_passar(lc + lf, 2.5),
            **half_time_probabilities(lc, lf, lc * 0.44, lf * 0.44), **mudar}


TRES = [(1, "home_win"), (2, "over_2_5"), (3, "over_1_5")]
JOGOS = {1: _jogo(), 2: _jogo(2, "2026-12-25T01:00:00Z"), 3: _jogo(3)}


def test_o_dia_e_o_do_primeiro_jogo_e_a_chance_o_produto():
    dia, b = a_mao.montar([(2, "home_win"), (1, "over_2_5")], JOGOS, AGORA, "  Fé  ")
    assert (dia, b["nome"], b["origem"]) == ("2026-12-24", "Fé", "manual")
    assert [s["fixture_id"] for s in b["selecoes"]] == [1, 2]
    assert a_mao.chance_de(b) == pytest.approx(0.48 * JOGOS[1]["over_2_5"], abs=1e-3)
    assert a_mao.montar([(1, "home_win")], JOGOS, AGORA)[1]["nome"] == a_mao.NOME


def test_dois_palpites_do_mesmo_jogo_usam_a_chance_conjunta():
    _, b = a_mao.montar([(1, "home_win"), (1, "over_2_5")], JOGOS, AGORA)
    (selecao,) = b["selecoes"]
    assert selecao["chave"] == "over_2_5+home_win"
    # Andam juntas: mais que o produto, menos que a menor das duas.
    assert 0.48 * JOGOS[1]["over_2_5"] < selecao["prob"] < 0.48


def test_juntar_um_palpite_nunca_aumenta_a_chance():
    # A vitoria das odds (44%) e menor que a da tabela de placares: juntar
    # "mais de 0.5", que ela ja garante, nao pode subir a chance.
    jogos = {1: _jogo(home_win=0.44, over_0_5=0.93)}
    _, b = a_mao.montar([(1, "home_win"), (1, "over_0_5")], jogos, AGORA)
    assert b["selecoes"][0]["prob"] == 0.44


def test_o_1o_tempo_entra_junto_com_o_jogo_todo():
    j = JOGOS[1]

    def junto(*chaves):
        _, b = a_mao.montar([(1, c) for c in chaves], JOGOS, AGORA)
        return b["selecoes"][0]["prob"]
    # Quem vence o 1o tempo quase sempre vence o jogo: bem mais que o produto.
    venceu = junto("home_win", "ht_home_win")
    assert 1.4 * j["home_win"] * j["ht_home_win"] < venceu < j["ht_home_win"]
    # 2 gols ate o intervalo ja garantem mais de 1.5 no jogo.
    assert junto("over_1_5", "ht_over_1_5") == pytest.approx(j["ht_over_1_5"], abs=1e-3)
    # Sem gol no 1o tempo e poucos no jogo: o 2o tempo sozinho decide.
    um_ou_menos = math.exp(-j["sh_expected"]) * (1 + j["sh_expected"])
    assert junto("under_1_5", "ht_under_0_5") == pytest.approx(
        j["ht_under_0_5"] * um_ou_menos, abs=1e-3)


@pytest.mark.parametrize(("escolhas", "motivo"), [
    ([], "pelo menos um"),
    ([(9, "home_win")], "saiu da lista"),
    ([(4, "home_win")], "já começou"),
    ([(1, "draw")], "não tem"),
    ([(1, "escanteios_over_9_5")], "não tem"),
    ([(1, "home_win"), (1, "away_win")], "não acontecem juntos"),
    ([(1, "over_2_5"), (1, "under_2_5")], "não acontecem juntos"),
    ([(1, "under_1_5"), (1, "ht_over_1_5")], "não acontecem juntos"),
    ([(1, "over_1_5"), (1, "under_2_5"), (1, "over_2_5")], "não acontecem juntos")])
def test_o_que_nao_da_diz_por_que(escolhas, motivo):
    jogos = {**JOGOS, 4: _jogo(4, "2026-12-23T21:00:00Z")}
    with pytest.raises(a_mao.EscolhaInvalida, match=motivo):
        a_mao.montar(escolhas, jogos, AGORA)


def test_so_apaga_o_feito_a_mao_antes_do_primeiro_jogo(tmp_path):
    db = tmp_path / "h.db"
    dia, b = a_mao.montar(TRES, JOGOS, AGORA)
    with pytest.raises(a_mao.EscolhaInvalida, match="Falta 1 jogo"):
        bilhete_a_mao.guardar(db, dia, {**b, "selecoes": b["selecoes"][:2]})
    automatico = {**b, "origem": "automatico", "tipo": "segura", "nome": "Auto"}
    banco.gravar_bilhetes(db, dia, [automatico])
    meu = bilhete_a_mao.guardar(db, dia, b)
    with pytest.raises(a_mao.EscolhaInvalida, match="igual"):
        bilhete_a_mao.guardar(db, dia, {**b, "nome": "Outro"})
    do_auto = bilhete_a_mao.id_do_bilhete({**automatico, "dia": dia})
    for ident, quando in ((do_auto, AGORA), ("nada", AGORA),
                          (meu, AGORA + timedelta(hours=20))):
        with pytest.raises(a_mao.EscolhaInvalida, match="apagar"):
            bilhete_a_mao.apagar(db, ident, quando)
    bilhete_a_mao.apagar(db, meu, AGORA)
    assert [x["nome"] for x in bilhetes.ler_do_banco(db, dia)] == ["Auto"]


def test_o_meu_bilhete_nao_impede_os_automaticos_do_dia(tmp_path):
    db = tmp_path / "h.db"
    dia, b = a_mao.montar(TRES, JOGOS, AGORA)
    bilhete_a_mao.guardar(db, dia, b)
    previsoes = [{**j, "confidence": "alta"} for j in JOGOS.values()]
    novos = bilhetes_automaticos.montar_se_for_a_hora(previsoes, db, AGORA,
                                                      pasta=tmp_path)
    assert novos
    assert sum(x["origem"] == "manual" for x in bilhetes.ler_do_banco(db, dia)) == 1
    assert not any(s["fixture_id"] == 1 and s["chave"] == "away_win"
                   for n in novos for s in n["selecoes"])


@pytest.fixture
def http(tmp_path, monkeypatch):
    amanha = (datetime.now(UTC) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    (tmp_path / "jogos.json").write_text(
        json.dumps([_jogo(i, amanha) for i in (1, 2, 3)]), encoding="utf-8")
    monkeypatch.setattr(opcoes, "PASTA_DADOS", tmp_path)
    monkeypatch.setattr(opcoes, "BANCO", tmp_path / "h.db")
    monkeypatch.delenv("SENHA_DO_PAINEL", raising=False)
    return TestClient(app)


def test_da_escolha_na_tela_ao_bilhete_na_aba_e_de_volta(http):
    grupos = http.get("/api/palpites/1").json()
    PalpitesDoJogo.model_validate(grupos)
    assert [o["rotulo"] for o in grupos["grupos"][1]["opcoes"]] == [
        "Casa1 vence", "Fora1 vence"]
    assert http.get("/api/palpites/99").status_code == 404
    pedido = {"nome": "Meu", "palpites": [{"fixture_id": 1, "chave": "home_win"},
                                          {"fixture_id": 2, "chave": "over_2_5"}]}
    # Com dois jogos ja mostra a conta, mas nao guarda.
    previa = http.post("/api/bilhetes/previa", json=pedido).json()
    assert previa["falta"].startswith("Falta 1 jogo")
    assert http.post("/api/bilhetes", json=pedido).status_code == 409
    pedido["palpites"].append({"fixture_id": 3, "chave": "ht_under_1_5"})
    previa = http.post("/api/bilhetes/previa", json=pedido).json()
    PreviaDoBilhete.model_validate(previa)
    assert previa["falta"] is None
    assert previa["cotacao"] == pytest.approx(1 / previa["chance"])
    guardado = http.post("/api/bilhetes", json=pedido)
    assert guardado.status_code == 201
    igual = http.post("/api/bilhetes", json=pedido)
    assert igual.status_code == 409 and "igual" in igual.json()["detail"]

    def meus():
        return [b for b in http.get("/api/bilhetes").json()["bilhetes"]
                if b["origem"] == "manual" and b["nome"] == "Meu"]
    (b,) = meus()
    assert (b["id"], b["forma"], b["situacao"]) == (
        guardado.json()["id"], "múltipla", "aguardando")
    assert http.delete(f"/api/bilhetes/{b['id']}").status_code == 204
    assert meus() == []
    assert http.delete(f"/api/bilhetes/{b['id']}").status_code == 409


def test_pedido_torto_e_recusado(http):
    assert http.post("/api/bilhetes", json={"palpites": []}).status_code == 409
    assert http.post("/api/bilhetes", json={"palpites": 3}).status_code == 422
    # Um formulario de outro site nao guarda bilhete: so JSON declarado entra.
    texto = json.dumps({"palpites": [{"fixture_id": 1, "chave": "home_win"}]})
    assert http.post("/api/bilhetes", content=texto,
                     headers={"Content-Type": "text/plain"}).status_code == 422
