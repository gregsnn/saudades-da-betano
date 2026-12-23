"""Os mercados de cada card do ao vivo: quais mostrar e com que chance."""

from modelo.mercados_do_app import DO_1T

# Os mercados de cada card mudam com o jogo: os mais provaveis de agora, dos
# quatro do app (modelo/mercados_do_app.py). De cada grupo (a mesma familia e o
# mesmo sentido), a linha mais dificil que ainda passa do LIMIAR: "Mais de 1.5"
# a 70% diz mais que "Mais de 0.5" a 95%.
LIMIAR = 0.60
DECIDIDO = 0.995        # ja bateu: so completa o card
PISO = 0.50             # abaixo disso, nem para completar
# O resumo do card, que vai junto do "agora".
RESUMO = ("gols_restantes", "proximo_gol_casa", "proximo_gol_fora", "sem_mais_gols")


def _grupo(chave):
    """Linhas do mesmo grupo se excluem no card: o tempo, o que e e o sentido."""
    tempo = "1t" if chave in DO_1T else "jogo"
    if "over" in chave or "under" in chave:
        return tempo, "gols", "over" in chave
    return tempo, "resultado"


def escolher_mercados(chances):
    """
    Os mercados do card. De cada grupo, a linha menos provavel que ainda
    passa do LIMIAR; sem nenhuma, a mais alta que ja bateu; sem essa, a mais
    provavel acima de PISO. Primeiro os do LIMIAR, depois os que ja bateram,
    depois os do PISO - cada faixa do mais provavel para o menos.
    """
    por_grupo: dict = {}
    for chave, chance in chances.items():
        if chave in RESUMO or chance < PISO:
            continue
        faixa = 0 if LIMIAR <= chance < DECIDIDO else 1 if chance >= DECIDIDO else 2
        # Na faixa 0, a menos provavel; na 1, a ultima (a linha mais alta);
        # na 2, a mais provavel.
        ordem = (faixa, chance if faixa == 0 else 0 if faixa == 1 else -chance)
        grupo = _grupo(chave)
        if grupo not in por_grupo or ordem <= por_grupo[grupo][0]:
            por_grupo[grupo] = (ordem, chave, chance)
    return [chave for _, chave, _ in sorted(
        por_grupo.values(), key=lambda x: (x[0][0], -x[2]))]


def mercados_do_card(jogo, fixados=None):
    """
    O jogo do retrato pronto para a tela: a lista dos mercados do card e, em
    antes/agora, so as chances deles.

    `fixados`: a lista de quando o jogo ainda rolava. Encerrado, o card
    confere os mercados que mostrava - e nao escolhe de novo entre 0 e 1.
    """
    antes, agora = jogo.get("antes") or {}, jogo.get("agora") or {}
    if jogo.get("fase") == "fim":
        mercados = fixados or escolher_mercados(antes)
    else:
        mercados = escolher_mercados(agora)
    jogo["mercados"] = mercados
    jogo["antes"] = {c: antes[c] for c in mercados if c in antes}
    jogo["agora"] = {c: agora[c] for c in [*mercados, *RESUMO] if c in agora}
    return jogo
