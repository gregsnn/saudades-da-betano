"""
A simples de cada jogo do dia, num dos quatro niveis da escada - o que tem
menos simples no dia ate ali. A maioria com um mercado so, dos que tem odd
das casas (_simples_com_odd); as outras com condicoes de estatisticas
diferentes (gols, chutes, chutes no gol, defesas, cartoes, faltas, escanteios).
"""

import itertools
import math
from collections import Counter

from modelo import bilhetes
from modelo.bilhetes_automaticos.comum import (
    VALOR,
    Faixa,
    Usos,
    _agora_utc,
    _lambdas,
    _mercado,
    _parte_com_odd,
    cota_do_selo,
    selo_do_nome,
)
from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS, MERCADOS_OFERECIDOS
from modelo.mercado import MERCADOS_COM_ODD

# --------------------------------------------------------------------------
# A simples de cada jogo: um jogo, varias estatisticas
# --------------------------------------------------------------------------
#
# Todo jogo do dia ganha a sua simples, num dos quatro niveis (barbada,
# equilibrada, zebra; o bingo com pelo menos uma linha da ponta, 35% ou
# menos), com condicoes de estatisticas diferentes: gols, chutes, chutes no
# gol, defesas, cartoes, faltas, escanteios.
#
# No maximo uma condicao de cada grupo. Os grupos sao os que andam muito
# juntos, medido em ferramentas/medir_correlacoes.py: chute no gol e
# defesa (o goleiro so defende o que vai no gol), chute e gol; cartao e
# falta. Entre grupos a dependencia e pequena e o fator medido de cada par
# corrige; dentro do grupo, juntar tres coisas seria confiar demais numa
# correcao feita par a par. Jogo sem essas estatisticas (liga sem cartao e
# escanteio no modelo) ganha uma simples so de gols - e ai a chance e
# exata, da tabela de placares.

GRUPOS = {
    "ataque": {"gols", "chutes", "chutes_no_gol", "defesas"},
    "disciplina": {"cartoes", "faltas"},
    "bola parada": {"escanteios"},
}
DE_GOL_NA_SIMPLES = ("over_1_5", "over_2_5", "over_3_5", "under_2_5", "under_3_5",
                     "btts", "home_clean_sheet", "away_clean_sheet", "home_win",
                     "away_win", "draw", "home_or_draw", "draw_or_away",
                     "home_over_1_5", "away_over_1_5", "home_win_by_2",
                     "away_win_by_2", "total_2_or_3",
                     "draw_with_goals")
# Os quatro degraus da escada de nomes. Bingo: menos de 15% (era 10% a
# 12,5%, estreita demais: o jogo nao achava combinacao, caia na equilibrada,
# e em 27/09/2026 foram 14 equilibradas para 3 bingos).
SIMPLES_BARBADA = Faixa(0.60, 0.80, 0.66, 3)
SIMPLES_EQUILIBRADA = Faixa(0.40, 0.595, 0.50, 3)
SIMPLES_ZEBRA = Faixa(0.15, 0.395, 0.25, 3)
SIMPLES_BINGO = Faixa(0.07, 0.145, 1 / 9, 3)
BORDA = 0.35  # uma linha e "da ponta" com esta chance ou menos

# O modelo exagera o quanto um jogo foge do normal do campeonato: no
# backtest (ferramentas/medir_desvio.py, 6.121 jogos, 27/09/2026), de 45% a
# 75% de chance, a linha de gol que esta 4+ pontos ACIMA da taxa da liga
# entregou 3 a 4 pontos a menos do que prometia (e a 4+ abaixo, 3 a mais);
# acima de 75% o efeito some. Essas linhas ficam fora das simples. So as
# familias medidas: mais/menos de gols, ambas marcam e quem nao marca. A
# previsao que sai das odds nao exagera: 4+ pontos acima da liga, entregou
# 0,4 ponto a mais do que prometia, com erro de 0,6 (6.594 linhas, 23/12/2026).
EXAGERO = (0.45, 0.75, 0.04)
MEDIDOS_NO_NORMAL = frozenset({
    "over_0_5", "over_1_5", "over_2_5", "over_3_5", "over_4_5", "under_1_5",
    "under_2_5", "under_3_5", "under_4_5", "btts", "btts_nao", "home_scores",
    "away_scores", "home_clean_sheet", "away_clean_sheet",
})


def _base_da_liga(jogo):
    """
    A taxa de cada mercado na liga: a completa (a previsao na memoria do
    pipeline) ou, no jogos.json, a resumida - com os contrarios derivados.
    """
    if jogo.get("base_completa"):
        return jogo["base_completa"]
    base = dict(jogo.get("base") or {})
    for chave, valor in list(base.items()):
        if valor is None:
            continue
        if chave.startswith("over_"):
            base.setdefault("under_" + chave[5:], 1 - valor)
    if base.get("btts") is not None:
        base.setdefault("btts_nao", 1 - base["btts"])
    if base.get("away_scores") is not None:
        base.setdefault("home_clean_sheet", 1 - base["away_scores"])
    if base.get("home_scores") is not None:
        base.setdefault("away_clean_sheet", 1 - base["home_scores"])
    return base


def _exagerada(jogo, chave, chance):
    """A linha promete mais do que entrega: fora do normal para cima, no meio."""
    if jogo.get("mercado"):
        return False
    base = _base_da_liga(jogo).get(chave)
    minima, maxima, desvio = EXAGERO
    return (chave in MEDIDOS_NO_NORMAL and base is not None
            and minima <= chance < maxima and chance - base >= desvio)


def _familia(chave):
    extra = MERCADOS_DOS_EXTRAS.get(chave)
    return extra[0] if extra else "gols"


def _grupo(chave):
    familia = _familia(chave)
    return next(g for g, familias in GRUPOS.items() if familia in familias)


def _partes_do_jogo(jogo):
    """grupo -> [(chave, chance)] das linhas do jogo que servem numa simples."""
    por_grupo: dict[str, list] = {}
    chaves = list(DE_GOL_NA_SIMPLES) + list(MERCADOS_OFERECIDOS)
    for chave in chaves:
        chance = jogo.get(chave)
        if (isinstance(chance, float) and 0.15 <= chance <= 0.93
                and not _exagerada(jogo, chave, chance)):
            por_grupo.setdefault(_grupo(chave), []).append((chave, chance))
    return por_grupo


def _combos_com_estatisticas(por_grupo, borda):
    """Uma condicao por grupo, pelo menos uma que nao e gol."""
    grupos = list(por_grupo.values())
    for tamanho in (3, 2):
        for escolha in itertools.combinations(grupos, tamanho):
            for partes in itertools.product(*escolha):
                if all(_familia(c) == "gols" for c, _ in partes):
                    continue
                if borda and not any(ch <= BORDA for _, ch in partes):
                    continue
                rapida = math.prod(ch for _, ch in partes)
                for (a, _), (b, _) in itertools.combinations(partes, 2):
                    rapida *= bilhetes.fator_do_par(a, b)
                yield [c for c, _ in partes], rapida


def _combos_so_de_gols(jogo, borda):
    """Ate 3 condicoes de gol de mercados diferentes (chance exata, junta)."""
    opcoes = [(c, jogo[c]) for c in DE_GOL_NA_SIMPLES
              if isinstance(jogo.get(c), float) and 0.15 <= jogo[c] <= 0.93
              and not _exagerada(jogo, c, jogo[c])]
    for tamanho in (3, 2, 1):
        for partes in itertools.combinations(opcoes, tamanho):
            if len({_mercado(c) for c, _ in partes}) < tamanho:
                continue
            if borda and not any(ch <= BORDA for _, ch in partes):
                continue
            yield [c for c, _ in partes], math.prod(ch for _, ch in partes)


def _redundante(jogo, chaves, chance):
    """
    Alguma parte nao muda nada? "Menos de 2.5 + menos de 3.5": a primeira ja
    garante a segunda, e tirar a segunda nao aumenta a chance. Parte assim so
    enfeita o bilhete.
    """
    if len(chaves) < 2:
        return False
    return any(
        bilhetes.chance_conjunta(jogo, chaves[:i] + chaves[i + 1:]) <= chance * 1.02
        for i in range(len(chaves))
    )


def _simples_do_jogo(jogo, faixa, borda, maximo=12):
    """
    As melhores simples do jogo na faixa, da melhor para a pior: (chave,
    chance). A conta rapida (produto x fatores) so descarta o que esta longe;
    as mais promissoras ganham a chance de verdade (bilhetes.chance_conjunta).
    Melhor: menos condicoes, mais delas com odd das casas, mais perto do alvo
    (ate 23/12/2026 a de tres condicoes vinha sempre na frente).
    """
    def ordem(chaves, chance):
        return len(chaves), -_parte_com_odd(jogo, chaves), abs(chance - faixa.alvo)

    por_grupo = _partes_do_jogo(jogo)
    tem_estatisticas = len(por_grupo) >= 2
    geradores = [_combos_com_estatisticas(por_grupo, borda)] \
        if tem_estatisticas else []
    geradores.append(_combos_so_de_gols(jogo, borda))
    saida = []
    for gerador in geradores:
        perto = [
            (chaves, rapida) for chaves, rapida in gerador
            if faixa.minima * 0.7 <= rapida <= faixa.maxima * 1.3
        ]
        perto.sort(key=lambda c: ordem(*c))
        for chaves, _ in perto[:150]:
            chance = bilhetes.chance_conjunta(jogo, chaves)
            if faixa.minima <= chance <= faixa.maxima and not _redundante(
                    jogo, chaves, chance):
                saida.append((ordem(chaves, chance), bilhetes.SEPARADOR.join(chaves),
                              chance))
        if saida:
            break
    saida.sort()
    return [(chave, chance) for _, chave, chance in saida[:maximo]]


def _simples_com_odd(jogo, faixa, usados):
    """
    As simples de um mercado so, dos que a media das odds da direto (vitoria,
    empate, dupla chance, 2.5 gols), da melhor para a pior: (chave, chance).
    Mais perto do alvo, mas variando: cada vez que o mercado ja saiu no dia
    pesa 5 pontos (senao toda zebra seria empate, sempre perto dos 25%).
    """
    if not jogo.get("mercado"):
        return []
    opcoes = [(abs(jogo[c] - faixa.alvo) + 0.05 * usados[c], c, jogo[c])
              for c in MERCADOS_COM_ODD
              if faixa.minima <= (jogo.get(c) or 0) <= faixa.maxima]
    return [(chave, chance) for _, chave, chance in sorted(opcoes)]


# De cada quantos jogos um fica com a simples de estatisticas. Os outros saem
# so com mercado que tem odd das casas, para o dono comparar com o que a casa
# paga (23/12/2026: eram 15 de 67 bilhetes). Nao e multiplo dos quatro niveis:
# senao a de estatisticas cairia sempre no mesmo. As estatisticas seguem medidas
# por familia, com todos os mercados de todos os jogos, nao pelos bilhetes.
UM_DE_ESTATISTICAS_A_CADA = 5
SO_COM_ODD = "Um jogo e um mercado com odd das casas: dá para comparar com a sua."

NIVEIS_DA_SIMPLES = (
    ("Simples barbada", SIMPLES_BARBADA, False,
     "Um jogo, estatísticas diferentes, de 60% a 80% juntas (paga ~1,5x): "
     "o topo da escada."),
    ("Simples equilibrada", SIMPLES_EQUILIBRADA, False,
     "Um jogo, estatísticas diferentes, de 40% a 60% juntas (paga ~2x): "
     "meio a meio, metade cai mesmo com o modelo certo."),
    ("Simples zebra", SIMPLES_ZEBRA, False,
     "Um jogo, estatísticas diferentes, de 15% a 40% juntas (paga 3x a 6x)."),
    ("Simples bingo", SIMPLES_BINGO, True,
     "Um jogo, com pelo menos uma linha da ponta (35% ou menos): "
     "testa as bordas do modelo, de 7x a 14x."),
)


def montar_simples(jogos, agora, usos=None, contagem=None):
    """
    A simples de cada jogo de `jogos` (os do dia), num dos quatro niveis:
    primeiro os que ainda nao chegaram a cota do dia (comum.cota_do_selo: o
    selo atrasado tem cota maior), entre eles o que tem menos simples ate
    ali (e o seguinte, se ele nao couber no jogo) - para cada um chegar logo
    aos 30 que o veredito pede. Nivel que ainda ficou abaixo da cota ganha
    uma segunda volta pelos jogos com vaga. Sempre sem contradizer o que o
    jogo ja tem (Usos). `contagem`: selo -> bilhetes que ele ja tem.

    Quatro de cada cinco jogos (UM_DE_ESTATISTICAS_A_CADA) procuram, no nivel
    da vez, um mercado que tem odd das casas; sem nenhum na faixa (quase
    sempre o bingo), fica a de estatisticas.
    """
    usos = usos or Usos(lambdas=_lambdas(jogos))
    usados: Counter[str] = Counter()
    feitas = {nome: 0 for nome, _, _, _ in NIVEIS_DA_SIMPLES}
    cotas = {nome: cota_do_selo(selo_do_nome(nome), contagem)
             for nome, _, _, _ in NIVEIS_DA_SIMPLES}
    saida = []
    na_ordem = sorted(jogos, key=lambda j: (j["utc_date"], j["fixture_id"]))

    def que_cabe(jogo, opcoes):
        return next((c for c, _ in opcoes if usos.cabe(jogo["fixture_id"], c)), None)

    def uma(jogo, niveis, com_odd):
        for nome, faixa, borda, descricao in niveis:
            escolhida = (que_cabe(jogo, _simples_com_odd(jogo, faixa, usados))
                         if com_odd else None)
            if escolhida:
                usados[escolhida] += 1
                descricao = SO_COM_ODD
            else:
                escolhida = que_cabe(jogo, _simples_do_jogo(jogo, faixa, borda))
            if not escolhida:
                continue
            usos.marcar(jogo["fixture_id"], escolhida)
            feitas[nome] += 1
            confronto = f"{jogo.get('home_short') or jogo['home']} x " \
                        f"{jogo.get('away_short') or jogo['away']}"
            saida.append({
                "nome": f"{nome} · {confronto}",
                "estrategia": nome,
                "tipo": "simples",
                "origem": "automatico",
                "criado_em": _agora_utc(agora),
                "comentario": descricao,
                "valor": VALOR,
                "selecoes": [bilhetes.selecao_de(jogo, escolhida)],
            })
            return

    for i, jogo in enumerate(na_ordem):
        if not usos.disponivel(jogo["fixture_id"]):
            continue
        # Os que nao chegaram a cota, e deles o com menos primeiro; no
        # empate, o rodizio pela ordem do jogo.
        uma(jogo, sorted(
            NIVEIS_DA_SIMPLES,
            key=lambda n: (feitas[n[0]] >= cotas[n[0]], feitas[n[0]],
                           (NIVEIS_DA_SIMPLES.index(n) - i) % len(NIVEIS_DA_SIMPLES)),
        ), com_odd=i % UM_DE_ESTATISTICAS_A_CADA != 0)
    for nivel in NIVEIS_DA_SIMPLES:
        for jogo in na_ordem:
            if feitas[nivel[0]] >= cotas[nivel[0]]:
                break
            if usos.disponivel(jogo["fixture_id"]):
                uma(jogo, [nivel], com_odd=True)
    return saida
