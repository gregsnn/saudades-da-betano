"""
O antes do jogo: o arbitro, o pais do estadio, os desfalques e a escalacao
provavel ou confirmada.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fontes.fonte_bsd import nomes, rede
from nucleo import opcoes

# O arbitro pode mudar ate a vespera; o estadio, nao. Seis horas: com o
# pipeline de 2 em 2 horas, cada jogo e conferido de novo a cada tres
# execucoes - o bastante para pegar troca de arbitro e desfalque novo sem
# repetir o mesmo pedido doze vezes por dia.
VALIDADE_DO_PROXIMO = timedelta(hours=6)

# Perto do jogo a escalacao confirmada sai (cerca de uma hora antes): e lida
# de novo a cada execucao.
PERTO_DO_JOGO = timedelta(hours=3)
VALIDADE_PERTO_DO_JOGO = timedelta(minutes=50)

TIPOS_DE_ESCALACAO = {"predicted": "provavel", "confirmed": "confirmada"}
MOTIVOS_DO_DESFALQUE = {"injured": "lesao", "suspended": "suspensao"}


def resumir_escalacao(dados):
    """{tipo, casa: {formacao, titulares}, fora: {...}}, ou None sem os dois times."""
    tipo = TIPOS_DE_ESCALACAO.get(dados.get("lineup_status") or "")
    times = {}
    for lado, chave in (("casa", "home"), ("fora", "away")):
        time = (dados.get("lineups") or {}).get(chave) or {}
        titulares = [j.get("name") or "" for j in time.get("players") or []]
        if titulares:
            times[lado] = {"formacao": time.get("formation"), "titulares": titulares}
    return {"tipo": tipo, **times} if tipo and len(times) == 2 else None


def resumir_desfalques(dados):
    """Quem esta fora de cada lado. A BSD nao diz quando o jogador volta."""
    fora = dados.get("unavailable_players") or {}
    return {
        lado: [{"jogador": j.get("name") or "", "volta": None,
                "motivo": MOTIVOS_DO_DESFALQUE.get(j.get("status") or "", "outro")}
               for j in fora.get(chave) or []]
        for lado, chave in (("casa", "home"), ("fora", "away"))
    }


def buscar_escalacao(id_bsd):
    return rede.buscar_se_houver(f"/events/{int(id_bsd)}/lineups/")


def proximo_jogo(id_bsd, inicio=None):
    """
    {arbitro, pais_do_estadio, desfalques, escalacao} de um jogo que ainda nao
    comecou. Dois pedidos, e em cache por algumas horas (menos perto do
    inicio, `inicio` em ISO, para pegar a escalacao confirmada).
    """
    validade = VALIDADE_DO_PROXIMO
    if inicio:
        comeca = datetime.fromisoformat(inicio.replace("Z", "+00:00"))
        if comeca - datetime.now(UTC) < PERTO_DO_JOGO:
            validade = VALIDADE_PERTO_DO_JOGO
    arquivo = Path(opcoes.CACHE_DA_BSD) / "proximos" / f"{int(id_bsd)}.json"
    if arquivo.exists():
        idade = datetime.now() - datetime.fromtimestamp(arquivo.stat().st_mtime)
        if idade < validade:
            return json.loads(arquivo.read_text(encoding="utf-8"))
    evento = rede.buscar_se_houver(f"/events/{int(id_bsd)}/")
    escalacao = buscar_escalacao(id_bsd)
    resumo = {
        "arbitro": nomes.arbitro(evento.get("referee_id")),
        "pais_do_estadio": nomes.pais_do_estadio(evento.get("venue_id")),
        "desfalques": resumir_desfalques(escalacao),
        "escalacao": resumir_escalacao(escalacao),
    }
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(resumo, ensure_ascii=False), encoding="utf-8")
    return resumo
