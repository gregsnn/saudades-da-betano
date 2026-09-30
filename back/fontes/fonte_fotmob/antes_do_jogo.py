"""
O antes do jogo: os desfalques (com o motivo e a volta prevista) e a
escalacao provavel ou confirmada.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fontes.fonte_fotmob import rede
from nucleo import opcoes

# --------------------------------------------------------------------------
# O que se sabe de um jogo que ainda vai acontecer: arbitro, estadio,
# desfalques e escalacao
# --------------------------------------------------------------------------

# O arbitro pode mudar ate a vespera; o estadio, nao. Seis horas: com o
# pipeline de 2 em 2 horas, cada jogo e conferido de novo a cada tres
# execucoes - o bastante para pegar troca de arbitro e desfalque novo sem
# repetir a mesma pagina doze vezes por dia.
VALIDADE_DO_PROXIMO = timedelta(hours=6)

# Perto do jogo a escalacao confirmada sai (cerca de uma hora antes): a
# pagina e lida de novo a cada execucao.
PERTO_DO_JOGO = timedelta(hours=3)
VALIDADE_PERTO_DO_JOGO = timedelta(minutes=50)

# Como o FotMob chama a escalacao que tem. "standard" com titulares e a
# oficial; sem titulares, ainda nao ha nenhuma.
TIPOS_DE_ESCALACAO = {
    "predicted": "provavel",
    "lastStarting11": "ultima",
    "standard": "confirmada",
}

MOTIVOS_DO_DESFALQUE = {"injury": "lesao", "suspension": "suspensao"}

_MESES = {
    "January": "janeiro", "February": "fevereiro", "March": "março",
    "April": "abril", "May": "maio", "June": "junho", "July": "julho",
    "August": "agosto", "September": "setembro", "October": "outubro",
    "November": "novembro", "December": "dezembro",
}
_QUANDO_NO_MES = {"Early": "início de", "Mid": "meados de", "Late": "fim de"}


# As frases prontas que o FotMob usa, antes da troca palavra a palavra.
_FRASES_DE_VOLTA = [
    ("Doubtful", "dúvida"), ("Unknown", "sem previsão"),
    ("Out for the season", "fora da temporada"),
    ("Out for season", "fora da temporada"),
    ("A few days", "alguns dias"), ("A few weeks", "algumas semanas"),
    ("A few months", "alguns meses"), ("About", "cerca de"),
]
_UNIDADES = {"day": "dia", "days": "dias", "week": "semana", "weeks": "semanas",
             "month": "mês", "months": "meses"}


def _previsao_de_volta(texto):
    """'Early October 2026' -> 'início de outubro 2026'; 'Doubtful' -> 'dúvida'."""
    if not texto:
        return None
    for ingles, portugues in _FRASES_DE_VOLTA:
        texto = texto.replace(ingles, portugues)
    palavras = [
        _QUANDO_NO_MES.get(p) or _MESES.get(p) or _UNIDADES.get(p) or p
        for p in texto.split()
    ]
    return " ".join(palavras)


def resumir_antes_do_jogo(dados):
    """
    Da pagina de um jogo que ainda nao comecou: arbitro, pais do estadio,
    desfalques e escalacao de cada lado.

    O FotMob so mostra os desfalques ANTES do jogo - depois do apito a
    lista some da pagina. Por isso o pipeline guarda o que viu
    (banco.gravar_antes_do_jogo): e o unico jeito de um dia medir o efeito
    de um desfalque no placar.
    """
    conteudo = dados.get("content") or {}
    info = (conteudo.get("matchFacts") or {}).get("infoBox") or {}
    escalacao = conteudo.get("lineup") or {}
    tipo = TIPOS_DE_ESCALACAO.get(escalacao.get("lineupType") or "")

    desfalques, times = {}, {}
    for lado, chave in (("casa", "homeTeam"), ("fora", "awayTeam")):
        time = escalacao.get(chave) or {}
        desfalques[lado] = [
            {
                "jogador": j.get("name") or "",
                "motivo": MOTIVOS_DO_DESFALQUE.get(
                    (j.get("unavailability") or {}).get("type") or "", "outro"
                ),
                "volta": _previsao_de_volta(
                    (j.get("unavailability") or {}).get("expectedReturn")
                ),
            }
            for j in time.get("unavailable") or []
        ]
        titulares = [j.get("name") or "" for j in time.get("starters") or []]
        if titulares:
            times[lado] = {"formacao": time.get("formation"), "titulares": titulares}

    return {
        "arbitro": (info.get("Referee") or {}).get("text"),
        "pais_do_estadio": (info.get("Stadium") or {}).get("country"),
        "desfalques": desfalques,
        "escalacao": (
            {"tipo": tipo, **times} if tipo and len(times) == 2 else None
        ),
    }


def proximo_jogo(id_fotmob, inicio=None):
    """
    O resumo de `resumir_antes_do_jogo` de um jogo que ainda nao comecou,
    da pagina dele. Uma requisicao, e em cache por algumas horas (menos
    perto do inicio, `inicio` em ISO, para pegar a escalacao confirmada).
    """
    validade = VALIDADE_DO_PROXIMO
    if inicio:
        comeca = datetime.fromisoformat(inicio.replace("Z", "+00:00"))
        if comeca - datetime.now(UTC) < PERTO_DO_JOGO:
            validade = VALIDADE_PERTO_DO_JOGO
    arquivo = Path(opcoes.CACHE_DO_FOTMOB) / "proximos" / f"{int(id_fotmob)}.json"
    if arquivo.exists():
        idade = datetime.now() - datetime.fromtimestamp(arquivo.stat().st_mtime)
        guardado = json.loads(arquivo.read_text(encoding="utf-8"))
        # Os guardados antes de 27/09/2026 nao tem desfalques: busca de novo.
        if idade < validade and "desfalques" in guardado:
            return guardado
    resumo = resumir_antes_do_jogo(
        rede.buscar("/matchDetails", {"matchId": int(id_fotmob)})
    )
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(resumo, ensure_ascii=False), encoding="utf-8")
    return resumo
