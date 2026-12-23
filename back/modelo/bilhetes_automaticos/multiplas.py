"""
As multiplas do dia: a cota de cada nivel (comum.cota_do_selo) - barbada,
equilibrada e zebra (MULTIPLAS_POR_FAIXA), e bingo, uma estrategia cada, em
rodizio (ESTRATEGIAS_ARRISCADAS). So os quatro mercados do app
(modelo/mercados_do_app.py): total de gols e vitoria, no jogo e no 1o tempo.

Um jogo por selecao; entre as combinacoes que caem na faixa, a sem mercado
repetido, a mais curta, a com mais mercados que tem odd das casas, mais
confianca alta e mais perto do alvo.
"""

import itertools
import math

from modelo import bilhetes
from modelo.bilhetes_automaticos.comum import (
    VALOR,
    Faixa,
    _agora_utc,
    _mercado,
    _parte_com_odd,
    cota_do_selo,
    selo_do_nome,
)
from modelo.bilhetes_automaticos.simples import _exagerada
from modelo.mercados_do_app import (
    DE_BILHETE,
    GOLS_NO_1T,
    VITORIA,
    VITORIA_NO_1T,
)

# Quantos candidatos entram na busca: ate C(16, 6) = 8.008 combinacoes.
CANDIDATOS = 16


# As multiplas, uma faixa por nivel, cada uma dentro do degrau do nome. Pelo
# menos 2 selecoes: uma so seria uma simples.
BARBADA = Faixa(0.60, 0.80, 0.66, 3, 2)
EQUILIBRADA = Faixa(0.40, 0.595, 0.50, 5, 2)
ZEBRA = Faixa(0.15, 0.395, 0.25, 5, 2)
# Bingo: o degrau e menos de 15%, e 14,5% deixa folga para o arredondamento.
ARRISCADA = Faixa(0.07, 0.145, 1 / 9, 6, 2)


class Escolha:
    """
    Quais mercados de um jogo servem a uma estrategia: chamada com o jogo,
    devolve [(chave, chance)]. `preferida` e a chance que a busca procura
    primeiro: a que, repetida, cai perto do alvo do bilhete.
    """

    def __init__(self, escolher, preferida):
        self.escolher = escolher
        self.preferida = preferida

    def __call__(self, jogo):
        return self.escolher(jogo)


def _entre(minimo, maximo, *chaves, preferida):
    """
    Os mercados do jogo entre `minimo` e `maximo`, todos. `preferida` e a
    chance que a busca procura primeiro: a que, repetida, cai perto do alvo
    do bilhete (tres de 48% dao 11%).
    """
    def escolher(jogo):
        return [(c, jogo[c]) for c in chaves
                if isinstance(jogo.get(c), float) and minimo <= jogo[c] <= maximo]
    return Escolha(escolher, preferida)


# Os niveis das multiplas de selecoes soltas: (nome, o que testa, quais
# mercados servem, faixa). O bingo e o rodizio das ESTRATEGIAS_ARRISCADAS.
MULTIPLAS_POR_FAIXA = [
    ("Múltipla barbada",
     "Duas ou três seleções de 78% a 93%, 60% a 80% juntas (paga ~1,5x): o "
     "topo da escada, onde o modelo tem que acertar quase sempre.",
     _entre(0.78, 0.93, *DE_BILHETE, preferida=0.85), BARBADA),
    # Selecoes de ate 88%: as de 90% ou mais sao quase certas e ensinam
    # pouco - e quatro delas ainda passariam de 60% juntas.
    ("Múltipla equilibrada",
     "Seleções de 63% a 88% cada, 40% a 60% juntas (paga ~2x): a faixa de "
     "chance alta, onde um erro de calibração passa despercebido.",
     _entre(0.63, 0.88, *DE_BILHETE, preferida=0.72), EQUILIBRADA),
    ("Múltipla zebra",
     "Seleções de 45% a 85%, 15% a 40% juntas (paga 3x a 6x): o meio da "
     "escada.",
     _entre(0.45, 0.85, *DE_BILHETE, preferida=0.55), ZEBRA),
]

ESTRATEGIAS_ARRISCADAS = [
    ("Favoritos", "Quem o modelo vê vencendo, em casa ou fora.",
     _entre(0.5, 0.9, *VITORIA, preferida=0.6)),
    ("Jogo travado", "Poucos gols, no jogo ou no 1º tempo.",
     _entre(0.45, 0.85, "under_2_5", "under_3_5", "ht_under_1_5",
            preferida=0.6)),
    ("Chuva de gols", "Muitos gols, no jogo ou no 1º tempo.",
     _entre(0.38, 0.85, "over_2_5", "over_3_5", "ht_over_1_5", preferida=0.52)),
    ("Contra a corrente", "Vitórias possíveis, mas não favoritas.",
     _entre(0.33, 0.5, *VITORIA, preferida=0.42)),
    ("Gols no 1º tempo", "Mais ou menos gols até o intervalo.",
     _entre(0.3, 0.8, *GOLS_NO_1T, preferida=0.55)),
    ("Na frente no intervalo", "Quem vai para o intervalo vencendo.",
     _entre(0.3, 0.7, *VITORIA_NO_1T, preferida=0.45)),
]


def _melhor_combinacao(candidatos, faixa):
    """
    candidatos: (jogo, chave, chance), varias por jogo. A combinacao, um por
    jogo, com a chance na faixa; entre elas, a com menos mercados repetidos
    (nada de "2 ou 3 gols" tres vezes), a mais curta, a com mais mercados que
    tem odd das casas, a com mais confianca alta (os dois em proporcao) e a
    mais perto do alvo. None se nenhuma cai na faixa.

    Ate 23/12/2026 contava os mercados diferentes, e o bilhete comprido
    ganhava sempre (4,3 selecoes na equilibrada). Cada selecao a mais soma o
    erro do modelo e, na casa, a margem.
    """
    melhor, nota_melhor = None, None
    for tamanho in range(faixa.pelo_menos, faixa.selecoes + 1):
        for combo in itertools.combinations(candidatos, tamanho):
            if len({c[0]["fixture_id"] for c in combo}) < tamanho:
                continue
            chance = math.prod(c[2] for c in combo)
            if not faixa.minima <= chance <= faixa.maxima:
                continue
            diferentes = len({_mercado(c[1]) for c in combo})
            # Proporcao, nao contagem: contar premiaria bilhete comprido.
            altas = sum(c[0]["confidence"] == "alta" for c in combo) / tamanho
            com_odd = sum(_parte_com_odd(c[0], bilhetes.partes(c[1]))
                          for c in combo) / tamanho
            nota = (diferentes - tamanho, -tamanho, com_odd, altas,
                    -abs(chance - faixa.alvo))
            if nota_melhor is None or nota > nota_melhor:
                melhor, nota_melhor = combo, nota
    return melhor


def _alternados(candidatos, preferida, limite=None):
    """
    Os CANDIDATOS que entram na busca: de cada mercado, os que tem odd das
    casas e os mais perto da chance que a estrategia procura, alternando
    entre os mercados - senao os 16 podem ser todos do mesmo ("2 ou 3 gols")
    e a variedade nem entra.
    """
    por_mercado: dict[str, list] = {}
    for c in sorted(candidatos, key=lambda c: (
            -_parte_com_odd(c[0], bilhetes.partes(c[1])), abs(c[2] - preferida),
            c[0]["fixture_id"], c[1])):
        por_mercado.setdefault(_mercado(c[1]), []).append(c)
    filas = list(por_mercado.values())
    saida: list = []
    limite = limite or CANDIDATOS
    while len(saida) < limite and any(filas):
        for fila in filas:
            if fila and len(saida) < limite:
                saida.append(fila.pop(0))
    return saida


def _um_bilhete(jogos, usos, estrategia, faixa, tipo, nome, agora, so_com_odd=False):
    """
    O melhor bilhete da estrategia com as vagas que sobraram, ou None.
    `so_com_odd`: toda selecao num mercado com odd das casas.
    """
    titulo, descricao, escolher = estrategia
    candidatos = [
        (jogo, chave, chance)
        for jogo in jogos if usos.disponivel(jogo["fixture_id"])
        for chave, chance in escolher(jogo)
        # A linha que promete mais do que entrega (simples._exagerada) tambem
        # fica fora das pernas: a multipla multiplica o exagero.
        if usos.cabe(jogo["fixture_id"], chave)
        and not _exagerada(jogo, chave, chance)
        and (not so_com_odd or _parte_com_odd(jogo, bilhetes.partes(chave)) == 1)
    ]
    combo = _melhor_combinacao(_alternados(candidatos, escolher.preferida), faixa)
    if not combo:
        return None
    for jogo, chave, _ in combo:
        usos.marcar(jogo["fixture_id"], chave)
    return {
        "nome": nome,
        "estrategia": titulo,
        "tipo": tipo,
        "origem": "automatico",
        "criado_em": _agora_utc(agora),
        "comentario": descricao,
        "valor": VALOR,
        "selecoes": [
            bilhetes.selecao_de(j, chave) for j, chave, _ in combo
        ],
    }


def _em_rodizio(dia, vereditos=None):
    """
    As arriscadas numa ordem que gira a cada dia: todas acabam testadas.
    Com `vereditos` (estrategia -> veredito, bilhetes.por_estrategia), as
    "acima" do esperado vao na frente e as "abaixo" para o fim - sem sumir:
    continuam sendo testadas, so com menos vez. Antes de 30 bilhetes
    conferidos, nenhuma e julgada (bilhetes.MINIMO_PARA_JULGAR).
    """
    giro = dia.toordinal() % len(ESTRATEGIAS_ARRISCADAS)
    ordem = ESTRATEGIAS_ARRISCADAS[giro:] + ESTRATEGIAS_ARRISCADAS[:giro]
    vereditos = vereditos or {}
    prioridade = {"acima": 0, "abaixo": 2}
    return sorted(ordem, key=lambda e: prioridade.get(vereditos.get(e[0]), 1))


def montar_multiplas(jogos, todos, usos, dia, agora, vereditos=None, contagem=None):
    """
    As multiplas do dia: uma de cada nivel por rodada, ate a cota de cada um
    (comum.cota_do_selo: o selo atrasado leva mais rodadas) - se as vagas
    dos jogos acabarem, faltam igual nos que ainda estao na rodada, em vez de
    um nivel levar tudo. `jogos`: os de confianca alta ou media, que vem
    primeiro; `todos` so completa o nivel que nao coube com eles.
    `contagem`: selo -> bilhetes que ele ja tem.
    """
    def um(estrategia, faixa, tipo, nome):
        return (_um_bilhete(jogos, usos, estrategia, faixa, tipo, nome, agora)
                or _um_bilhete(todos, usos, estrategia, faixa, tipo, nome, agora))

    multiplas: list[dict] = []
    feitas: dict[str, int] = {}
    vezes: dict[str, int] = {}
    rodizio = _em_rodizio(dia, vereditos)
    cotas = {nome: cota_do_selo(selo_do_nome(nome), contagem)
             for nome, *_ in MULTIPLAS_POR_FAIXA}
    cota_do_bingo = cota_do_selo("múltipla · bingo", contagem)
    for rodada in range(max(*cotas.values(), cota_do_bingo)):
        for nome, descricao, escolher, faixa in MULTIPLAS_POR_FAIXA:
            if rodada >= cotas[nome]:
                continue
            numero = feitas.get(nome, 0) + 1
            # Primeiro so com mercado que tem odd das casas: e o bilhete que da
            # para comparar com o que a casa paga. Nao coube, vale qualquer um.
            estrategia = (nome, descricao, escolher)
            b = (_um_bilhete(jogos, usos, estrategia, faixa, "segura",
                             f"{nome} {numero}", agora, so_com_odd=True)
                 or um(estrategia, faixa, "segura", f"{nome} {numero}"))
            if b:
                multiplas.append(b)
                feitas[nome] = numero
        # O bingo: a proxima estrategia do rodizio que couber.
        for _ in range(len(rodizio) if rodada < cota_do_bingo else 0):
            estrategia = rodizio.pop(0)
            rodizio.append(estrategia)
            vez = vezes.get(estrategia[0], 0) + 1
            nome = estrategia[0] if vez == 1 else f"{estrategia[0]} {vez}"
            b = um(estrategia, ARRISCADA, "arriscada", nome)
            if b:
                multiplas.append(b)
                vezes[estrategia[0]] = vez
                break
    return multiplas
