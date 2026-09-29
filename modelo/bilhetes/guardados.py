"""
Onde os bilhetes moram: os feitos a mao (bilhetes/*.json) e os automaticos
(o banco), lidos sempre com o nome de hoje (o degrau da chance).
"""

import json
import math
from pathlib import Path

from modelo import banco
from modelo.bilhetes.niveis import nivel_de

# Os bilhetes feitos a mao: a pasta bilhetes/ na raiz do projeto.
PASTA = Path(__file__).resolve().parents[2] / "bilhetes"

MONTADOS_A_MAO = "Montados à mão"


def ler(pasta=PASTA):
    """Os bilhetes montados a mao, de todos os dias."""
    bilhetes = []
    for arquivo in sorted(Path(pasta).glob("*.json")):
        for b in json.loads(arquivo.read_text(encoding="utf-8")):
            bilhetes.append({**b, "dia": arquivo.stem, "origem": "manual"})
    return bilhetes


# Os nomes pela escada de nivel, na giria de quem aposta: barbada (60%+),
# equilibrada (40% a 60%), zebra (15% a 40%), bingo (menos de 15%). Em
# 27/09/2026 "Segura" (que dizia segura de um bilhete de 50%) virou
# equilibrada; em 28/09, "firme" e "ousada" viraram barbada e zebra. Os
# gravados com qualquer nome velho sao lidos com o novo.
RENOMEADOS = {
    "Segura": "Múltipla equilibrada",
    "Simples segura": "Simples equilibrada",
    "Simples de borda": "Simples bingo",
    "Ao vivo segura": "Ao vivo barbada",
    "Ao vivo bingo": "Ao vivo zebra",
    "Ao vivo firme": "Ao vivo barbada",
    "Ao vivo ousada": "Ao vivo zebra",
    "Simples ousada": "Simples zebra",
}


# O nome dos niveis gerados ("Simples zebra", "Ao vivo bingo"...) segue a
# chance do bilhete, nao a faixa de quando foi gravado: um de 62% e barbada
# mesmo que tenha nascido como equilibrada na escada antiga (28/09/2026).
FORMA_DO_NOME = {"Segura": "Múltipla", "Ao vivo": "Ao vivo"}


def _forma_do_nome(estrategia):
    if estrategia in FORMA_DO_NOME:
        return FORMA_DO_NOME[estrategia]
    for forma in ("Simples", "Múltipla", "Ao vivo"):
        if estrategia.startswith(forma + " ") and len(estrategia.split()) <= 4:
            return forma
    return None


def _com_nome_novo(bilhete):
    velho = bilhete.get("estrategia") or ""
    forma = _forma_do_nome(velho)
    novo: str | None
    if forma and bilhete.get("selecoes"):
        chance = math.prod(s["prob"] for s in bilhete["selecoes"])
        novo = f"{forma} {nivel_de(chance)}"
    else:
        novo = RENOMEADOS.get(velho)
    if novo and novo != velho:
        bilhete["estrategia"] = novo
        if bilhete.get("nome", "").startswith(velho):
            bilhete["nome"] = novo + bilhete["nome"][len(velho):]
    return bilhete


def ler_do_banco(db_path, dia=None):
    """Os bilhetes automaticos (de um dia, ou todos), com os nomes de hoje."""
    return [_com_nome_novo({**b, "dia": d})
            for d, b in banco.bilhetes_gravados(db_path, dia)]


def gravar_no_banco(db_path, dia, bilhetes, acrescentar=False):
    """Grava os bilhetes do dia; `acrescentar` poe depois dos que ja estao la."""
    banco.gravar_bilhetes(db_path, dia, bilhetes, acrescentar)


def jogos_em_bilhetes(db_path, pasta=PASTA):
    """Os fixture_id de todos os bilhetes: os mercados deles ficam linha a linha."""
    return {s["fixture_id"] for b in ler(pasta) + ler_do_banco(db_path)
            for s in b["selecoes"]}
