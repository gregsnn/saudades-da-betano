r"""
Traz para o PC o resultado da última execução no GitHub Actions.

Com o pipeline rodando lá (.github/workflows/atualizar.yml), o estado mora
no ramo `dados` do repositório. Este programa copia de lá para a pasta do
projeto:

    jogos.html         o painel
    dados/*.json       os dados do painel, um arquivo por aba (o servidor)
    historico.db       o banco (o monitor ao vivo lê as previsões dele)
    log_atualizar.txt  o log da execução, com o balanço da rodada -
                       acrescentado no fim, uma vez por execução, porque o
                       arquivo do PC guarda o histórico de todas

e os detalhes de jogo do FotMob, para uma execução local (ou o backfill)
não baixar de novo o que o GitHub já tem.

Não roda o pipeline e não envia nada: só lê do GitHub.

Rodar:
    .venv\Scripts\python.exe ferramentas\baixar_do_github.py
"""

import io
import subprocess
import sys
import tarfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RAMO = "origin/dados"
ARQUIVOS = ("jogos.html", "historico.db")

# O GitHub roda de 3 em 3 horas; passou disto, duas execuções seguidas
# falharam (ou o horário foi desligado) e o painel no PC está parado. O
# GitHub manda e-mail quando falha, mas e-mail se perde - aqui fica no log
# do PC também.
HORAS_ATE_FICAR_VELHO = 7
LOG = RAIZ / "log_atualizar.txt"


def _git(*argumentos):
    return subprocess.run(
        ["git", *argumentos], cwd=RAIZ, capture_output=True, check=True
    ).stdout


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _git("fetch", "-q", "origin", "dados")
    quando = _git("log", "-1", "--format=%s", RAMO).decode("utf-8").strip()
    print(f"Ramo dados: {quando}")
    idade = (time.time() - int(_git("log", "-1", "--format=%ct", RAMO))) / 3600
    if idade > HORAS_ATE_FICAR_VELHO:
        print(
            f"  [AVISO] a última execução no GitHub tem {idade:.0f} horas: "
            "alguma falhou. Veja a aba Actions do repositório."
        )

    presentes = set(_git("ls-tree", "--name-only", RAMO).decode().split())
    for nome in ARQUIVOS:
        if nome in presentes:
            conteudo = _git("show", f"{RAMO}:{nome}")
            (RAIZ / nome).write_bytes(conteudo)
            print(f"  {nome}: {len(conteudo) / 1e6:.1f} MB")

    # Os JSON do servidor (dados/ no ramo), um arquivo por aba.
    json_do_painel = sorted(
        _git("ls-tree", "-r", "--name-only", RAMO, "dados/").decode().split()
    )
    for nome in json_do_painel:
        destino = RAIZ / nome
        destino.parent.mkdir(exist_ok=True)
        destino.write_bytes(_git("show", f"{RAMO}:{nome}"))
    if json_do_painel:
        print(f"  dados/: {len(json_do_painel)} arquivos")

    cabecalho = f"=== GitHub Actions: {quando} ==="
    ja_tem = LOG.exists() and cabecalho in LOG.read_text(
        encoding="utf-8", errors="replace"
    )
    if "log_atualizar.txt" in presentes and not ja_tem:
        texto = _git("show", f"{RAMO}:log_atualizar.txt").decode("utf-8", "replace")
        with LOG.open("a", encoding="utf-8") as log:
            log.write(f"\n{cabecalho}\n{texto}\n")
        print("  log_atualizar.txt: execução acrescentada no fim")

    if "detalhes_fotmob.tar.gz" in presentes:
        destino = RAIZ / "cache_fotmob"
        compactado = io.BytesIO(_git("show", f"{RAMO}:detalhes_fotmob.tar.gz"))
        with tarfile.open(fileobj=compactado) as pacote:
            novos = [
                membro for membro in pacote.getmembers()
                if membro.isfile() and not (destino / membro.name).exists()
            ]
            pacote.extractall(destino, members=novos, filter="data")
        print(f"  detalhes do FotMob: {len(novos)} jogos novos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
