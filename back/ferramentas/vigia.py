"""
O vigia: confere o que deveria ter acontecido e nao aconteceu (o pipeline
que nao rodou, os bilhetes do dia que nao sairam, o jogo sem placar) e o
que nao deveria e aconteceu (a execucao que falhou, o jogo em bilhetes
demais, o bilhete de antes montado depois do apito). Roda no GitHub
(.github/workflows/vigia.yml) depois de cada execucao e de hora em hora -
a de hora em hora e a que pega o pipeline que nem comecou.

Cada regra devolve Achados: "alerta" (algo quebrado: abre uma issue, que
chega por e-mail), "aviso" (vale olhar, so no relatorio) ou "ok". O
relatorio sai em markdown no resumo da execucao; com alerta, a issue
"Vigia: ..." abre, muda quando os alertas mudam e fecha sozinha quando
tudo volta ao normal.

So biblioteca padrao, de proposito: roda sem instalar nada, em segundos, e
continua de pe quando o que quebrou foi justamente a instalacao.

    python back/ferramentas/vigia.py <pasta do ramo dados> [--github]

As regras moram em ferramentas/vigia_regras/ (pipeline, jogos, bilhetes, banco);
aqui ficam o conjunto, o relatorio e o GitHub.
"""

import hashlib
import json
import os
import sqlite3
import sys
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

# Rodado como script (python back/ferramentas/vigia.py), so ferramentas/ esta
# no caminho: acrescenta back/ para achar o pacote das regras.
_BACK = str(Path(__file__).resolve().parents[1])
if _BACK not in sys.path:
    sys.path.insert(0, _BACK)

from ferramentas.vigia_regras import (  # noqa: E402
    ALERTA,
    AVISO,
    OK,
    Achado,
    agora_em_brasilia,
)
from ferramentas.vigia_regras.banco import saude_do_banco  # noqa: E402
from ferramentas.vigia_regras.bilhetes import (  # noqa: E402
    bilhetes_coerentes,
    bilhetes_do_dia,
    decididos_que_mudaram,
    limites_dos_bilhetes,
    vereditos,
)
from ferramentas.vigia_regras.consistencia import (  # noqa: E402
    validacao_cruzada,
)
from ferramentas.vigia_regras.fontes import REGRAS_DAS_FONTES  # noqa: E402
from ferramentas.vigia_regras.jogos import (  # noqa: E402
    jogos_sem_placar,
    mercados_parados,
)
from ferramentas.vigia_regras.omissao import (  # noqa: E402
    copas_sem_liga,
    jogos_ausentes,
    jogos_do_fotmob,
    jogos_duplicados,
    liga_muda,
    planilha_parada,
    ultima_data_da_planilha,
)
from ferramentas.vigia_regras.pipeline import (  # noqa: E402
    backup_do_dia,
    execucoes,
    log_da_execucao,
    pipeline_em_dia,
)


def _ler_json(caminho):
    try:
        return json.loads(Path(caminho).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def conferir(pasta, agora=None, runs=None, tem_backup=None, antes=None,
             fotmob=None, planilha=None):
    """
    Todas as regras sobre a pasta do ramo dados. runs: {"Atualizar": [...],
    "Ao vivo": [...]} da API do GitHub (None fora do GitHub). antes: o
    bilhetes.json do comeco da execucao, para ver se algum decidido mudou.
    fotmob: os jogos de amanha do FotMob (omissao.jogos_do_fotmob), o texto do
    erro se nao deu para buscar, ou None para nao comparar (testes, ensaio).
    planilha: a data da ultima linha da planilha da football-data.co.uk, o texto
    do erro, ou None.
    """
    agora = agora or datetime.now(UTC)
    pasta = Path(pasta)
    achados = pipeline_em_dia(_ler_json(pasta / "dados" / "meta.json"), agora)
    for nome, lista in (runs or {}).items():
        achados += execucoes(lista, nome, agora)
    achados += backup_do_dia(tem_backup, agora)
    try:
        texto = (pasta / "log_atualizar.txt").read_text(encoding="utf-8")
    except OSError:
        texto = None
    achados += log_da_execucao(texto)
    bilhetes_json = _ler_json(pasta / "dados" / "bilhetes.json")
    achados += vereditos(bilhetes_json)
    achados += decididos_que_mudaram(antes, bilhetes_json)
    banco = pasta / "historico.db"
    if not banco.exists():
        return achados + [Achado(ALERTA, "banco", "Sem historico.db no ramo dados")]
    conn = sqlite3.connect(f"file:{banco.as_posix()}?mode=ro", uri=True)
    try:
        achados += saude_do_banco(conn, banco)
        for regra in (bilhetes_do_dia, jogos_sem_placar, mercados_parados,
                      limites_dos_bilhetes, liga_muda, copas_sem_liga,
                      jogos_duplicados, validacao_cruzada, *REGRAS_DAS_FONTES):
            try:
                achados += regra(conn, agora)
            except sqlite3.OperationalError as erro:
                # Banco antes da migracao das tabelas que a regra le.
                achados.append(Achado(AVISO, regra.__name__,
                                      f"Não deu para conferir {regra.__name__}",
                                      [str(erro)]))
        if fotmob is not None:
            achados += jogos_ausentes(conn, fotmob)
        if planilha is not None:
            achados += planilha_parada(conn, agora, planilha)
        try:
            achados += bilhetes_coerentes(bilhetes_json, conn, agora)
        except sqlite3.OperationalError as erro:
            achados.append(Achado(AVISO, "bilhetes_coerentes",
                                  "Não deu para conferir bilhetes_coerentes",
                                  [str(erro)]))
    finally:
        conn.close()
    return achados


ICONE = {ALERTA: "🔴", AVISO: "🟡", OK: "🟢"}


def relatorio(achados, agora):
    local = agora_em_brasilia(agora).strftime("%d/%m/%Y %H:%M")
    alertas = [a for a in achados if a.nivel == ALERTA]
    avisos = [a for a in achados if a.nivel == AVISO]
    oks = [a for a in achados if a.nivel == OK]
    if alertas:
        topo = f"🔴 {len(alertas)} alerta(s)"
    elif avisos:
        topo = f"🟡 Tudo funcionando, {len(avisos)} aviso(s) para olhar"
    else:
        topo = "🟢 Tudo em ordem"
    linhas = [f"# Vigia - {topo}", "", f"Conferido em {local} (Brasília).", ""]
    for titulo, grupo in (("Alertas", alertas), ("Avisos", avisos)):
        if not grupo:
            continue
        linhas += [f"## {titulo}", ""]
        for a in grupo:
            linhas.append(f"- {ICONE[a.nivel]} **{a.titulo}**")
            linhas += [f"  - {d}" for d in a.detalhes]
        linhas.append("")
    if oks:
        linhas += ["## Em ordem", ""] + [f"- 🟢 {a.titulo}" for a in oks] + [""]
    return "\n".join(linhas)


def impressao_digital(achados):
    """Muda quando muda o conjunto de alertas: e quando a issue e atualizada."""
    chave = "|".join(sorted(f"{a.regra}:{a.titulo}" for a in achados
                            if a.nivel == ALERTA))
    return hashlib.sha1(chave.encode("utf-8"), usedforsecurity=False).hexdigest()[:12]


# --------------------------------------------------------------------------
# O GitHub: as execucoes, o backup e a issue
# --------------------------------------------------------------------------

TITULO_DA_ISSUE = "Vigia: algo fora do lugar no pipeline"


class GitHub:
    def __init__(self, repositorio, token):
        self.base = f"https://api.github.com/repos/{repositorio}"
        self.token = token

    def pedir(self, metodo, caminho, corpo=None):
        pedido = urllib.request.Request(
            self.base + caminho, method=metodo,
            data=json.dumps(corpo).encode("utf-8") if corpo is not None else None,
            headers={"Authorization": f"Bearer {self.token}",
                     "Accept": "application/vnd.github+json",
                     "X-GitHub-Api-Version": "2022-11-28"})
        with urllib.request.urlopen(pedido, timeout=30) as resposta:
            return json.loads(resposta.read() or b"null")

    def execucoes(self, arquivo):
        return self.pedir("GET", f"/actions/workflows/{arquivo}/runs?per_page=30")[
            "workflow_runs"]

    def tem_artefato(self, nome):
        return self.pedir("GET", f"/actions/artifacts?name={nome}")["total_count"] > 0

    def issue_aberta(self):
        for issue in self.pedir("GET", "/issues?state=open&per_page=50"):
            if issue["title"] == TITULO_DA_ISSUE and "pull_request" not in issue:
                return issue
        return None

    def cuidar_da_issue(self, achados, texto, dono):
        aberta = self.issue_aberta()
        alertas = [a for a in achados if a.nivel == ALERTA]
        digital = impressao_digital(achados)
        marca = f"<!-- vigia:{digital} -->"
        if alertas:
            corpo = f"{marca}\n@{dono}\n\n{texto}"
            if aberta is None:
                self.pedir("POST", "/issues", {"title": TITULO_DA_ISSUE, "body": corpo})
                return "issue aberta"
            if marca not in (aberta.get("body") or ""):
                self.pedir("PATCH", f"/issues/{aberta['number']}", {"body": corpo})
                self.pedir("POST", f"/issues/{aberta['number']}/comments",
                           {"body": "Os alertas mudaram:\n\n" + texto})
                return "issue atualizada"
            return "issue já aberta, alertas iguais"
        if aberta is not None:
            self.pedir("POST", f"/issues/{aberta['number']}/comments",
                       {"body": "🟢 Tudo normal de novo.\n\n" + texto})
            self.pedir("PATCH", f"/issues/{aberta['number']}", {"state": "closed"})
            return "issue fechada"
        return "sem issue"


def _jogos_de_amanha_no_fotmob(agora, buscar=None):
    """Os jogos de amanha e depois no FotMob, ou o texto do que falhou."""
    try:
        return jogos_do_fotmob(agora, buscar)
    except (OSError, ValueError, KeyError) as erro:
        return f"{type(erro).__name__}: {erro}"


def _ultima_linha_da_planilha(agora, buscar=None):
    """A data da ultima linha da planilha, ou o texto do que falhou."""
    try:
        return ultima_data_da_planilha(agora, buscar)
    except (OSError, ValueError) as erro:
        return f"{type(erro).__name__}: {erro}"


def main(argv):
    pasta = argv[1] if len(argv) > 1 else "."
    agora = datetime.now(UTC)
    github = None
    if "--github" in argv:
        github = GitHub(os.environ["GITHUB_REPOSITORY"], os.environ["GH_TOKEN"])
    runs = tem_backup = None
    if github:
        runs = {}
        for nome, arquivo in (("Atualizar", "atualizar.yml"),
                              ("Ao vivo", "ao_vivo.yml")):
            try:
                runs[nome] = github.execucoes(arquivo)
            except OSError as erro:
                print(f"[AVISO] execuções do {nome} fora: {erro}")
        try:
            dia = agora_em_brasilia(agora).date().isoformat()
            tem_backup = github.tem_artefato(f"banco-{dia}")
        except OSError as erro:
            print(f"[AVISO] artefatos fora: {erro}")
    fotmob = _jogos_de_amanha_no_fotmob(agora) if github else None
    planilha = _ultima_linha_da_planilha(agora) if github else None
    antes = None
    if "--antes" in argv:
        antes = _ler_json(argv[argv.index("--antes") + 1])
    achados = conferir(pasta, agora, runs, tem_backup, antes, fotmob, planilha)
    texto = relatorio(achados, agora)
    print(texto)
    resumo = os.environ.get("GITHUB_STEP_SUMMARY")
    if resumo:
        with open(resumo, "a", encoding="utf-8") as arquivo:
            arquivo.write(texto + "\n")
    if github:
        print(github.cuidar_da_issue(achados, texto, os.environ.get("DONO", "")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
