"""Os mercados de cada card do ao vivo: quais mostrar e com que chance."""

from modelo import ao_vivo

# Os mercados de cada card mudam com o jogo: os mais provaveis de agora, de
# gols, resultado, quem marca e - com os numeros do FotMob - cartoes,
# escanteios, chutes, faltas e defesas. De cada grupo (a mesma familia, o
# mesmo time e o mesmo sentido), a linha mais dificil que ainda passa do
# LIMIAR: "Mais de 1.5" a 70% diz mais que "Mais de 0.5" a 95%, e "Vitoria
# do mandante" a 80% mais que "mandante ou empate" a 93%.
LIMIAR = 0.60
DECIDIDO = 0.995        # ja bateu: so completa o card
PISO = 0.50             # abaixo disso, nem para completar
MERCADOS_POR_CARD = 7
POR_FAMILIA = {"resultado": 1}   # as outras familias: ate 2
GRUPOS_DE_GOLS = {
    "btts": ("marca", "ambas"), "home_scores": ("marca", "casa"),
    "away_scores": ("marca", "fora"),
    "home_win": ("resultado", "1x2"), "draw": ("resultado", "1x2"),
    "away_win": ("resultado", "1x2"),
    "home_or_draw": ("resultado", "1x2"),
    "draw_or_away": ("resultado", "1x2"),
    "no_draw": ("resultado", "1x2"),
}
# O resumo do card, que vai junto do "agora".
RESUMO = ("gols_restantes", "proximo_gol_casa", "proximo_gol_fora", "sem_mais_gols")


def _grupo(chave):
    """(familia, grupo) de um mercado: linhas do mesmo grupo se excluem no card."""
    from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS

    if chave in MERCADOS_DOS_EXTRAS:
        familia, quem, _, mais = MERCADOS_DOS_EXTRAS[chave]
        return familia, (familia, quem, mais)
    if chave in GRUPOS_DE_GOLS:
        familia, grupo = GRUPOS_DE_GOLS[chave]
        return familia, (familia, grupo)
    return "gols", ("gols", chave.startswith("over"))


def escolher_mercados(chances):
    """
    Os mercados do card. De cada grupo, a linha menos provavel que ainda
    passa do LIMIAR; sem nenhuma, a mais alta que ja bateu; sem essa, a mais
    provavel acima de PISO. Primeiro os do LIMIAR, depois os que ja bateram,
    depois os do PISO - cada faixa do mais provavel para o menos -, ate 2 por
    familia (1 de resultado) e MERCADOS_POR_CARD no total.
    """
    from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS, MERCADOS_OFERECIDOS

    por_grupo: dict = {}
    for chave, chance in chances.items():
        if chave in RESUMO or chance < PISO:
            continue
        # Linha que as casas nao vendem (o total de defesas dos dois goleiros).
        if chave in MERCADOS_DOS_EXTRAS and chave not in MERCADOS_OFERECIDOS:
            continue
        faixa = 0 if LIMIAR <= chance < DECIDIDO else 1 if chance >= DECIDIDO else 2
        # Na faixa 0, a menos provavel; na 1, a ultima (a linha mais alta);
        # na 2, a mais provavel.
        ordem = (faixa, chance if faixa == 0 else 0 if faixa == 1 else -chance)
        familia, grupo = _grupo(chave)
        if grupo not in por_grupo or ordem <= por_grupo[grupo][0]:
            por_grupo[grupo] = (ordem, familia, chave, chance)
    escolhidos: list = []
    usados: dict = {}
    for _, familia, chave, _chance in sorted(
        por_grupo.values(), key=lambda x: (x[0][0], -x[3])
    ):
        if usados.get(familia, 0) >= POR_FAMILIA.get(familia, 2):
            continue
        usados[familia] = usados.get(familia, 0) + 1
        escolhidos.append(chave)
        if len(escolhidos) == MERCADOS_POR_CARD:
            break
    return escolhidos


def mercados_do_card(jogo, contagens=None, fixados=None):
    """
    O jogo do retrato pronto para a tela: as chances de cartoes, escanteios,
    chutes, faltas e defesas somadas as de placar (antes do jogo, pelas
    medias; rolando, com o que o FotMob ja contou em `contagens`), a lista
    dos mercados do card e, em antes/agora, so as chances deles.

    `fixados`: a lista de quando o jogo ainda rolava. Encerrado, o card
    confere os mercados que mostrava - e nao escolhe de novo entre 0 e 1.
    """
    medias = jogo.pop("medias_extras", None) or {}
    minuto_jogado = jogo.pop("minuto_jogado", 0)
    fase = jogo.get("fase")
    antes, agora = dict(jogo.get("antes") or {}), dict(jogo.get("agora") or {})
    if medias:
        zerado = dict.fromkeys(medias, (0, 0))
        antes.update(ao_vivo.chances_dos_extras(medias, 0, zerado))
        if fase == "antes":
            agora.update(ao_vivo.chances_dos_extras(medias, 0, zerado))
        elif contagens:
            minuto = ao_vivo.MINUTOS_DO_JOGO if fase == "fim" else minuto_jogado
            agora.update(ao_vivo.chances_dos_extras(medias, minuto, contagens))
    if fase == "fim":
        mercados = fixados or escolher_mercados(antes)
    else:
        mercados = escolher_mercados(agora)
    jogo["mercados"] = mercados
    jogo["antes"] = {c: antes[c] for c in mercados if c in antes}
    jogo["agora"] = {c: agora[c] for c in [*mercados, *RESUMO] if c in agora}
    return jogo
