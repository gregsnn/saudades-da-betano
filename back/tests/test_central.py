"""A central: o que roda quando, o backup do dia e a vinda do historico."""

import sqlite3
import zipfile
from datetime import UTC, datetime, timedelta

import central
from ferramentas import trazer_historico
from nucleo import opcoes

MEIO_DIA = datetime(2026, 12, 23, 15, 0, tzinfo=UTC)


def _banco(arquivo, atualizado):
    conn = sqlite3.connect(arquivo)
    conn.execute("CREATE TABLE previsoes (atualizado_em TEXT)")
    conn.execute("INSERT INTO previsoes VALUES (?)", (atualizado,))
    conn.commit()
    conn.close()


def test_dados_velhos_ou_ausentes_atualizam_ao_abrir():
    assert central.Agenda().tarefa(MEIO_DIA) == "completa"
    assert central.Agenda(MEIO_DIA - timedelta(days=7)).tarefa(MEIO_DIA) == "completa"
    recente = central.Agenda(MEIO_DIA - timedelta(minutes=40))
    assert recente.tarefa(MEIO_DIA) == "ao_vivo"


def test_a_agenda_do_dia():
    agenda = central.Agenda()
    agenda.terminou("completa", True, MEIO_DIA)
    assert agenda.tarefa(MEIO_DIA + timedelta(minutes=9)) is None
    assert agenda.tarefa(MEIO_DIA + timedelta(minutes=11)) == "ao_vivo"
    agenda.terminou("ao_vivo", True, MEIO_DIA + timedelta(minutes=11))
    assert agenda.tarefa(MEIO_DIA + timedelta(minutes=20)) is None
    assert agenda.tarefa(MEIO_DIA + timedelta(hours=1)) == "completa"


def test_a_que_falhou_tenta_de_novo_em_20_minutos():
    agenda = central.Agenda()
    agenda.terminou("completa", False, MEIO_DIA)
    assert agenda.tarefa(MEIO_DIA + timedelta(minutes=19)) == "ao_vivo"
    assert agenda.tarefa(MEIO_DIA + timedelta(minutes=21)) == "completa"


def test_script_que_falha_deixa_o_motivo_no_log(tmp_path, monkeypatch):
    monkeypatch.setattr(opcoes, "BACK", tmp_path)
    monkeypatch.setattr(opcoes, "RAIZ", tmp_path)
    (tmp_path / "bom.py").write_text("print('fiz')", encoding="utf-8")
    (tmp_path / "ruim.py").write_text("raise SystemExit('chave')", encoding="utf-8")
    log = tmp_path / "log.txt"
    assert central.rodar_script("bom.py", log)
    assert log.read_text(encoding="utf-8").strip() == "fiz"
    assert not central.rodar_script("ruim.py", log)
    texto = log.read_text(encoding="utf-8")
    assert "chave" in texto and "EXECUÇÃO FALHOU (1)" in texto


def test_tarefa_que_estoura_nao_derruba_a_central(monkeypatch):
    parar = central.threading.Event()

    def quebra(_tarefa):
        parar.set()
        raise OSError("disco cheio")

    monkeypatch.setattr(central, "executar", quebra)
    agenda = central.Agenda()
    central.rodar_para_sempre(agenda, parar)
    assert agenda.proxima_completa > datetime.now(UTC)


def test_atualizacao_guarda_backup_e_passa_pelo_vigia(tmp_path, monkeypatch):
    monkeypatch.setattr(opcoes, "RAIZ", tmp_path)
    monkeypatch.setattr(opcoes, "BANCO", tmp_path / "historico.db")
    monkeypatch.setattr(opcoes, "PASTA_DADOS", tmp_path / "dados")
    monkeypatch.setattr(opcoes, "ARQUIVO_CALIBRACAO", tmp_path / "calibracao.json")
    (tmp_path / "dados").mkdir()
    (tmp_path / "dados" / "bilhetes.json").write_text("{}", encoding="utf-8")
    _banco(tmp_path / "historico.db", "2026-12-16")
    monkeypatch.setattr(central, "rodar_script", lambda *_a: True)
    monkeypatch.setattr(central, "rodar_script_com", lambda _args, saida:
                        saida.write_text("- 🔴 **algo**\n", encoding="utf-8"))
    assert central.executar("completa")
    (copia,) = (tmp_path / "backups").glob("*.zip")
    assert sorted(zipfile.ZipFile(copia).namelist()) == [
        "dados/bilhetes.json", "historico.db"]
    assert (tmp_path / "logs" / "bilhetes_antes.json").read_text() == "{}"
    assert central.executar("completa")                 # um backup por dia
    assert len(list((tmp_path / "backups").iterdir())) == 1
    assert central.executar("ao_vivo")


def test_backup_guarda_so_os_ultimos(tmp_path, monkeypatch):
    monkeypatch.setattr(central, "BACKUPS_GUARDADOS", 2)
    _banco(tmp_path / "h.db", "x")
    for dia in ("2026-12-01", "2026-12-02", "2026-12-03"):
        central.fazer_backup(tmp_path / "h.db", tmp_path, tmp_path / "b", dia)
    assert [p.name for p in sorted((tmp_path / "b").iterdir())] == [
        "banco-2026-12-02.zip", "banco-2026-12-03.zip"]


def test_historico_mais_novo_entra_e_o_de_antes_fica_guardado(tmp_path):
    ramo, raiz = tmp_path / "ramo", tmp_path / "raiz"
    ramo.mkdir()
    raiz.mkdir()
    _banco(ramo / "historico.db", "2026-12-16")
    _banco(raiz / "historico.db", "2026-10-12")
    assert trazer_historico.instalar(ramo, raiz)
    assert trazer_historico.mais_recente(raiz / "historico.db") == "2026-12-16"
    (guardado,) = (raiz / "backups").glob("*/historico.db")
    assert trazer_historico.mais_recente(guardado) == "2026-10-12"


def test_historico_daqui_mais_novo_nao_e_trocado(tmp_path):
    ramo, raiz = tmp_path / "ramo", tmp_path / "raiz"
    ramo.mkdir()
    raiz.mkdir()
    _banco(ramo / "historico.db", "2026-12-16")
    _banco(raiz / "historico.db", "2026-12-24")
    (ramo / "calibracao_ajustada.json").write_text("{}", encoding="utf-8")
    assert not trazer_historico.instalar(ramo, raiz)
    assert not (raiz / "backups").exists()
    # O que faltava aqui vem, mesmo com o banco no lugar.
    assert (raiz / "calibracao_ajustada.json").exists()


def test_vigia_que_estoura_nao_faz_repetir_a_atualizacao(tmp_path, monkeypatch):
    monkeypatch.setattr(opcoes, "RAIZ", tmp_path)
    monkeypatch.setattr(opcoes, "BANCO", tmp_path / "historico.db")
    monkeypatch.setattr(opcoes, "PASTA_DADOS", tmp_path / "dados")
    monkeypatch.setattr(central, "rodar_script", lambda *_a: True)

    def demora(*_a):
        raise central.subprocess.TimeoutExpired("vigia", 600)

    monkeypatch.setattr(central, "rodar_script_com", demora)
    assert central.executar("completa")


def test_o_ao_vivo_e_lido_sem_ninguem_na_tela_e_a_falha_nao_para(monkeypatch):
    parar, vezes = central.threading.Event(), []
    monkeypatch.setattr(central, "ENTRE_LEITURAS_SOZINHO", 0)

    def ler():
        vezes.append(1)
        if len(vezes) == 1:
            raise OSError("sem rede")
        parar.set()

    central.acompanhar_sozinho(ler, parar)
    assert len(vezes) == 2


def test_copia_que_estoura_nao_segura_a_atualizacao(tmp_path, monkeypatch):
    monkeypatch.setattr(opcoes, "RAIZ", tmp_path)
    monkeypatch.setattr(opcoes, "BANCO", tmp_path / "historico.db")
    monkeypatch.setattr(opcoes, "PASTA_DADOS", tmp_path / "dados")
    monkeypatch.setattr(central, "rodar_script", lambda *_a: True)
    monkeypatch.setattr(central, "_conferir_com_o_vigia", lambda _antes: None)

    def estoura(*_a):
        raise ValueError("nome estranho")

    monkeypatch.setattr(central.copias, "levar", estoura)
    assert central.executar("completa")
