"""
A banca: o termometro do modelo. Cada bilhete aposta uma fracao da banca
do dia e, se bate, volta pela chance do proprio modelo.
"""




# --------------------------------------------------------------------------
# A banca
# --------------------------------------------------------------------------
#
# O termometro do modelo, em pontos (regras de 27/09/2026, no lugar das do
# piso de 10 e da perda em dobro, que deixavam a banca parada no piso e
# crescendo com bilhete de graca):
#   * comeca em BANCA_INICIAL;
#   * cada bilhete aposta FRACAO_POR_BILHETE da banca do comeco do dia (1
#     ponto com a banca em 1.000) - os ao vivo tambem;
#   * a aposta sai da banca quando o bilhete entra (30/09/2026 - antes so
#     saia quando dava red, e a banca mostrava dinheiro que estava em jogo);
#   * bateu: volta a aposta dividida pela chance do bilhete (a "odd justa"
#     do proprio modelo) - com 1 apostado e 2 de volta, a banca que tinha
#     1.000 vai a 999 na entrada e a 1.001 no fim; perdeu: a aposta nao
#     volta; anulado: a aposta volta.
#
# Nao quebra: a aposta e uma fatia do que ha, e o pior dia imaginavel tira
# uns 7%. Nao dispara: pagando a odd do proprio modelo, um modelo calibrado
# deixa a banca andando em volta de 1.000 - simulado com o volume de um dia
# de ~75 bilhetes, 90% dos casos entre 763 e 1.288 em 90 dias; otimista em 3
# pontos, ela cai para ~360. Subindo, o modelo acertou mais do que prometeu;
# caindo, prometeu demais. Com 0,25% por bilhete ela balancava demais (37%
# de queda tipica mesmo calibrada) e misturava sorte com erro.
#
# A banca NAO entra na escolha dos bilhetes (modelo/bilhetes_automaticos):
# ela mede o modelo; um gerador que a perseguisse mudaria o que ela mede.

BANCA_INICIAL = 1000.0
FRACAO_POR_BILHETE = 0.001


def aplicar_banca(conferidos):
    """
    Anda dia a dia pelos bilhetes: marca em cada um a aposta (`aposta`) e
    o que ele fez na banca depois de decidido (`movimento`: o lucro, ou a
    aposta perdida; None enquanto aguarda), e devolve {atual, em_jogo,
    inicial, maior, menor, fracao, historico}. `atual` e o que sobra na
    banca com as apostas em jogo ja tiradas; `em_jogo`, quanto esta nelas.
    """
    decidido = BANCA_INICIAL      # so com os bilhetes ja decididos
    em_jogo = 0.0
    maior = menor = BANCA_INICIAL
    historico = []
    for dia in sorted({b["dia"] for b in conferidos}):
        # A aposta do dia sai da banca do comeco dele, sem contar o que esta
        # em jogo: um dia cheio de bilhetes abertos nao encolhe a aposta.
        aposta = round(decidido * FRACAO_POR_BILHETE, 4)
        for b in sorted((b for b in conferidos if b["dia"] == dia),
                        key=lambda b: b["criado_em"]):
            b["aposta"] = aposta
            if b["situacao"] == "bateu" and b.get("chance"):
                b["movimento"] = aposta / b["chance"] - aposta
            elif b["situacao"] == "nao_bateu":
                b["movimento"] = -aposta
            elif b["situacao"] == "anulado":
                b["movimento"] = 0.0
            else:
                b["movimento"] = None
                em_jogo += aposta
            decidido += b["movimento"] or 0.0
        disponivel = decidido - em_jogo
        maior, menor = max(maior, disponivel), min(menor, disponivel)
        historico.append({"dia": dia, "banca": round(disponivel, 2)})
    return {"atual": round(decidido - em_jogo, 2), "em_jogo": round(em_jogo, 2),
            "inicial": BANCA_INICIAL, "maior": round(maior, 2),
            "menor": round(menor, 2), "fracao": FRACAO_POR_BILHETE,
            "historico": historico}
