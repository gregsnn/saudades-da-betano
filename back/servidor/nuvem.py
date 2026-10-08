"""
Os dados do painel direto do ramo `dados` do GitHub: com GITHUB_TOKEN
definido (no Render), o servidor confere o ramo a cada poucos
minutos e, quando o commit muda (o pipeline roda de 3 em 3 horas), baixa o
ramo inteiro e passa a ler dele.

O token e so de leitura, do conteudo deste repositorio (fine-grained token,
"Contents: Read-only"), e mora na variavel de ambiente do servico - nunca
no codigo.

Cada versao baixada vai para uma pasta nova, e as opcoes passam a apontar
para ela de uma vez: quem estiver lendo o banco velho no meio da troca
termina de ler o velho.
"""

import io
import logging
import os
import shutil
import tarfile
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

import requests

from nucleo import opcoes

log = logging.getLogger(__name__)

REPOSITORIO = os.getenv("GITHUB_REPO", "gregsnn/saudades-da-betano")
RAMO = "dados"
CONFERIR_A_CADA = 300  # segundos

_trava = threading.Lock()

# O que o servidor quer fazer logo depois de apontar para dados novos, na
# thread da conferencia (nunca no pedido de alguem): montar a lista de jogos
# e comprimir os arquivos, para o primeiro visitante nao pagar a conta
# (08/10/2026: com 2.150 jogos, o /api/jogos a frio leva ~0,6 s aqui e
# bem mais no Render, e os outros pedidos esperam na fila atras dele).
DEPOIS_DE_BAIXAR: list = []
_estado: dict[str, Any] = {
    "commit": None, "conferido": 0.0, "pasta": None, "erro": None,
}


def ativo():
    return bool(os.getenv("GITHUB_TOKEN"))


def _pedir(caminho, **extra):
    resposta = requests.get(
        f"https://api.github.com/repos/{REPOSITORIO}/{caminho}",
        headers={
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        timeout=60,
        **extra,
    )
    if resposta.status_code >= 400:
        # O motivo que o GitHub da ("Resource not accessible by personal
        # access token"...) diz o que falta no token; o codigo sozinho nao.
        try:
            motivo = resposta.json().get("message", "")
        except ValueError:
            motivo = ""
        raise requests.HTTPError(
            f"GitHub respondeu {resposta.status_code} em {caminho}: {motivo}",
            response=resposta,
        )
    return resposta


def _apontar_para(pasta):
    """As opcoes que o servidor le passam a ser as desta pasta."""
    opcoes.PASTA_DADOS = pasta / "dados"
    opcoes.BANCO = pasta / "historico.db"


def _baixar(commit):
    base = Path(tempfile.gettempdir()) / "futebol-gols"
    base.mkdir(exist_ok=True)
    pasta = base / commit[:12]
    if not pasta.exists():
        pacote = _pedir(f"tarball/{commit}").content
        temporaria = Path(tempfile.mkdtemp(dir=base))
        with tarfile.open(fileobj=io.BytesIO(pacote)) as tar:
            tar.extractall(temporaria, filter="data")
        # O tarball do GitHub tem uma pasta raiz (dono-repo-commit/).
        (raiz,) = [p for p in temporaria.iterdir() if p.is_dir()]
        raiz.rename(pasta)
        shutil.rmtree(temporaria, ignore_errors=True)
    # Fica a atual e a anterior (alguem pode estar no meio de uma leitura).
    antigas = sorted(
        (p for p in base.iterdir() if p.is_dir() and p != pasta),
        key=lambda p: p.stat().st_mtime,
    )
    for velha in antigas[:-1]:
        shutil.rmtree(velha, ignore_errors=True)
    return pasta


def sincronizar(agora=None):
    """
    Confere o ramo dados (no maximo a cada CONFERIR_A_CADA segundos) e, se
    mudou, baixa e aponta as opcoes para a versao nova. Sem GITHUB_TOKEN,
    nao faz nada: o servidor le a pasta do projeto, como no PC.
    """
    if not ativo():
        return
    agora = agora or time.time()
    with _trava:
        if agora - _estado["conferido"] < CONFERIR_A_CADA and _estado["pasta"]:
            return
        _estado["conferido"] = agora
        try:
            commit = _pedir(f"commits/{RAMO}").json()["sha"]
            if commit != _estado["commit"]:
                pasta = _baixar(commit)
                _apontar_para(pasta)
                _estado.update(commit=commit, pasta=pasta)
            _estado["erro"] = None
        except (requests.RequestException, KeyError, ValueError, OSError) as erro:
            # Fica com a versao que ja tinha; na proxima conferida tenta de novo.
            _estado["erro"] = str(erro)
            log.warning(f"  (dados do GitHub: {erro})")


_em_andamento = threading.Event()


def sincronizar_sem_esperar():
    """
    O que o servidor chama a cada pedido. Antes de ter qualquer versao
    (servidor acabou de subir), sincroniza ali mesmo - sem dados nao ha o
    que mostrar. Depois, confere numa thread a parte: ate 28/09/2026 o
    pedido de quem estava navegando esperava a pergunta ao GitHub (a cada 5
    minutos) e, quando havia dado novo, o download do ramo inteiro - e os
    outros pedidos na fila atras dele. Quem pede agora recebe a versao que
    ja esta aqui; a nova vale a partir do pedido seguinte.
    """
    if not ativo():
        return
    if not _estado["pasta"]:
        sincronizar()
        return
    if (time.time() - _estado["conferido"] < CONFERIR_A_CADA
            or _em_andamento.is_set()):
        return
    _em_andamento.set()

    def conferir():
        try:
            antes = _estado["commit"]
            sincronizar()
            if _estado["commit"] != antes:
                _aquecer()
        finally:
            _em_andamento.clear()

    threading.Thread(target=conferir, name="sincronizar-dados", daemon=True).start()


def _aquecer():
    for tarefa in DEPOIS_DE_BAIXAR:
        try:
            tarefa()
        except Exception as erro:  # aquecer e favor: falhar nao derruba nada
            log.warning(f"  (sem aquecer os dados novos: {erro})")


def situacao():
    return {
        "github": ativo(),
        "commit": (_estado["commit"] or "")[:7] or None,
        "erro": _estado["erro"],
    }
