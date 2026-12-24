"""
O bilhetes.json da tela: todos os bilhetes conferidos, a banca e os placares.
Quem le os bilhetes e o banco e casos/bilhetes.py.
"""

from modelo.bilhetes import odd_final
from modelo.bilhetes.agora import agora_do_bilhete, id_do_bilhete, selo
from modelo.bilhetes.banca import aplicar_banca
from modelo.bilhetes.placar import por_fase, por_tag, resumo
from modelo.passos import passos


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


def pronto_para_a_tela(bilhete, agora):
    """
    O que a tela mostra pronto, num bilhete conferido: o id, o selo (forma e
    nivel), o estado em `agora` (sem o ao vivo: o servidor atualiza os que
    ainda aguardam) e os passos de cada selecao.
    """
    bilhete["id"] = id_do_bilhete(bilhete)
    bilhete.update(selo(bilhete))
    bilhete["estado"] = agora_do_bilhete(bilhete, {}, agora)
    for s in bilhete["selecoes"]:
        s["passos"] = passos(s["chave"])
    return bilhete


def arquivo_da_tela(conferidos, familias, agora):
    """
    O conteudo de dados/bilhetes.json: o resumo e os bilhetes, do mais novo,
    cada um pronto para a tela (pronto_para_a_tela).
    """
    from modelo import historias

    # A banca primeiro: a aposta de cada bilhete (b["aposta"]) entra no estado
    # dele (colocado e voltou). Do outro jeito, 12/10/2026, os 2.243 bilhetes
    # saiam com colocado e voltou zerados e a tela dizia "0,0 de 0,00 apostados".
    banca = aplicar_banca(conferidos)
    for b in conferidos:
        b["titulo"] = historias.titulo(b)
        pronto_para_a_tela(b, agora)
    return {
        "banca": banca,
        "familias": familias,
        "odd_final": odd_final.resumo(conferidos),
        "resumo": resumo(conferidos),
        # O que a tela mostra: antes e depois da ultima mudanca do calculo.
        "fases": por_fase(conferidos),
        # Por selo, de todos (o vigia e a auditoria); o rodizio usa por_estrategia.
        "estrategias": por_tag(conferidos),
        "bilhetes": sorted(conferidos, key=lambda b: b["criado_em"], reverse=True),
    }
