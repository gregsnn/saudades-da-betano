"""
As multiplas do dia: a cota de cada nivel (comum.cota_do_selo) - barbada,
equilibrada e zebra de selecoes soltas (MULTIPLAS_POR_FAIXA), e bingo, uma
estrategia cada, em rodizio (ESTRATEGIAS_ARRISCADAS: favoritos, jogo
travado, chuva de gols, dupla chance, contra a corrente, criar aposta,
margem e handicap, gols de cada time, escanteios, roteiros, cartoes).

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
from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS

# Quantos candidatos entram na busca: ate C(16, 6) = 8.008 combinacoes.
CANDIDATOS = 16


# As multiplas, uma faixa por nivel, cada uma dentro do degrau do nome. Pelo
# menos 2 selecoes: uma so seria uma simples.
BARBADA = Faixa(0.60, 0.80, 0.66, 3, 2)
EQUILIBRADA = Faixa(0.40, 0.595, 0.50, 5, 2)
ZEBRA = Faixa(0.15, 0.395, 0.25, 5, 2)
# Bingo: ate 6 selecoes (a dupla chance, 65% a 80% cada, precisa de 6 para
# 8x); o degrau e menos de 15%, e 14,5% deixa folga para o arredondamento.
ARRISCADA = Faixa(0.07, 0.145, 1 / 9, 6)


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


# As combinacoes do mesmo jogo que a "Criar aposta" tenta, todas decididas
# pelo placar final (a chance sai da tabela de placares, junta).
COMBINACOES_DO_JOGO = [
    ("home_win", "over_2_5"), ("away_win", "over_2_5"),
    ("home_win", "btts"), ("away_win", "btts"),
    ("home_win", "home_clean_sheet"), ("away_win", "away_clean_sheet"),
    ("over_2_5", "btts"),
    ("under_2_5", "home_clean_sheet"), ("under_2_5", "away_clean_sheet"),
    ("home_or_draw", "under_3_5"), ("draw_or_away", "under_3_5"),
    ("home_or_draw", "btts"), ("draw_or_away", "btts"),
    # Com cartao (chance multiplicada: aproximacao, ver bilhetes.chance_conjunta).
    ("over_2_5", "btts", "cartoes_over_1_5"),
    ("over_2_5", "cartoes_over_3_5"), ("btts", "cartoes_over_3_5"),
    ("home_win", "cartoes_over_2_5"), ("away_win", "cartoes_over_2_5"),
    ("over_3_5", "cartoes_over_4_5"), ("under_2_5", "cartoes_under_4_5"),
    ("home_win", "home_clean_sheet", "cartoes_over_4_5"),
]


def _combinacoes(minimo, maximo, preferida=0.48):
    """As combinacoes do mesmo jogo (COMBINACOES_DO_JOGO) que caem na faixa."""
    def escolher(jogo):
        if not jogo.get("lambda_home") or not jogo.get("lambda_away"):
            return []
        opcoes = []
        for pedacos in COMBINACOES_DO_JOGO:
            chance = bilhetes.chance_conjunta(jogo, pedacos)
            if minimo <= chance <= maximo:
                opcoes.append((bilhetes.SEPARADOR.join(pedacos), chance))
        return opcoes
    return Escolha(escolher, preferida)


# --------------------------------------------------------------------------
# Roteiros: uma historia do jogo numa selecao so
# --------------------------------------------------------------------------
#
# Em vez de condicoes soltas, cada roteiro conta como o jogo vai ser - e so
# e oferecido quando o jogo tem o perfil dele (massacre so com favorito
# claro). Quando cai, a revisao diz qual parte da historia o modelo errou
# ("previu jogo pegado, mas sairam 2 cartoes"). A chance e a conjunta: gols
# pela tabela de placares, cartao e escanteio pelo fator medido de como
# andam juntos (bilhetes.chance_conjunta).


def _do_lado(lado, chave):
    """"home_win" do mandante vira "away_win" do visitante, e assim por diante."""
    if lado == "casa":
        return chave
    trocas = {"home_": "away_", "away_": "home_",
              "_casa_": "_fora_", "_fora_": "_casa_",
              "home_or_draw": "draw_or_away", "draw_or_away": "home_or_draw"}
    if chave in trocas:
        return trocas[chave]
    for de, para in trocas.items():
        if de in chave:
            return chave.replace(de, para)
    return chave


def _favorito(jogo, minimo=0.55):
    """"casa" ou "fora" se um lado vence com `minimo` ou mais; senao None."""
    if (jogo.get("home_win") or 0) >= minimo:
        return "casa"
    if (jogo.get("away_win") or 0) >= minimo:
        return "fora"
    return None


# (nome, quando o jogo tem o perfil, partes do lado do favorito)
ROTEIROS = [
    ("Massacre", lambda j: _favorito(j, 0.6),
     ["home_win_by_2", "home_clean_sheet", "escanteios_casa_over_4_5"]),
    ("Favorito controla", lambda j: _favorito(j),
     ["home_win", "under_3_5", "escanteios_casa_over_3_5"]),
    ("Zebra resiste", lambda j: _favorito(j),
     ["draw_or_away", "escanteios_casa_over_4_5"]),
    ("Jogo pegado", lambda j: "casa" if (j.get("under_2_5") or 0) >= 0.5
     and (j.get("cartoes_over_3_5") or 0) >= 0.5 else None,
     ["under_2_5", "cartoes_over_4_5"]),
    ("Jogo aberto", lambda j: "casa" if (j.get("btts") or 0) >= 0.45 else None,
     ["btts", "over_2_5", "escanteios_over_9_5"]),
    ("Duelo equilibrado", lambda j: "casa" if abs(
        (j.get("home_win") or 0) - (j.get("away_win") or 0)) <= 0.1 else None,
     # "Qualquer time por 1 gol" quase nao existe nas casas (27/09/2026):
     # 2 ou 3 gols com ambas marcando conta a mesma historia (1x1, 2x1).
     ["total_2_or_3", "btts", "cartoes_over_3_5"]),
]

# chave composta -> nome do roteiro, para a selecao levar o nome.
NOME_DO_ROTEIRO = {
    bilhetes.SEPARADOR.join(_do_lado(lado, c) for c in partes): nome
    for nome, _, partes in ROTEIROS for lado in ("casa", "fora")
}


def _roteiros(minimo, maximo, preferida):
    def escolher(jogo):
        if not jogo.get("lambda_home") or not jogo.get("lambda_away"):
            return []
        opcoes = []
        for _, perfil, partes in ROTEIROS:
            lado = perfil(jogo)
            if not lado:
                continue
            pedacos = [_do_lado(lado, c) for c in partes]
            chance = bilhetes.chance_conjunta(jogo, pedacos)
            if minimo <= chance <= maximo:
                opcoes.append((bilhetes.SEPARADOR.join(pedacos), chance))
        return opcoes
    return Escolha(escolher, preferida)


# Os mercados de chance alta de um jogo, para as multiplas de selecoes soltas.
DE_CHANCE_ALTA = ("over_0_5", "over_1_5", "under_3_5", "under_4_5",
                  "home_or_draw", "draw_or_away", "no_draw",
                  "home_scores", "away_scores",
                  "home_not_lose_by_2", "away_not_lose_by_2",
                  "home_under_1_5", "away_under_1_5",
                  "escanteios_over_7_5", "cartoes_over_2_5")
# Os niveis das multiplas de selecoes soltas: (nome, o que testa, quais
# mercados servem, faixa). O bingo e o rodizio das ESTRATEGIAS_ARRISCADAS.
MULTIPLAS_POR_FAIXA = [
    ("Múltipla barbada",
     "Duas ou três seleções de 80% a 93%, 60% a 80% juntas (paga ~1,5x): o "
     "topo da escada, onde o modelo tem que acertar quase sempre.",
     _entre(0.80, 0.93, *DE_CHANCE_ALTA, preferida=0.85), BARBADA),
    # Selecoes de 75% a 88%: as de 90% ou mais sao quase certas e ensinam
    # pouco - e quatro delas ainda passariam de 60% juntas.
    ("Múltipla equilibrada",
     "Seleções de 75% a 88% cada, 40% a 60% juntas (paga ~2x): a faixa de "
     "chance alta, onde um erro de calibração passa despercebido.",
     _entre(0.75, 0.88, *DE_CHANCE_ALTA, preferida=0.82), EQUILIBRADA),
    ("Múltipla zebra",
     "Seleções de 50% a 85%, 15% a 40% juntas (paga 3x a 6x): o meio da "
     "escada, com vitória, gols e ambas marcam.",
     _entre(0.50, 0.85, *DE_CHANCE_ALTA, "home_win", "away_win", "over_2_5",
            "under_2_5", "btts", "home_over_1_5", "away_over_1_5",
            "cartoes_over_3_5", "escanteios_over_8_5", preferida=0.65), ZEBRA),
]

ESTRATEGIAS_ARRISCADAS = [
    ("Favoritos", "Quem o modelo vê vencendo, em casa ou fora.",
     _entre(0.5, 0.9, "home_win", "away_win", preferida=0.6)),
    ("Jogo travado", "Poucos gols: menos de 2.5, ou um time que não marca.",
     _entre(0.45, 0.85, "under_2_5", "home_clean_sheet", "away_clean_sheet",
            "under_3_5", "cartoes_under_4_5",
            preferida=0.6)),
    ("Chuva de gols", "Mais de 2.5 gols ou os dois times marcando.",
     _entre(0.45, 0.85, "over_2_5", "btts", "over_3_5", "home_over_1_5",
            "away_over_1_5", "escanteios_over_9_5", preferida=0.52)),
    ("Dupla chance", "Um lado não perde: mais seleções, cada uma mais provável.",
     _entre(0.62, 0.85, "home_or_draw", "draw_or_away", "home_not_lose_by_2",
            "away_not_lose_by_2", preferida=0.7)),
    ("Contra a corrente", "Vitórias possíveis, mas não favoritas.",
     _entre(0.38, 0.5, "home_win", "away_win", preferida=0.45)),
    ("Criar aposta", "Condições do mesmo jogo: gols com a chance conjunta da "
     "tabela de placares; cartão multiplicado (aproximação, marcada).",
     _combinacoes(0.28, 0.6)),
    ("Margem e handicap", "Por quanto: vitória por 2 ou mais, vitória de um lado por "
     "1 gol, 2 ou 3 gols no total.",
     _entre(0.3, 0.85, "home_win_by_2", "away_win_by_2",
            "total_2_or_3", "home_win_by_1", "away_win_by_1",
            "home_not_lose_by_2", "away_not_lose_by_2", preferida=0.5)),
    ("Gols de cada time", "Quanto cada lado marca: 2 ou mais de um, no máximo 1 "
     "do outro.",
     _entre(0.35, 0.75, "home_over_1_5", "away_over_1_5", "home_under_1_5",
            "away_under_1_5", "home_over_2_5", "away_over_2_5", preferida=0.5)),
    ("Escanteios", "Linhas de escanteio, do jogo ou de um time. Estimativa mais "
     "fraca que a de gols: aqui os bilhetes medem o modelo de escanteios.",
     _entre(0.45, 0.8, *[c for c in MERCADOS_DOS_EXTRAS if c.startswith("escanteios")],
            preferida=0.58)),
    ("Roteiros", "Cada seleção conta como o jogo vai ser (massacre, jogo pegado, "
     "jogo aberto...), só onde o jogo tem o perfil. Quando cai, diz qual parte "
     "da história o modelo errou.",
     _roteiros(0.08, 0.6, preferida=0.33)),
    ("Cartões", "Linhas de cartão amarelo, do jogo ou de um time. Estimativa "
     "mais fraca que a de gols: é aqui que os bilhetes medem o modelo de cartões.",
     _entre(0.45, 0.8, "cartoes_over_2_5", "cartoes_over_3_5", "cartoes_over_4_5",
            "cartoes_under_3_5", "cartoes_under_4_5",
            "cartoes_casa_over_1_5", "cartoes_fora_over_1_5", preferida=0.58)),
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
    # Um roteiro sozinho pode chegar a 8x: a simples vale, se for o caso.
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


def _com_roteiro(selecao):
    nome = NOME_DO_ROTEIRO.get(selecao["chave"])
    return {**selecao, "roteiro": nome} if nome else selecao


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
            _com_roteiro(bilhetes.selecao_de(j, chave)) for j, chave, _ in combo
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
