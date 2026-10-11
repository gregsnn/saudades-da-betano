"""As regras do pipeline: rodou em dia, o log limpo, o backup do dia."""

import re
from datetime import timedelta

from ferramentas.vigia_regras import (
    ALERTA,
    AVISO,
    OK,
    Achado,
    agora_em_brasilia,
    data,
    horas,
)

# O pipeline roda de 2 em 2 horas (cron-job.org): 2h50 sem rodar ja e uma
# execucao perdida, com folga para uma lenta.
PIPELINE_ATRASADO = timedelta(hours=2, minutes=50)
# O backup sai na primeira execucao do dia; ate as 10h da tempo de uma falha
# e uma nova tentativa.
BACKUP_ATE = 10
# Execucao que passa disto esta lenta (a normal leva 2 a 8 minutos).
MINUTOS_LENTA = 20


def pipeline_em_dia(meta, agora):
    if not meta or not meta.get("atualizado_em"):
        return [Achado(ALERTA, "pipeline", "Sem dados/meta.json no ramo dados")]
    idade = agora - data(meta["atualizado_em"])
    if idade > PIPELINE_ATRASADO:
        return [Achado(ALERTA, "pipeline",
                       f"O pipeline não roda há {horas(idade)}",
                       [f"Última execução: {meta['atualizado_em']}. Ele roda de 2 em "
                        "2 horas pelo cron-job.org: veja se o cron-job.org está de pé "
                        "e a aba Actions -> Atualizar."])]
    return [Achado(OK, "pipeline", f"Pipeline rodou há {horas(idade)}")]


def execucoes(runs, nome, agora):
    """runs: as execucoes do workflow (a API do GitHub), mais novas primeiro."""
    if runs is None:
        return []
    feitas = [r for r in runs if r.get("status") == "completed"
              and agora - data(r["created_at"]) <= timedelta(hours=24)]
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
    local = agora_em_brasilia(agora)
    if tem_backup is None or local.hour < BACKUP_ATE:
        return []
    if tem_backup:
        return [Achado(OK, "backup", "Backup de hoje feito")]
    return [Achado(ALERTA, "backup", f"Passou das {BACKUP_ATE}h e o backup de hoje "
                   "não foi feito", ["Artefato banco-" + local.date().isoformat()
                                     + " não existe (aba Actions)."])]
