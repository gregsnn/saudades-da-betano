"""
O vigia: confere o que deveria ter acontecido e nao aconteceu (o pipeline
que nao rodou, os bilhetes do dia que nao sairam, o jogo sem placar) e o
que nao deveria e aconteceu (a execucao que falhou, o jogo em bilhetes
demais, o bilhete de antes montado depois do apito). A central
(back/central.py) roda depois de cada atualizacao e guarda em logs/vigia.md.

Cada regra devolve Achados: "alerta" (algo quebrado: a central mostra no
terminal), "aviso" (vale olhar, so no relatorio) ou "ok".

So biblioteca padrao, de proposito: roda sem instalar nada, em segundos, e
continua de pe quando o que quebrou foi justamente a instalacao.

    python back/ferramentas/vigia.py <pasta com historico.db e dados/> [--fontes]

As regras moram em ferramentas/vigia_regras/ (pipeline, jogos, bilhetes, banco);
aqui ficam o conjunto e o relatorio.
"""

import json
import sqlite3
import sys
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
    odds_finais_faltando,
)
from ferramentas.vigia_regras.omissao import (  # noqa: E402
    jogos_ausentes,
    jogos_da_bsd,
    jogos_duplicados,
    liga_muda,
    planilha_parada,
    ultima_data_da_planilha,
)
from ferramentas.vigia_regras.pipeline import (  # noqa: E402
    backup_do_dia,
    copias_do_backup,
    log_da_execucao,
    pipeline_em_dia,
)


def _ler_json(caminho):
    try:
        return json.loads(Path(caminho).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def conferir(pasta, agora=None, tem_backup=None, antes=None,
             bsd=None, planilha=None, copias=None):
    """
    Todas as regras sobre a pasta com o banco e os dados das abas. antes: o
    bilhetes.json do comeco da execucao, para ver se algum decidido mudou.
    bsd: os jogos de amanha da BSD (omissao.jogos_da_bsd), o texto do
    erro se nao deu para buscar, ou None para nao comparar (testes, ensaio).
    planilha: a data da ultima linha da planilha da football-data.co.uk, o texto
    do erro, ou None.
    copias: ate que dia o backup saiu da pasta (logs/copias.json), ou None.
    """
    agora = agora or datetime.now(UTC)
    pasta = Path(pasta)
    achados = pipeline_em_dia(_ler_json(pasta / "dados" / "meta.json"), agora)
    achados += backup_do_dia(tem_backup, agora)
    achados += copias_do_backup(copias, agora)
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
        return achados + [Achado(ALERTA, "banco", "Sem historico.db")]
    conn = sqlite3.connect(f"file:{banco.as_posix()}?mode=ro", uri=True)
    try:
        achados += saude_do_banco(conn, banco)
        for regra in (bilhetes_do_dia, jogos_sem_placar, mercados_parados,
                      odds_finais_faltando, limites_dos_bilhetes, liga_muda,
                      jogos_duplicados, validacao_cruzada, *REGRAS_DAS_FONTES):
            try:
                achados += regra(conn, agora)
            except sqlite3.OperationalError as erro:
                # Banco antes da migracao das tabelas que a regra le.
                achados.append(Achado(AVISO, regra.__name__,
                                      f"Não deu para conferir {regra.__name__}",
                                      [str(erro)]))
        if bsd is not None:
            achados += jogos_ausentes(conn, bsd)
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


def _jogos_de_amanha_na_bsd(agora, buscar=None):
    """Os jogos de amanha e depois na BSD, ou o texto do que falhou."""
    try:
        return jogos_da_bsd(agora, buscar)
    except (OSError, ValueError, KeyError, TypeError) as erro:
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
    # As duas comparacoes que pedem internet.
    com_fontes = "--fontes" in argv
    bsd = _jogos_de_amanha_na_bsd(agora) if com_fontes else None
    planilha = _ultima_linha_da_planilha(agora) if com_fontes else None
    dia = agora_em_brasilia(agora).date().isoformat()
    tem_backup = (Path(pasta) / "backups" / f"banco-{dia}.zip").exists()
    antes = None
    if "--antes" in argv:
        antes = _ler_json(argv[argv.index("--antes") + 1])
    copias = _ler_json(Path(pasta) / "logs" / "copias.json") or {}
    achados = conferir(pasta, agora, tem_backup, antes, bsd, planilha, copias)
    texto = relatorio(achados, agora)
    print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
