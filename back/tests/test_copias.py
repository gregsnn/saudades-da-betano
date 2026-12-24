"""O backup fora da pasta: o outro disco e o repositorio privado (back/copias.py)."""

import json
import sqlite3
import subprocess
import time
import zipfile
from datetime import UTC, datetime

import pytest

import copias
from ferramentas.vigia_regras import ALERTA, AVISO, OK
from ferramentas.vigia_regras.pipeline import copias_do_backup


def _backup(raiz, dia, valor="x"):
    pasta = raiz / "backups"
    pasta.mkdir(parents=True, exist_ok=True)
    (raiz / "logs").mkdir(exist_ok=True)
    banco = raiz / "historico.db"
    banco.unlink(missing_ok=True)
    conn = sqlite3.connect(banco)
    conn.execute("CREATE TABLE t (v TEXT)")
    conn.execute("INSERT INTO t VALUES (?)", (valor,))
    conn.commit()
    conn.close()
    arquivo = pasta / f"banco-{dia}.zip"
    with zipfile.ZipFile(arquivo, "w") as pacote:
        pacote.write(banco, "historico.db")
    return arquivo


def _git(*argumentos, pasta):
    subprocess.run(["git", *argumentos], cwd=pasta, check=True, capture_output=True)


@pytest.fixture
def nuvem(tmp_path):
    """Um repositorio vazio nesta maquina, no lugar do do GitHub."""
    pasta = tmp_path / "nuvem.git"
    pasta.mkdir()
    _git("init", "-q", "--bare", pasta=pasta)
    return pasta


def _voltar(nuvem, ramo, destino):
    _git("clone", "-q", "-b", ramo, str(nuvem), str(destino), pasta=nuvem)
    (arquivo,) = destino.glob("*.zip")
    with zipfile.ZipFile(arquivo) as pacote:
        pacote.extractall(destino)
    conn = sqlite3.connect(destino / "historico.db")
    try:
        assert conn.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        return conn.execute("SELECT v FROM t").fetchone()[0]
    finally:
        conn.close()


def test_vai_e_volta_e_o_dia_da_semana_troca_o_de_antes(tmp_path, nuvem):
    # Duas quintas: o ramo e o mesmo, e fica so o commit da ultima.
    for dia, valor in (("2026-12-24", "velho"), ("2026-12-31", "novo")):
        assert copias.enviar(_backup(tmp_path / "raiz", dia, valor), str(nuvem), dia)
    assert _voltar(nuvem, "dia-4", tmp_path / "volta") == "novo"
    conta = subprocess.run(["git", "rev-list", "--count", "dia-4"], cwd=nuvem,
                           capture_output=True, text=True, check=True)
    assert conta.stdout.strip() == "1"


def test_envio_que_falha_nao_passa_por_feito(tmp_path):
    arquivo = _backup(tmp_path / "raiz", "2026-12-24")
    assert not copias.enviar(arquivo, str(tmp_path / "nao-existe.git"), "2026-12-24")


@pytest.mark.parametrize(("origem", "esperado"), [
    ("https://github.com/dono/projeto.git", "https://github.com/dono/projeto-backup.git"),
    ("https://github.com/dono/projeto", "https://github.com/dono/projeto-backup.git"),
    ("C:/uma/pasta", None)])
def test_o_repositorio_do_backup_fica_ao_lado_do_projeto(tmp_path, origem, esperado):
    _git("init", "-q", pasta=tmp_path)
    _git("remote", "add", "origin", origem, pasta=tmp_path)
    assert copias.endereco_do_backup(tmp_path) == esperado


@pytest.mark.parametrize(("codigo", "publico"), [
    (404, False), (200, True), (403, True)])
def test_na_duvida_o_repositorio_e_publico(monkeypatch, codigo, publico):
    class Resposta:
        status_code = codigo
    monkeypatch.setattr(copias.requests, "get", lambda *_a, **_k: Resposta)
    assert copias._publico("https://github.com/dono/p-backup.git") is publico


def test_sem_internet_tambem_e_publico(monkeypatch):
    def cair(*_a, **_k):
        raise copias.requests.ConnectionError
    monkeypatch.setattr(copias.requests, "get", cair)
    assert copias._publico("https://github.com/dono/p-backup.git")


def test_repositorio_publico_nao_recebe_nada(tmp_path, monkeypatch, nuvem):
    enviados = []
    monkeypatch.setattr(copias, "endereco_do_backup", lambda _raiz: str(nuvem))
    monkeypatch.setattr(copias, "enviar", lambda *a: enviados.append(a) or True)
    arquivo = _backup(tmp_path, "2026-12-24")
    monkeypatch.setattr(copias, "_publico", lambda _e: True)
    assert not copias._enviar_para_o_github(arquivo, tmp_path, "2026-12-24")
    assert not enviados
    monkeypatch.setattr(copias, "_publico", lambda _e: False)
    assert copias._enviar_para_o_github(arquivo, tmp_path, "2026-12-24")


def test_cada_dia_vai_uma_vez_e_o_que_falhou_tenta_de_novo(tmp_path, monkeypatch):
    _backup(tmp_path, "2026-12-24")
    tentativas = []

    def enviar(_arquivo, _raiz, dia):
        tentativas.append(dia)
        return len(tentativas) > 1

    monkeypatch.setattr(copias, "_enviar_para_o_github", enviar)
    outro = tmp_path / "outro"
    for _ in range(3):
        copias.levar(tmp_path, outro)
    assert len(tentativas) == 2
    assert [p.name for p in outro.iterdir()] == ["banco-2026-12-24.zip"]
    feitas = json.loads((tmp_path / "logs" / "copias.json").read_text())
    assert feitas == {"outro_disco": "2026-12-24", "github": "2026-12-24"}


def test_sem_o_outro_disco_segue_sem_ele(tmp_path, monkeypatch):
    monkeypatch.setattr(copias, "_enviar_para_o_github", lambda *_a: False)
    _backup(tmp_path, "2026-12-24")
    copias.levar(tmp_path, "")
    feitas = copias.ler_feitas(tmp_path / "logs" / "copias.json")
    assert feitas == {"outro_disco": copias.DESLIGADO}
    # Desligado de proposito nao vira aviso; o do GitHub, que falta, vira.
    agora = datetime(2026, 12, 24, 15, tzinfo=UTC)
    assert [a.nivel for a in copias_do_backup(feitas, agora)] == [AVISO]


def test_zip_com_outro_nome_nao_e_o_backup_do_dia(tmp_path, monkeypatch):
    levados = []
    monkeypatch.setattr(copias, "_enviar_para_o_github",
                        lambda arquivo, *_a: levados.append(arquivo.name) or True)
    _backup(tmp_path, "2026-12-24")
    _backup(tmp_path, "antes-da-migracao")
    copias.levar(tmp_path, "")
    assert levados == ["banco-2026-12-24.zip"]


def test_git_preso_na_rede_nao_prende_a_central(tmp_path, monkeypatch):
    # O alias deixa um neto vivo com a saida aberta, como o push travado.
    monkeypatch.setattr(copias, "TEMPO_DO_ENVIO", 1)
    antes = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        copias._git("-c", "alias.preso=!sleep 8", "preso", pasta=tmp_path)
    assert time.monotonic() - antes < 6


def test_o_outro_disco_guarda_so_as_ultimas(tmp_path, monkeypatch):
    monkeypatch.setattr(copias, "GUARDADAS", 2)
    outro = tmp_path / "outro"
    for dia in ("2026-12-01", "2026-12-02", "2026-12-03"):
        assert copias.copiar(_backup(tmp_path / "raiz", dia), outro)
    assert sorted(p.name for p in outro.iterdir()) == [
        "banco-2026-12-02.zip", "banco-2026-12-03.zip"]


def test_o_vigia_ve_as_copias():
    agora = datetime(2026, 12, 24, 15, tzinfo=UTC)
    niveis = [a.nivel for a in copias_do_backup(
        {"outro_disco": "2026-12-23"}, agora)]
    assert niveis == [OK, AVISO]
    velho = {"outro_disco": "2026-12-24", "github": "2026-12-20"}
    assert [a.nivel for a in copias_do_backup(velho, agora)] == [OK, ALERTA]
    assert copias_do_backup(None, agora) == []
