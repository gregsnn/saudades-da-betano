"""
Os bilhetes guardados lidos sempre com o nome de hoje (o degrau da chance).
Onde eles moram (a pasta bilhetes/ e o banco) e com casos/bilhetes.py.
"""

import math

from modelo.bilhetes.niveis import nivel_de

MONTADOS_A_MAO = "Montados à mão"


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


def com_nome_novo(bilhete):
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
