"""
O bilhetes.json da tela: todos os bilhetes conferidos, a banca e os placares.
"""

from modelo import banco
from modelo.bilhetes.banca import aplicar_banca
from modelo.bilhetes.conferencia import conferir
from modelo.bilhetes.guardados import PASTA, ler, ler_do_banco
from modelo.bilhetes.placar import calibracao_por_familia, por_tag, resumo


def _completar_escudos(conferidos, db_path):
    """O escudo que a selecao nao guardou (bilhete antigo), da previsao."""

    faltando = {s["fixture_id"] for b in conferidos for s in b["selecoes"]
                if not s.get("escudos")}
    escudos = banco.escudos_dos_jogos(db_path, faltando) if faltando else {}
    for b in conferidos:
        for s in b["selecoes"]:
            if not s.get("escudos") and s["fixture_id"] in escudos:
                s["escudos"] = escudos[s["fixture_id"]]


def montar_arquivo(db_path=None, pasta=PASTA):
    """O conteudo de dados/bilhetes.json: o resumo e os bilhetes, do mais novo."""
    from nucleo import opcoes

    db_path = db_path or opcoes.BANCO
    conferidos = conferir(ler(pasta) + ler_do_banco(db_path), db_path)
    _completar_escudos(conferidos, db_path)
    from modelo import historias

    for b in conferidos:
        b["titulo"] = historias.titulo(b)
    banca = aplicar_banca(conferidos)
    return {
        "banca": banca,
        "familias": calibracao_por_familia(db_path),
        "resumo": resumo(conferidos),
        # Por selo, na tela (por_tag); o rodizio usa por_estrategia.
        "estrategias": por_tag(conferidos),
        "bilhetes": sorted(conferidos, key=lambda b: b["criado_em"], reverse=True),
    }
