"""
O backup do dia fora da pasta do projeto: no outro disco e, fora do PC, num
repositorio privado do GitHub (o nome do projeto com "-backup"). A central
chama depois de cada backup; o que falhou tenta de novo na atualizacao seguinte.

So vai o .zip de backups/ (o banco e os dados das abas), nunca o .env nem o
resto da pasta. Um ramo por dia da semana, com um commit so: o GitHub guarda os
ultimos 7 dias e o repositorio nao cresce. Sem o repositorio, ou com ele
publico, nada e enviado.
"""

import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path

import requests

log = logging.getLogger(__name__)

TEMPO_DO_ENVIO = 5 * 60  # segundos
GUARDADAS = 30
# So os do dia: um .zip com outro nome na pasta nao e backup da central.
DO_DIA = "banco-[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9].zip"
DESLIGADO = "desligado"


def _git(*argumentos, pasta):
    """(deu certo, o que escreveu)."""
    # A saida vai para um arquivo, e nao por um cano: no Windows, o filho do git
    # que ficou preso na rede segura o cano, e a central esperaria para sempre.
    with tempfile.TemporaryFile() as saida:
        feito = subprocess.run(
            ["git", *argumentos], cwd=pasta, stdin=subprocess.DEVNULL, stdout=saida,
            stderr=subprocess.STDOUT, timeout=TEMPO_DO_ENVIO, check=False,
            # Sem janela pedindo senha: a central roda sozinha.
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"})
        saida.seek(0)
        return feito.returncode == 0, saida.read().decode("utf-8", "replace").strip()


def copiar(arquivo, destino):
    """Copia o backup para `destino`; falso se o disco nao esta la."""
    destino = Path(destino)
    if not Path(destino.anchor).exists():
        return False
    destino.mkdir(parents=True, exist_ok=True)
    parcial = destino / f"{arquivo.name}.parcial"
    shutil.copyfile(arquivo, parcial)
    parcial.replace(destino / arquivo.name)
    for velho in sorted(destino.glob(DO_DIA))[:-GUARDADAS]:
        velho.unlink()
    return True


def endereco_do_backup(raiz):
    """O repositorio "-backup" ao lado do do projeto, ou None fora do GitHub."""
    _, origem = _git("remote", "get-url", "origin", pasta=raiz)
    achado = re.fullmatch(r"https://github\.com/([\w.-]+/[\w.-]+?)(\.git)?/?", origem)
    return f"https://github.com/{achado[1]}-backup.git" if achado else None


def _publico(endereco):
    """Se qualquer um ve o repositorio. Na duvida, sim: nada e enviado."""
    nome = endereco.removeprefix("https://github.com/").removesuffix(".git")
    try:
        resposta = requests.get(f"https://api.github.com/repos/{nome}", timeout=20)
    except requests.RequestException:
        return True
    return resposta.status_code != 404


def enviar(arquivo, endereco, dia):
    """Poe o backup no ramo do dia da semana. Diz se chegou la."""
    ramo = f"dia-{date.fromisoformat(dia).isoweekday()}"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as pasta:
        shutil.copyfile(arquivo, Path(pasta) / arquivo.name)
        for passo in (
            ["init", "-q", "-b", ramo],
            ["add", arquivo.name],
            ["-c", "user.name=Futebol Gols", "-c", "user.email=backup@localhost",
             "-c", "commit.gpgsign=false", "commit", "-q", "-m", f"Backup de {dia}"],
            ["push", "-q", "--force", endereco, f"HEAD:refs/heads/{ramo}"],
        ):
            certo, texto = _git(*passo, pasta=pasta)
            if not certo:
                log.warning(f"  o backup não foi para o GitHub: {texto[-300:]}")
                return False
    return True


def _enviar_para_o_github(arquivo, raiz, dia):
    endereco = endereco_do_backup(raiz)
    # Sem o repositorio criado ainda, nem tenta: o vigia avisa.
    if not endereco or not _git("ls-remote", endereco, pasta=raiz)[0]:
        return False
    if _publico(endereco):
        log.warning("  o repositório do backup está público (ou não deu para "
                    "conferir): nada foi enviado")
        return False
    return enviar(arquivo, endereco, dia)


def ler_feitas(arquivo):
    """{lugar: o dia do ultimo backup que chegou la}."""
    try:
        return json.loads(Path(arquivo).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def levar(raiz, outro_disco):
    """Leva o backup mais novo aonde ele ainda nao chegou."""
    arquivos = sorted((Path(raiz) / "backups").glob(DO_DIA))
    if not arquivos:
        return
    arquivo = arquivos[-1]
    dia = arquivo.stem.removeprefix("banco-")
    guardado = Path(raiz) / "logs" / "copias.json"
    feitas = ler_feitas(guardado)
    lugares = {"github": lambda: _enviar_para_o_github(arquivo, raiz, dia)}
    if outro_disco:
        lugares["outro_disco"] = lambda: copiar(arquivo, outro_disco)
    else:
        feitas["outro_disco"] = DESLIGADO
    for lugar, fazer in lugares.items():
        if feitas.get(lugar) == dia:
            continue
        try:
            if fazer():
                feitas[lugar] = dia
                log.info(f"  backup de {dia} guardado também em: {lugar}")
        except (OSError, subprocess.SubprocessError):
            log.exception(f"  o backup não foi para {lugar}")
    guardado.write_text(json.dumps(feitas), encoding="utf-8")
