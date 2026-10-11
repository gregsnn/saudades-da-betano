import json
from datetime import UTC, datetime, timedelta

import pytest

import banco
from ferramentas import vigia
from ferramentas.vigia_regras import banco as regras_banco
from ferramentas.vigia_regras import bilhetes as regras
from modelo.bilhetes_automaticos import ao_vivo, comum

# 30/09/2026 12h de Brasilia.
AGORA = datetime(2026, 9, 30, 15, 0, tzinfo=UTC)


def _iso(delta):
    return (AGORA + delta).strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture
def pasta(tmp_path):
    """Um ramo dados em ordem: pipeline de 1h atras, log limpo, banco vazio."""
    (tmp_path / "dados").mkdir()
    (tmp_path / "dados" / "meta.json").write_text(
        json.dumps({"atualizado_em": _iso(timedelta(hours=-1))}), encoding="utf-8")
    (tmp_path / "dados" / "bilhetes.json").write_text(
        json.dumps({"estrategias": [], "familias": []}), encoding="utf-8")
    (tmp_path / "log_atualizar.txt").write_text(
        "Código: abc\n...\nTempo desta execução: 3.1 min\n", encoding="utf-8")
    banco._abrir(tmp_path / "historico.db").close()
    return tmp_path


def _previsao(pasta, fixture_id, inicio, placar=None, liga="L"):
    conn = banco._abrir(pasta / "historico.db")
    conn.execute(
        "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo, liga, "
        "casa, fora, gols_casa, gols_fora) VALUES (?, 'x', 'x', ?, ?, 'A', 'B', ?, ?)",
        (fixture_id, inicio, liga, *(placar or (None, None))))
    conn.commit()
    conn.close()


def _niveis(achados):
    return {a.regra: a.nivel for a in achados}


def test_os_limites_sao_os_do_gerador():
    assert regras.MAXIMO_POR_JOGO == comum.MAXIMO_POR_JOGO
    assert regras.MAXIMO_AO_VIVO == ao_vivo.MAXIMO_AO_VIVO
    assert regras.HORA_DE_MONTAR == comum.HORA_DE_MONTAR


def test_tudo_em_ordem(pasta):
    achados = vigia.conferir(pasta, AGORA)
    assert not [a for a in achados if a.nivel != vigia.OK]
    assert "Tudo em ordem" in vigia.relatorio(achados, AGORA)


def test_pipeline_parado_e_alerta(pasta):
    (pasta / "dados" / "meta.json").write_text(
        json.dumps({"atualizado_em": "2026-09-30T08:00-03:00"}), encoding="utf-8")
    achados = vigia.conferir(pasta, AGORA)
    assert _niveis(achados)["pipeline"] == vigia.ALERTA
    assert "4.0h" in next(a.titulo for a in achados if a.regra == "pipeline")


def test_ultima_execucao_com_falha_e_alerta_e_falha_antiga_so_aviso():
    runs = [{"status": "completed", "conclusion": "failure", "created_at": _iso(
        timedelta(hours=-1)), "html_url": "u"}]
    assert vigia.execucoes(runs, "Atualizar", AGORA)[0].nivel == vigia.ALERTA
    runs.insert(0, {"status": "completed", "conclusion": "success",
                    "created_at": _iso(timedelta(minutes=-10))})
    assert vigia.execucoes(runs, "Atualizar", AGORA)[0].nivel == vigia.AVISO
    # Rodando agora nao conta; falha de ontem cedo, fora das 24h, tambem nao.
    runs = [{"status": "in_progress", "created_at": _iso(timedelta(minutes=-1))},
            {"status": "completed", "conclusion": "failure",
             "created_at": _iso(timedelta(hours=-30))}]
    assert vigia.execucoes(runs, "Atualizar", AGORA)[0].nivel == vigia.OK


def test_bilhetes_do_dia_que_nao_sairam(pasta):
    for i in range(3):
        _previsao(pasta, i, _iso(timedelta(hours=5)))
    assert _niveis(vigia.conferir(pasta, AGORA))["bilhetes-do-dia"] == vigia.ALERTA
    # As 6h30 ainda e cedo.
    cedo = datetime(2026, 9, 30, 9, 30, tzinfo=UTC)
    assert "bilhetes-do-dia" not in _niveis(vigia.bilhetes_do_dia(
        banco._abrir(pasta / "historico.db"), cedo))
    banco.gravar_bilhetes(pasta / "historico.db", "2026-09-30",
                          [{"tipo": "simples", "selecoes": []}])
    assert _niveis(vigia.conferir(pasta, AGORA))["bilhetes-do-dia"] == vigia.OK


def test_dia_sem_jogo_sem_bilhete_e_normal(pasta):
    assert _niveis(vigia.conferir(pasta, AGORA))["bilhetes-do-dia"] == vigia.OK


def test_jogo_sem_placar(pasta):
    _previsao(pasta, 1, _iso(timedelta(hours=-30)))
    _previsao(pasta, 2, _iso(timedelta(hours=-3)))  # acabou agora: ainda nao
    achados = vigia.conferir(pasta, AGORA)
    assert _niveis(achados)["sem-placar"] == vigia.AVISO
    for i in range(10, 20):
        _previsao(pasta, i, _iso(timedelta(days=-2)))
    assert _niveis(vigia.conferir(pasta, AGORA))["sem-placar"] == vigia.ALERTA


def test_mercado_parado(pasta):
    _previsao(pasta, 1, _iso(timedelta(days=-4)), placar=(1, 0))
    conn = banco._abrir(pasta / "historico.db")
    conn.execute("INSERT INTO mercados VALUES (1, 'escanteios_over_9_5', 0.5, NULL)")
    conn.commit()
    conn.close()
    achado = next(a for a in vigia.conferir(pasta, AGORA)
                  if a.regra == "mercados-parados")
    assert achado.nivel == vigia.AVISO
    assert "escanteios: 1 mercados em 1 jogos" in achado.detalhes


def _selecao(fixture_id, chave, inicio):
    return {"fixture_id": fixture_id, "chave": chave, "jogo": f"J{fixture_id}",
            "inicio": inicio, "prob": 0.5}


def test_limites_dos_bilhetes(pasta):
    db = pasta / "historico.db"
    tarde = _iso(timedelta(hours=6))
    cinco = [{"tipo": "multipla", "criado_em": _iso(timedelta(hours=-5)),
              "selecoes": [_selecao(1, f"m{i}", tarde)]} for i in range(5)]
    banco.gravar_bilhetes(db, "2026-09-30", cinco)
    assert _niveis(vigia.conferir(pasta, AGORA))["limite-por-jogo"] == vigia.ALERTA

    banco.gravar_bilhetes(db, "2026-09-29", [
        {"tipo": "simples", "criado_em": _iso(timedelta(hours=-5)),
         "selecoes": [_selecao(2, "btts", tarde)]}] * 2)
    assert _niveis(vigia.conferir(pasta, AGORA))["mercado-repetido"] == vigia.ALERTA

    banco.gravar_bilhetes(db, "2026-09-28", [
        {"tipo": "simples", "criado_em": _iso(timedelta(hours=-1)),
         "selecoes": [_selecao(3, "btts", _iso(timedelta(hours=-2)))]}])
    assert _niveis(vigia.conferir(pasta, AGORA))["bilhete-depois-do-inicio"] == \
        vigia.ALERTA

    banco.gravar_bilhetes(db, "2026-09-30", [{"tipo": "ao_vivo", "selecoes": []}]
                          * (regras.MAXIMO_AO_VIVO + 1), acrescentar=True)
    assert _niveis(vigia.conferir(pasta, AGORA))["limite-ao-vivo"] == vigia.ALERTA


def test_ao_vivo_montado_depois_do_inicio_e_o_normal(pasta):
    banco.gravar_bilhetes(pasta / "historico.db", "2026-09-30", [
        {"tipo": "ao_vivo", "criado_em": _iso(timedelta(hours=-1)),
         "selecoes": [_selecao(3, "btts", _iso(timedelta(hours=-2)))]}])
    assert _niveis(vigia.conferir(pasta, AGORA))["limites-dos-bilhetes"] == vigia.OK


def test_log_com_erro_e_avisos(pasta):
    (pasta / "log_atualizar.txt").write_text(
        "  [AVISO] Flashscore fora desta vez: 503\n"
        "  [AVISO] Flashscore fora desta vez: 503\n"
        "Traceback (most recent call last):\n  File x\nValueError: quebrou\n"
        "Tempo desta execução: 42.0 min\n", encoding="utf-8")
    niveis = _niveis(vigia.conferir(pasta, AGORA))
    assert niveis["log-erro"] == vigia.ALERTA
    assert niveis["log-avisos"] == vigia.AVISO
    assert niveis["lenta"] == vigia.AVISO


def test_gerador_de_bilhetes_que_falhou_e_alerta(pasta):
    (pasta / "log_atualizar.txt").write_text(
        "  (sem os bilhetes do dia desta vez: campo do bilhete sem coluna)\n"
        "Tempo desta execução: 9.0 min\n", encoding="utf-8")
    assert _niveis(vigia.conferir(pasta, AGORA))["bilhetes-falharam"] == vigia.ALERTA


def test_vereditos_fora_do_esperado(pasta):
    (pasta / "dados" / "bilhetes.json").write_text(json.dumps({
        "estrategias": [{"estrategia": "ao vivo · bingo", "veredito": "acima",
                         "bateram": 7, "conferidos": 40, "bateram_esperado": 4.1}],
        "familias": [{"familia": "Chutes", "veredito": "abaixo", "previsto": 0.4,
                      "aconteceu": 0.2, "mercados": 90}]}), encoding="utf-8")
    achado = next(a for a in vigia.conferir(pasta, AGORA) if a.regra == "vereditos")
    assert achado.nivel == vigia.AVISO
    assert len(achado.detalhes) == 2


def test_backup_do_dia():
    assert vigia.backup_do_dia(None, AGORA) == []
    assert vigia.backup_do_dia(False, AGORA)[0].nivel == vigia.ALERTA
    assert vigia.backup_do_dia(True, AGORA)[0].nivel == vigia.OK
    assert vigia.backup_do_dia(False, datetime(2026, 9, 30, 11, tzinfo=UTC)) == []


def test_banco_de_antes_das_migracoes_so_avisa(pasta):
    (pasta / "historico.db").unlink()
    import sqlite3

    sqlite3.connect(pasta / "historico.db").execute(
        "CREATE TABLE previsoes (fixture_id INTEGER, data_jogo TEXT, gols_casa INTEGER,"
        " liga TEXT, casa TEXT, fora TEXT)").connection.close()
    niveis = _niveis(vigia.conferir(pasta, AGORA))
    assert niveis["banco-versao"] == vigia.AVISO
    assert vigia.ALERTA not in niveis.values()


class GitHubDeMentira(vigia.GitHub):
    def __init__(self, issues=()):
        self.issues = list(issues)
        self.feito = []

    def pedir(self, metodo, caminho, corpo=None):
        self.feito.append((metodo, caminho, corpo))
        if metodo == "GET" and caminho.startswith("/issues"):
            return [i for i in self.issues if i["state"] == "open"]
        return {}


def test_issue_abre_muda_so_quando_os_alertas_mudam_e_fecha():
    alerta = [vigia.Achado(vigia.ALERTA, "pipeline", "parado")]
    github = GitHubDeMentira()
    assert github.cuidar_da_issue(alerta, "texto", "dono") == "issue aberta"
    corpo = github.feito[-1][2]["body"]
    assert "@dono" in corpo

    aberta = {"number": 7, "state": "open", "title": vigia.TITULO_DA_ISSUE,
              "body": corpo}
    github = GitHubDeMentira([aberta])
    assert github.cuidar_da_issue(alerta, "texto", "dono") == \
        "issue já aberta, alertas iguais"
    outro = [vigia.Achado(vigia.ALERTA, "backup", "sem backup")]
    assert github.cuidar_da_issue(outro, "texto", "dono") == "issue atualizada"
    assert github.cuidar_da_issue(
        [vigia.Achado(vigia.AVISO, "x", "y")], "texto", "dono") == "issue fechada"
    assert GitHubDeMentira().cuidar_da_issue([], "texto", "dono") == "sem issue"


def _bilhete_do_json(nome, situacao, resultado, inicio=None, dia="2026-09-30"):
    return {"id": nome, "nome": nome, "dia": dia, "origem": "automatico",
            "situacao": situacao, "estado": {"resultado": resultado},
            "selecoes": [{"inicio": inicio or _iso(timedelta(hours=-2))}]}


def _com_bilhetes(pasta, *bilhetes):
    (pasta / "dados" / "bilhetes.json").write_text(json.dumps(
        {"estrategias": [], "familias": [], "bilhetes": list(bilhetes)}),
        encoding="utf-8")


def test_bilhete_com_a_cor_errada_e_arquivo_sem_os_do_banco(pasta):
    # 01/10/2026: o que a tela conta tem que bater com a conferencia e o banco.
    _com_bilhetes(pasta, _bilhete_do_json("A", "bateu", "rolando"))
    niveis = _niveis(vigia.conferir(pasta, AGORA))
    assert niveis["estado-dos-bilhetes"] == vigia.ALERTA
    assert niveis["arquivo-x-banco"] == vigia.ALERTA  # 1 no arquivo, 0 no banco


def test_bilhete_aguardando_com_jogos_acabados_ha_horas(pasta):
    velho = _bilhete_do_json("A", "aguardando", "rolando", _iso(timedelta(hours=-12)))
    _com_bilhetes(pasta, {**velho, "origem": "manual"})
    assert _niveis(vigia.conferir(pasta, AGORA))["bilhetes-presos"] == vigia.AVISO


def test_decidido_que_muda_ou_some_entre_execucoes_e_alerta():
    antes = {"bilhetes": [_bilhete_do_json("A", "bateu", "bateu"),
                          _bilhete_do_json("B", "nao_bateu", "caiu"),
                          _bilhete_do_json("C", "aguardando", "rolando")]}
    depois = {"bilhetes": [_bilhete_do_json("A", "aguardando", "rolando"),
                           _bilhete_do_json("C", "bateu", "bateu")]}
    achado = vigia.decididos_que_mudaram(antes, depois)[0]
    assert achado.nivel == vigia.ALERTA
    assert len(achado.detalhes) == 2  # A voltou atras, B sumiu; C pode decidir
    assert vigia.decididos_que_mudaram(depois, depois)[0].nivel == vigia.OK


def test_jogo_remarcado_volta_a_contar_sem_placar(pasta):
    # Cancelado na data dele: fora da conta. Remarcado para depois (03/10/2026):
    # a data guardada passou da de quando saiu de jogo, e ele ainda vai ser
    # jogado - sem placar 26h depois da data nova, e acusado.
    _previsao(pasta, 1, _iso(timedelta(hours=-30)))
    _previsao(pasta, 2, _iso(timedelta(hours=-30)))
    banco.guardar_fora_de_jogo(pasta / "historico.db", [
        (1, "CANCELLED", _iso(timedelta(hours=-30))),
        (2, "POSTPONED", _iso(timedelta(days=-5)))], remarcados=True)
    achado = next(a for a in vigia.conferir(pasta, AGORA) if a.regra == "sem-placar")
    assert achado.nivel == vigia.AVISO
    assert len(achado.detalhes) == 1  # so o remarcado


def test_banco_grande_e_aviso_e_perto_do_limite_do_github_e_alerta(pasta, monkeypatch):
    # 07/10/2026: o GitHub recusa arquivo de mais de 100 MB.
    monkeypatch.setattr(regras_banco, "BANCO_GRANDE_MB", 0.00001)
    assert _niveis(vigia.conferir(pasta, AGORA))["banco-tamanho"] == vigia.AVISO
    monkeypatch.setattr(regras_banco, "BANCO_NO_LIMITE_MB", 0.00002)
    assert _niveis(vigia.conferir(pasta, AGORA))["banco-tamanho"] == vigia.ALERTA


def test_o_vigia_roda_como_script_sem_o_back_no_caminho(tmp_path):
    """Os workflows chamam `python back/ferramentas/vigia.py`: so ferramentas/
    esta no caminho, e o pacote das regras tem que ser achado mesmo assim."""
    import os
    import subprocess
    import sys
    from pathlib import Path

    script = Path(vigia.__file__)
    resultado = subprocess.run(
        [sys.executable, str(script), str(tmp_path)],
        capture_output=True, text=True, encoding="utf-8", cwd=tmp_path,
        env={"PYTHONIOENCODING": "utf-8",
             "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")},
        check=False,
    )
    assert "ModuleNotFoundError" not in resultado.stderr, resultado.stderr
    assert "# Vigia" in resultado.stdout
