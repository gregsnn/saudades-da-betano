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
"""

import hashlib
import importlib.util
import json
import os
import re
import sqlite3
import sys
import urllib.request
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

# Brasilia e UTC-3 o ano todo (sem horario de verao desde 2019).
BRASILIA = timedelta(hours=-3)

# Os limites que o gerador de bilhetes promete (modelo/bilhetes_automaticos;
# um teste confere que sao os mesmos).
MAXIMO_POR_JOGO = 4
MAXIMO_AO_VIVO = 80
HORA_DE_MONTAR = 6

# O pipeline roda de 2 em 2 horas (cron-job.org): 2h50 sem rodar ja e uma
# execucao perdida, com folga para uma lenta.
PIPELINE_ATRASADO = timedelta(hours=2, minutes=50)
# Os bilhetes do dia saem as 6h; ate as 7h, e a primeira execucao chegando.
BILHETES_ATE = 7
# O backup sai na primeira execucao do dia; ate as 10h da tempo de uma falha
# e uma nova tentativa.
BACKUP_ATE = 10
# Jogo sem placar 26 horas depois do inicio: a fonte nao mandou (ou foi
# adiado). Uns poucos sao normais; muitos, a fonte parou.
SEM_PLACAR_DEPOIS = timedelta(hours=26)
SEM_PLACAR_ALERTA = 10
# Mercado sem conferir 3 dias depois de um jogo com placar: o FotMob nao
# mandou os numeros (cartao, escanteio...).
MERCADO_PARADO_DEPOIS = timedelta(days=3)
# Execucao que passa disto esta lenta (a normal leva 2 a 8 minutos).
MINUTOS_LENTA = 20
# O arquivo que sobe para o GitHub a cada 2 horas, e o GitHub recusa
# arquivo de mais de 100 MB: ai o pipeline para de gravar. Aviso aos 40 (hora
# de medir o que engorda e compactar), alerta aos 80 (hora de tirar o banco
# do Git). Em 07/10/2026 eram 10,7 MB, crescendo ~0,6 MB por dia.
BANCO_GRANDE_MB = 40
BANCO_NO_LIMITE_MB = 80

ALERTA, AVISO, OK = "alerta", "aviso", "ok"


@dataclass
class Achado:
    nivel: str
    regra: str
    titulo: str
    detalhes: list = field(default_factory=list)


def _agora_em_brasilia(agora):
    return agora.astimezone(UTC).replace(tzinfo=None) + BRASILIA


def _data(texto):
    """ISO com Z, com fuso ou sem (UTC), -> datetime com fuso."""
    quando = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    return quando if quando.tzinfo else quando.replace(tzinfo=UTC)


def _horas(delta):
    horas = delta.total_seconds() / 3600
    return f"{horas:.1f}h" if horas < 48 else f"{horas / 24:.1f} dias"


# --------------------------------------------------------------------------
# As regras. Cada uma recebe o que precisa e devolve uma lista de Achados.
# --------------------------------------------------------------------------


def pipeline_em_dia(meta, agora):
    if not meta or not meta.get("atualizado_em"):
        return [Achado(ALERTA, "pipeline", "Sem dados/meta.json no ramo dados")]
    idade = agora - _data(meta["atualizado_em"])
    if idade > PIPELINE_ATRASADO:
        return [Achado(ALERTA, "pipeline",
                       f"O pipeline não roda há {_horas(idade)}",
                       [f"Última execução: {meta['atualizado_em']}. Ele roda de 2 em "
                        "2 horas pelo cron-job.org: veja se o cron-job.org está de pé "
                        "e a aba Actions -> Atualizar."])]
    return [Achado(OK, "pipeline", f"Pipeline rodou há {_horas(idade)}")]


def execucoes(runs, nome, agora):
    """runs: as execucoes do workflow (a API do GitHub), mais novas primeiro."""
    if runs is None:
        return []
    feitas = [r for r in runs if r.get("status") == "completed"
              and agora - _data(r["created_at"]) <= timedelta(hours=24)]
    falhas = [r for r in feitas if r.get("conclusion") == "failure"]
    if feitas and feitas[0].get("conclusion") == "failure":
        return [Achado(ALERTA, f"falha-{nome}", f"A última execução do {nome} falhou",
                       [f"{feitas[0]['created_at']}: {feitas[0].get('html_url', '')}"])]
    if falhas:
        return [Achado(AVISO, f"falha-{nome}",
                       f"{len(falhas)} de {len(feitas)} execuções do {nome} falharam "
                       "nas últimas 24h (a última deu certo)",
                       [f"{r['created_at']}: {r.get('html_url', '')}"
                        for r in falhas[:5]])]
    return [Achado(OK, f"falha-{nome}",
                   f"{nome}: {len(feitas)} execuções nas últimas 24h, nenhuma falhou")]


def bilhetes_do_dia(conn, agora):
    local = _agora_em_brasilia(agora)
    if local.hour < BILHETES_ATE:
        return []
    dia = local.date().isoformat()
    inicio = (datetime.fromisoformat(dia) - BRASILIA).isoformat()
    fim = (datetime.fromisoformat(dia) + timedelta(days=1) - BRASILIA).isoformat()
    jogos = conn.execute(
        "SELECT COUNT(*) FROM previsoes WHERE substr(data_jogo, 1, 19) >= ? "
        "AND substr(data_jogo, 1, 19) < ?", (inicio[:19], fim[:19])).fetchone()[0]
    feitos = conn.execute("SELECT COUNT(*) FROM bilhetes WHERE dia = ? AND tipo != "
                          "'ao_vivo'", (dia,)).fetchone()[0]
    if feitos:
        return [Achado(OK, "bilhetes-do-dia",
                       f"{feitos} bilhetes de antes do jogo hoje")]
    if jogos < 3:
        return [Achado(OK, "bilhetes-do-dia",
                       f"Sem bilhetes hoje, e só {jogos} jogo(s) previsto(s): normal")]
    return [Achado(ALERTA, "bilhetes-do-dia",
                   f"Passou das {BILHETES_ATE}h e os bilhetes do dia não saíram",
                   [f"{jogos} jogos previstos para hoje ({dia}). Eles saem na primeira "
                    f"execução depois das {HORA_DE_MONTAR}h."])]


def jogos_sem_placar(conn, agora):
    limite = (agora - SEM_PLACAR_DEPOIS).astimezone(UTC).isoformat()[:19]
    # Cancelado, adiado ou suspenso nao tem placar mesmo (migracao 6). O
    # remarcado para depois (a data guardada passou da de quando saiu de
    # jogo) volta a contar: ele ainda vai ser jogado (03/10/2026).
    tem_fora = conn.execute("SELECT 1 FROM sqlite_master WHERE name = "
                            "'jogos_fora_de_jogo'").fetchone()
    sem_os_fora = (" AND NOT EXISTS (SELECT 1 FROM jogos_fora_de_jogo f "
                   "WHERE f.fixture_id = previsoes.fixture_id AND (f.inicio IS NULL "
                   "OR substr(f.inicio, 1, 16) >= substr(previsoes.data_jogo, 1, 16)))"
                   if tem_fora else "")
    linhas = conn.execute(
        "SELECT liga, casa, fora, data_jogo FROM previsoes WHERE gols_casa IS NULL "
        f"AND substr(data_jogo, 1, 19) < ?{sem_os_fora} ORDER BY data_jogo DESC",
        (limite,),
    ).fetchall()
    if not linhas:
        return [Achado(OK, "sem-placar", "Todo jogo que já acabou tem placar")]
    nivel = ALERTA if len(linhas) >= SEM_PLACAR_ALERTA else AVISO
    return [Achado(nivel, "sem-placar",
                   f"{len(linhas)} jogo(s) sem placar mais de 26h depois do início",
                   [f"{liga}: {casa} x {fora} ({data[:16]})"
                    for liga, casa, fora, data in linhas[:8]]
                   + ([f"... e mais {len(linhas) - 8}"] if len(linhas) > 8 else []))]


def mercados_parados(conn, agora):
    limite = (agora - MERCADO_PARADO_DEPOIS).astimezone(UTC).isoformat()[:19]
    linhas = conn.execute(
        """
        SELECT CASE WHEN instr(m.chave, '_')
                    THEN substr(m.chave, 1, instr(m.chave, '_') - 1)
                    ELSE m.chave END AS familia,
               COUNT(*), COUNT(DISTINCT m.fixture_id)
        FROM mercados m JOIN previsoes p ON p.fixture_id = m.fixture_id
        WHERE m.bateu IS NULL AND p.gols_casa IS NOT NULL
          AND substr(p.data_jogo, 1, 19) < ?
        GROUP BY 1 ORDER BY 2 DESC
        """, (limite,)).fetchall()
    if not linhas:
        return [Achado(OK, "mercados-parados", "Nenhum mercado parado sem conferir")]
    total = sum(n for _, n, _ in linhas)
    return [Achado(AVISO, "mercados-parados",
                   f"{total} mercado(s) sem conferir 3 dias depois do jogo",
                   [f"{familia}: {n} mercados em {jogos} jogos"
                    for familia, n, jogos in linhas[:8]]
                   + ["Normalmente é o FotMob sem os números daquele jogo."])]


def limites_dos_bilhetes(conn, agora):
    """O que o gerador promete nunca fazer, nos ultimos 3 dias."""
    desde = (_agora_em_brasilia(agora).date() - timedelta(days=2)).isoformat()
    achados = []
    demais = conn.execute(
        """
        SELECT b.dia, s.jogo, COUNT(DISTINCT b.ordem) AS n
        FROM bilhetes b JOIN bilhete_selecoes s ON s.dia = b.dia AND s.bilhete = b.ordem
        WHERE b.tipo != 'ao_vivo' AND b.dia >= ?
        GROUP BY b.dia, s.fixture_id HAVING n > ?
        """, (desde, MAXIMO_POR_JOGO)).fetchall()
    if demais:
        achados.append(Achado(ALERTA, "limite-por-jogo",
                              f"Jogo em mais de {MAXIMO_POR_JOGO} bilhetes do dia",
                              [f"{dia}: {jogo} em {n}" for dia, jogo, n in demais[:8]]))
    repetidos = conn.execute(
        """
        SELECT b.dia, s.jogo, s.chave, COUNT(*) AS n
        FROM bilhetes b JOIN bilhete_selecoes s ON s.dia = b.dia AND s.bilhete = b.ordem
        WHERE b.tipo != 'ao_vivo' AND b.dia >= ?
        GROUP BY b.dia, s.fixture_id, s.chave HAVING n > 1
        """, (desde,)).fetchall()
    if repetidos:
        achados.append(Achado(ALERTA, "mercado-repetido",
                              "O mesmo mercado do mesmo jogo em dois bilhetes do dia",
                              [f"{dia}: {jogo}, {chave} ({n}x)"
                               for dia, jogo, chave, n in repetidos[:8]]))
    ao_vivo = conn.execute(
        "SELECT dia, COUNT(*) FROM bilhetes WHERE tipo = 'ao_vivo' AND dia >= ? "
        "GROUP BY dia HAVING COUNT(*) > ?", (desde, MAXIMO_AO_VIVO)).fetchall()
    if ao_vivo:
        achados.append(Achado(ALERTA, "limite-ao-vivo",
                              f"Mais de {MAXIMO_AO_VIVO} bilhetes ao vivo num dia",
                              [f"{dia}: {n}" for dia, n in ao_vivo]))
    atrasados = conn.execute(
        """
        SELECT b.dia, b.nome, s.jogo, s.inicio, b.criado_em
        FROM bilhetes b JOIN bilhete_selecoes s ON s.dia = b.dia AND s.bilhete = b.ordem
        WHERE b.tipo != 'ao_vivo' AND b.dia >= ?
          AND substr(s.inicio, 1, 19) < substr(b.criado_em, 1, 19)
        """, (desde,)).fetchall()
    if atrasados:
        achados.append(Achado(ALERTA, "bilhete-depois-do-inicio",
                              "Bilhete de antes do jogo montado com o jogo já começado",
                              [f"{dia} {nome}: {jogo} começou {inicio[:16]}, "
                               f"bilhete de {criado[:16]}"
                               for dia, nome, jogo, inicio, criado in atrasados[:8]]))
    if not achados:
        achados.append(Achado(OK, "limites-dos-bilhetes",
                              "Bilhetes dentro dos limites (por jogo, repetição, "
                              "ao vivo, horário) nos últimos 3 dias"))
    return achados


def vereditos(bilhetes_json):
    """Selo ou familia com acerto fora do esperado (mais de 2 desvios)."""
    if not bilhetes_json:
        return []
    fora = [(e["estrategia"], e) for e in bilhetes_json.get("estrategias", [])
            if e.get("veredito") in ("acima", "abaixo")]
    fora += [(f["familia"], f) for f in bilhetes_json.get("familias", [])
             if f.get("veredito") in ("acima", "abaixo")]
    if not fora:
        return [Achado(OK, "vereditos",
                       "Selos e famílias de mercado dentro do esperado "
                       "(ou aprendendo)")]
    detalhes = []
    for nome, e in fora:
        if "bateram" in e:
            detalhes.append(f"{nome}: {e['veredito']} do esperado - bateram "
                            f"{e['bateram']} de {e.get('conferidos')}, esperado "
                            f"{e.get('bateram_esperado', 0):.1f}")
        else:
            detalhes.append(f"{nome}: {e['veredito']} do esperado - previsto "
                            f"{e.get('previsto', 0):.0%}, aconteceu "
                            f"{e.get('aconteceu', 0):.0%} "
                            f"({e.get('mercados')} mercados)")
    return [Achado(AVISO, "vereditos",
                   f"{len(fora)} selo(s)/família(s) fora do esperado", detalhes)]


# --------------------------------------------------------------------------
# Os bilhetes de ponta a ponta (01/10/2026): o que a tela conta tem que bater
# com o banco, e o que ja se decidiu nao volta atras.
# --------------------------------------------------------------------------

DECIDIDO = {"bateu": "bateu", "nao_bateu": "caiu", "anulado": "anulado"}
# Bilhete aguardando com o ultimo jogo comecado ha mais que isto: a
# conferencia nao fechou (falta placar ou numero do mercado).
HORAS_PRESO = 8


def _dias_recentes(agora):
    hoje = _agora_em_brasilia(agora).date()
    return {hoje.isoformat(), (hoje - timedelta(days=1)).isoformat()}


def bilhetes_coerentes(bilhetes_json, conn, agora):
    """O estado de cada bilhete bate com a situacao, e o arquivo com o banco."""
    if not bilhetes_json:
        return []
    achados = []
    lista = bilhetes_json.get("bilhetes") or []
    tortos = [f"{b['dia']} {b['nome']}: {b['situacao']} mas mostra "
              f"{b['estado']['resultado']}" for b in lista
              if b.get("situacao") in DECIDIDO and b.get("estado")
              and b["estado"]["resultado"] != DECIDIDO[b["situacao"]]]
    if tortos:
        achados.append(Achado(ALERTA, "estado-dos-bilhetes",
                              f"{len(tortos)} bilhete(s) com a cor errada na tela",
                              tortos[:10]))
    dias = _dias_recentes(agora)
    no_arquivo = Counter(b["dia"] for b in lista
                         if b.get("origem") == "automatico" and b["dia"] in dias)
    marcas = ",".join("?" * len(dias))
    no_banco = Counter(dict(conn.execute(
        f"SELECT dia, COUNT(*) FROM bilhetes WHERE dia IN ({marcas}) GROUP BY dia",
        sorted(dias)).fetchall()))
    if no_arquivo != no_banco:
        achados.append(Achado(ALERTA, "arquivo-x-banco",
                              "O bilhetes.json não tem os bilhetes que o banco tem",
                              [f"{d}: {no_banco[d]} no banco, "
                               f"{no_arquivo[d]} no arquivo" for d in sorted(dias)
                               if no_banco[d] != no_arquivo[d]]))
    limite = agora - timedelta(hours=HORAS_PRESO)
    presos = [f"{b['dia']} {b['nome']}" for b in lista
              if b.get("situacao") == "aguardando" and b.get("selecoes")
              and max(_data(s["inicio"]) for s in b["selecoes"]) < limite]
    if presos:
        achados.append(Achado(AVISO, "bilhetes-presos",
                              f"{len(presos)} bilhete(s) aguardando com os jogos "
                              f"encerrados há mais de {HORAS_PRESO}h", presos[:10]))
    if not achados:
        achados.append(Achado(OK, "bilhetes-coerentes",
                              "Bilhetes: tela, banco e conferência batem"))
    return achados


def decididos_que_mudaram(antes, depois):
    """
    Bilhete decidido na execucao anterior que mudou ou sumiu nesta: o que a
    tela mostrou como bateu/caiu nao volta atras. `antes` e o bilhetes.json
    do comeco da execucao (o ramo dados de antes).
    """
    if not antes or not depois:
        return []
    agora_por_id = {b.get("id"): b for b in depois.get("bilhetes") or []}
    mudaram = []
    for b in antes.get("bilhetes") or []:
        if b.get("situacao") not in DECIDIDO:
            continue
        novo = agora_por_id.get(b.get("id"))
        if novo is None:
            mudaram.append(f"{b['dia']} {b['nome']}: era {b['situacao']}, sumiu")
        elif novo.get("situacao") != b["situacao"]:
            mudaram.append(f"{b['dia']} {b['nome']}: era {b['situacao']}, "
                           f"agora {novo.get('situacao')}")
    if mudaram:
        return [Achado(ALERTA, "decididos-mudaram",
                       f"{len(mudaram)} bilhete(s) decidido(s) mudaram desde a "
                       "execução anterior", mudaram[:10])]
    return [Achado(OK, "decididos-mudaram",
                   "Nenhum bilhete decidido mudou desde a execução anterior")]


def log_da_execucao(texto):
    if texto is None:
        return [Achado(AVISO, "log", "Sem log_atualizar.txt no ramo dados")]
    achados = []
    if "Traceback" in texto:
        trecho = texto[texto.rindex("Traceback"):].strip().splitlines()
        achados.append(Achado(ALERTA, "log-erro", "Erro (Traceback) no log da execução",
                              trecho[-3:]))
    # O gerador de bilhetes que falhou (pipeline/prever.py): em 01/10/2026
    # falhou a manha toda, e so o "bilhetes do dia" das 7h dava pista.
    falhas = sorted({linha.strip()[:200] for linha in texto.splitlines()
                     if re.search(r"sem (os )?bilhetes .*desta vez", linha)})
    if falhas:
        achados.append(Achado(ALERTA, "bilhetes-falharam",
                              "O gerador de bilhetes falhou na execução", falhas[:5]))
    avisos = sorted({re.sub(r"\s+", " ", linha.strip())[:160]
                     for linha in texto.splitlines() if "[AVISO]" in linha})
    if avisos:
        achados.append(Achado(AVISO, "log-avisos",
                              f"{len(avisos)} aviso(s) de fonte no log", avisos[:10]))
    tempo = re.findall(r"Tempo desta execução: ([\d.]+) min", texto)
    if tempo and float(tempo[-1]) > MINUTOS_LENTA:
        achados.append(Achado(AVISO, "lenta", f"Execução lenta: {tempo[-1]} min",
                              [f"A normal leva menos de {MINUTOS_LENTA} min."]))
    if not achados:
        minutos = f" em {tempo[-1]} min" if tempo else ""
        achados.append(Achado(OK, "log", f"Log da última execução limpo{minutos}"))
    return achados


def backup_do_dia(tem_backup, agora):
    local = _agora_em_brasilia(agora)
    if tem_backup is None or local.hour < BACKUP_ATE:
        return []
    if tem_backup:
        return [Achado(OK, "backup", "Backup de hoje feito")]
    return [Achado(ALERTA, "backup", f"Passou das {BACKUP_ATE}h e o backup de hoje "
                   "não foi feito", ["Artefato banco-" + local.date().isoformat()
                                     + " não existe (aba Actions)."])]


def _versao_esperada():
    arquivo = Path(__file__).resolve().parents[1] / "banco" / "migracoes.py"
    spec = importlib.util.spec_from_file_location("_migracoes_do_vigia", arquivo)
    assert spec and spec.loader
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo.MIGRACOES[-1][0]


def saude_do_banco(conn, caminho):
    achados = []
    integridade = conn.execute("PRAGMA integrity_check").fetchone()[0]
    if integridade != "ok":
        achados.append(Achado(ALERTA, "banco", "Banco com defeito (integrity_check)",
                              [integridade[:300], "Para voltar a um dia: Actions -> "
                               "Restaurar backup."]))
    versao = conn.execute("PRAGMA user_version").fetchone()[0]
    esperada = _versao_esperada()
    if versao < esperada:
        achados.append(Achado(AVISO, "banco-versao",
                              f"Banco na migração {versao}, o código já tem {esperada}",
                              ["A próxima execução do Atualizar migra."]))
    megas = Path(caminho).stat().st_size / 1e6
    if megas > BANCO_NO_LIMITE_MB:
        achados.append(Achado(ALERTA, "banco-tamanho", f"Banco com {megas:.1f} MB",
                              ["O GitHub recusa arquivo de mais de 100 MB, e o "
                               "pipeline para de gravar: hora de tirar o banco do "
                               "Git (Postgres hospedado ou armazenamento)."]))
    elif megas > BANCO_GRANDE_MB:
        achados.append(Achado(AVISO, "banco-tamanho", f"Banco com {megas:.1f} MB",
                              ["Ele sobe para o GitHub a cada 2 horas, e o limite é "
                               "100 MB: medir que tabela engorda e compactar."]))
    if not achados:
        achados.append(Achado(OK, "banco", f"Banco íntegro, migração {versao}, "
                              f"{megas:.1f} MB"))
    return achados


# --------------------------------------------------------------------------
# Tudo junto, e o relatorio
# --------------------------------------------------------------------------


def _ler_json(caminho):
    try:
        return json.loads(Path(caminho).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def conferir(pasta, agora=None, runs=None, tem_backup=None, antes=None):
    """
    Todas as regras sobre a pasta do ramo dados. runs: {"Atualizar": [...],
    "Ao vivo": [...]} da API do GitHub (None fora do GitHub). antes: o
    bilhetes.json do comeco da execucao, para ver se algum decidido mudou.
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
                      limites_dos_bilhetes):
            try:
                achados += regra(conn, agora)
            except sqlite3.OperationalError as erro:
                # Banco antes da migracao das tabelas que a regra le.
                achados.append(Achado(AVISO, regra.__name__,
                                      f"Não deu para conferir {regra.__name__}",
                                      [str(erro)]))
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
    local = _agora_em_brasilia(agora).strftime("%d/%m/%Y %H:%M")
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
            dia = _agora_em_brasilia(agora).date().isoformat()
            tem_backup = github.tem_artefato(f"banco-{dia}")
        except OSError as erro:
            print(f"[AVISO] artefatos fora: {erro}")
    antes = None
    if "--antes" in argv:
        antes = _ler_json(argv[argv.index("--antes") + 1])
    achados = conferir(pasta, agora, runs, tem_backup, antes)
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
