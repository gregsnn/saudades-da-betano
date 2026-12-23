"""
A simples de cada jogo do dia: um mercado so, dos quatro do app (total de gols
e vitoria, no jogo e no 1o tempo), num dos quatro niveis da escada - o que tem
menos simples no dia ate ali.

Ate 23/12/2026 juntava condicoes de estatisticas diferentes (chutes, cartoes,
escanteios); o dono tirou esses mercados porque a casa paga mal neles.
"""

from collections import Counter

from modelo import bilhetes
from modelo.bilhetes_automaticos.comum import (
    VALOR,
    Faixa,
    Usos,
    _agora_utc,
    _parte_com_odd,
    cota_do_selo,
    selo_do_nome,
)
from modelo.mercados_do_app import DE_BILHETE

# Os quatro degraus da escada de nomes. Bingo: menos de 15% (era 10% a
# 12,5%, estreita demais: o jogo nao achava combinacao, caia na equilibrada,
# e em 27/09/2026 foram 14 equilibradas para 3 bingos).
SIMPLES_BARBADA = Faixa(0.60, 0.80, 0.66, 1)
SIMPLES_EQUILIBRADA = Faixa(0.40, 0.595, 0.50, 1)
SIMPLES_ZEBRA = Faixa(0.15, 0.395, 0.25, 1)
SIMPLES_BINGO = Faixa(0.07, 0.145, 1 / 9, 1)

# O modelo exagera o quanto um jogo foge do normal do campeonato: no
# backtest (ferramentas/medir_desvio.py, 6.121 jogos, 27/09/2026), de 45% a
# 75% de chance, a linha de gol que esta 4+ pontos ACIMA da taxa da liga
# entregou 3 a 4 pontos a menos do que prometia (e a 4+ abaixo, 3 a mais);
# acima de 75% o efeito some. Essas linhas ficam fora dos bilhetes. So as
# familias medidas: mais e menos de gols no jogo. A previsao que sai das odds
# nao exagera: 4+ pontos acima da liga, entregou 0,4 ponto a mais do que
# prometia, com erro de 0,6 (6.594 linhas, 23/12/2026).
EXAGERO = (0.45, 0.75, 0.04)


def _base_da_liga(jogo):
    """
    A taxa de cada mercado na liga: a completa (a previsao na memoria do
    pipeline) ou, no jogos.json, a resumida - com o "menos de" derivado.
    """
    if jogo.get("base_completa"):
        return jogo["base_completa"]
    base = dict(jogo.get("base") or {})
    for chave, valor in list(base.items()):
        if valor is not None and chave.startswith("over_"):
            base.setdefault("under_" + chave[5:], 1 - valor)
    return base


def _exagerada(jogo, chave, chance):
    """A linha promete mais do que entrega: fora do normal para cima, no meio."""
    if jogo.get("mercado") or not chave.startswith(("over_", "under_")):
        return False
    base = _base_da_liga(jogo).get(chave)
    minima, maxima, desvio = EXAGERO
    return base is not None and minima <= chance < maxima and chance - base >= desvio


def _simples_do_jogo(jogo, faixa, usados):
    """
    As simples do jogo na faixa, da melhor para a pior: (chave, chance). Mais
    perto do alvo, mas variando: cada vez que o mercado ja saiu no dia pesa 5
    pontos. O que tem odd das casas (da para comparar com o preco) leva 15 de
    vantagem.
    """
    opcoes = [
        (abs(jogo[c] - faixa.alvo) + 0.05 * usados[c]
         - 0.15 * _parte_com_odd(jogo, [c]),
         c, jogo[c])
        for c in DE_BILHETE
        if faixa.minima <= (jogo.get(c) or 0) <= faixa.maxima
        and not _exagerada(jogo, c, jogo[c])
    ]
    return [(chave, chance) for _, chave, chance in sorted(opcoes)]


NIVEIS_DA_SIMPLES = (
    ("Simples barbada", SIMPLES_BARBADA,
     "Um jogo e um mercado, de 60% a 80% (paga ~1,5x)."),
    ("Simples equilibrada", SIMPLES_EQUILIBRADA,
     "Um jogo e um mercado, de 40% a 60% (paga ~2x): no meio, onde se vê se o "
     "modelo está calibrado."),
    ("Simples zebra", SIMPLES_ZEBRA,
     "Um jogo e um mercado, de 15% a 40% (paga 3x a 6x)."),
    ("Simples bingo", SIMPLES_BINGO,
     "Um jogo e um mercado de menos de 15% (paga 7x ou mais)."),
)


def montar_simples(jogos, agora, usos=None, contagem=None):
    """
    A simples de cada jogo: o nivel com menos simples no dia ate ali que
    couber no jogo - os quatro andam juntos (uma so simples por jogo, entao
    nivel que nao cabe num jogo recupera nos proximos). O nivel que ja fez a
    cota do dia (comum.cota_do_selo) da a vez: os outros chegam mais rapido
    aos 30 que o veredito pede. Nivel que ainda ficou abaixo da cota ganha
    uma segunda volta pelos jogos com vaga. Sempre sem contradizer o que o
    jogo ja tem (Usos). `contagem`: selo -> bilhetes que ele ja tem.
    """
    usos = usos or Usos()
    usados: Counter[str] = Counter()
    feitas = {nome: 0 for nome, *_ in NIVEIS_DA_SIMPLES}
    cotas = {nome: cota_do_selo(selo_do_nome(nome), contagem)
             for nome, *_ in NIVEIS_DA_SIMPLES}
    saida = []
    na_ordem = sorted(jogos, key=lambda j: (j["utc_date"], j["fixture_id"]))

    def uma(jogo, niveis):
        for nome, faixa, descricao in niveis:
            escolhida = next(
                (c for c, _ in _simples_do_jogo(jogo, faixa, usados)
                 if usos.cabe(jogo["fixture_id"], c)), None)
            if not escolhida:
                continue
            usados[escolhida] += 1
            usos.marcar(jogo["fixture_id"], escolhida)
            feitas[nome] += 1
            casa = jogo.get("home_short") or jogo["home"]
            fora = jogo.get("away_short") or jogo["away"]
            saida.append({
                "nome": f"{nome} · {casa} x {fora}",
                "estrategia": nome,
                "tipo": "simples",
                "origem": "automatico",
                "criado_em": _agora_utc(agora),
                "comentario": descricao,
                "valor": VALOR,
                "selecoes": [bilhetes.selecao_de(jogo, escolhida)],
            })
            return True
        return False

    for i, jogo in enumerate(na_ordem):
        # Os que ja fizeram a cota do dia vao para o fim; entre os outros, o
        # que tem menos no dia. Empate: gira jogo a jogo, para o primeiro do
        # dia nao ser sempre o mesmo nivel.
        uma(jogo, sorted(
            NIVEIS_DA_SIMPLES,
            key=lambda n: (feitas[n[0]] >= cotas[n[0]], feitas[n[0]],
                           (NIVEIS_DA_SIMPLES.index(n) - i) % len(NIVEIS_DA_SIMPLES)),
        ))
    for nivel in NIVEIS_DA_SIMPLES:
        for jogo in na_ordem:
            if feitas[nivel[0]] >= cotas[nivel[0]]:
                break
            if usos.disponivel(jogo["fixture_id"]):
                uma(jogo, [nivel])
    return saida
