"""
O bilhetes.json da tela: todos os bilhetes conferidos, a banca e os placares.
Quem le os bilhetes e o banco e casos/bilhetes.py.
"""

from modelo.bilhetes.banca import aplicar_banca
from modelo.bilhetes.placar import por_tag, resumo


def sem_escudo(conferidos):
    """Os jogos de selecao sem escudo guardado (bilhete antigo)."""
    return {s["fixture_id"] for b in conferidos for s in b["selecoes"]
            if not s.get("escudos")}


def completar_escudos(conferidos, escudos):
    """O escudo que a selecao nao guardou, da previsao (fixture_id -> escudos)."""
    for b in conferidos:
        for s in b["selecoes"]:
            if not s.get("escudos") and s["fixture_id"] in escudos:
                s["escudos"] = escudos[s["fixture_id"]]


def arquivo_da_tela(conferidos, familias):
    """O conteudo de dados/bilhetes.json: o resumo e os bilhetes, do mais novo."""
    from modelo import historias

    for b in conferidos:
        b["titulo"] = historias.titulo(b)
    banca = aplicar_banca(conferidos)
    return {
        "banca": banca,
        "familias": familias,
        "resumo": resumo(conferidos),
        # Por selo, na tela (por_tag); o rodizio usa por_estrategia.
        "estrategias": por_tag(conferidos),
        "bilhetes": sorted(conferidos, key=lambda b: b["criado_em"], reverse=True),
    }
