"""
Os bilhetes do dia, montados sozinhos pelo pipeline.

Uma vez por dia, na primeira execucao depois das 6h de Brasilia (e mesmo
que o dia ja tenha bilhetes feitos a mao), saem:

  * UMA SIMPLES POR JOGO do dia - um jogo so, com condicoes de
    estatisticas diferentes (gols, chutes, cartoes, faltas, escanteios...),
    nos quatro niveis da escada; jogo sem essas estatisticas ganha uma
    simples so de gols, com a chance exata da tabela de placares;
  * MULTIPLAS_POR_NIVEL MULTIPLAS de cada nivel: barbada, equilibrada e
    zebra de selecoes soltas, e bingo (uma estrategia cada, em rodizio:
    favoritos, jogo travado, chuva de gols, dupla chance, contra a
    corrente, criar aposta, margem e handicap, gols de cada time,
    escanteios, roteiros, cartoes).

E, com os jogos rolando, os AO VIVO (montar_ao_vivo_se_der): uma simples
por jogo que passa pela janela, e os de varios jogos, ate MAXIMO_AO_VIVO
por dia.

Os niveis sao a escada de nomes (bilhetes.NIVEIS): barbada 60%+,
equilibrada 40% a 60%, zebra 15% a 40%, bingo abaixo de 15%. A faixa de
cada gerador fica dentro do degrau do nome dele - um bilhete nunca sai com
o nome de um nivel e a chance de outro - e cada selo (forma e nivel) mira
MINIMO_POR_SELO bilhetes no dia, para todos chegarem juntos aos 30 do
veredito.

VALOR pontos cada. Ficam no banco (tabela bilhetes_automaticos), com a
hora; a conferencia, a revisao e a banca sao as mesmas dos montados a mao
(modelo/bilhetes.py). Volume e o que faz a medida chegar: com dezenas de
bilhetes por dia, uma estrategia junta 30 conferencias em dias.

A escolha NAO olha a banca: a mistura e fixa. Um gerador que perseguisse a
banca fugiria das arriscadas (perder custa o dobro), e o aprendizado das
pontas acabaria.

Regras:
  * so jogos que comecam depois de 30 minutos da montagem, no dia; nas
    multiplas, confianca alta ou media primeiro (a baixa so completa o
    nivel que nao coube);
  * um jogo entra em ate MAXIMO_POR_JOGO bilhetes do dia, mas nunca com
    selecoes que se contradizem (um bilhete torcendo contra outro) nem com
    o mesmo mercado repetido (Usos);
  * entre as combinacoes que caem na faixa, a com mais mercados diferentes,
    mais confianca alta e mais perto do alvo.
"""

import itertools
import json
import math
from collections import namedtuple
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from modelo import bilhetes
from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS, MERCADOS_OFERECIDOS
from modelo.gols.conferencia import VERIFICADORES

BRASILIA = ZoneInfo("America/Sao_Paulo")
HORA_DE_MONTAR = 6
VALOR = 10.0
FOLGA_ANTES_DO_JOGO = timedelta(minutes=30)

# Quantos bilhetes cada selo (forma e nivel) mira no dia (28/09/2026: eram
# 16 simples equilibradas para 2 multiplas bingo e nenhuma zebra).
MINIMO_POR_SELO = 5
MULTIPLAS_POR_NIVEL = MINIMO_POR_SELO
# Em quantos bilhetes do dia um jogo pode entrar: a simples dele e ate tres
# multiplas - nunca com o mesmo mercado duas vezes (Usos). Eram 3: nos dias
# de 25 a 45 jogos faltava vaga para as 20 multiplas (5 por nivel).
MAXIMO_POR_JOGO = 4
# Quantos candidatos entram na busca: ate C(16, 6) = 8.008 combinacoes.
CANDIDATOS = 16


@dataclass(frozen=True)
class Faixa:
    minima: float
    maxima: float
    alvo: float
    selecoes: int  # no maximo
    pelo_menos: int = 1  # selecoes, no minimo


# As multiplas, uma faixa por nivel, cada uma dentro do degrau do nome. Pelo
# menos 2 selecoes: uma so seria uma simples.
BARBADA = Faixa(0.60, 0.80, 0.66, 3, 2)
EQUILIBRADA = Faixa(0.40, 0.595, 0.50, 5, 2)
ZEBRA = Faixa(0.15, 0.395, 0.25, 5, 2)
# Bingo: ate 6 selecoes (a dupla chance, 65% a 80% cada, precisa de 6 para
# 8x); o degrau e menos de 15%, e 14,5% deixa folga para o arredondamento.
ARRISCADA = Faixa(0.07, 0.145, 1 / 9, 6)


def _entre(minimo, maximo, *chaves, preferida):
    """
    Os mercados do jogo entre `minimo` e `maximo`, todos. `preferida` e a
    chance que a busca procura primeiro: a que, repetida, cai perto do alvo
    do bilhete (tres de 48% dao 11%).
    """
    def escolher(jogo):
        return [(c, jogo[c]) for c in chaves
                if isinstance(jogo.get(c), float) and minimo <= jogo[c] <= maximo]
    escolher.preferida = preferida
    return escolher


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
    escolher.preferida = preferida
    return escolher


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
    escolher.preferida = preferida
    return escolher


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


def _inicio(jogo):
    return datetime.fromisoformat(jogo["utc_date"].replace("Z", "+00:00"))


def _jogos_do_dia(previsoes, dia, agora, confiancas=("alta", "media")):
    """Os jogos do dia que comecam daqui a pelo menos 30 minutos."""
    return [
        j for j in previsoes
        if _inicio(j).astimezone(BRASILIA).date() == dia
        and _inicio(j) > agora + FOLGA_ANTES_DO_JOGO
        and (confiancas is None or j.get("confidence") in confiancas)
    ]


def _mercado(chave):
    """O mercado sem o lado: "home_win" e "away_win" contam como o mesmo."""
    return chave.replace("home_", "").replace("away_", "").replace(
        "_casa", "").replace("_fora", "")


def _melhor_combinacao(candidatos, faixa):
    """
    candidatos: (jogo, chave, chance), varias por jogo. A combinacao, um por
    jogo, com a chance na faixa; entre elas, a com mais mercados diferentes
    e menos repetidos (nada de "2 ou 3 gols" tres vezes), depois mais
    confianca alta (em proporcao), depois mais perto do alvo. None se
    nenhuma cai na faixa.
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
            nota = (diferentes, diferentes - tamanho, altas, -abs(chance - faixa.alvo))
            if nota_melhor is None or nota > nota_melhor:
                melhor, nota_melhor = combo, nota
    return melhor


def _alternados(candidatos, preferida, limite=None):
    """
    Os CANDIDATOS que entram na busca: de cada mercado, os mais perto da
    chance que a estrategia procura, alternando entre os mercados - senao
    os 16 podem ser todos do mesmo ("2 ou 3 gols") e a variedade nem entra.
    """
    por_mercado = {}
    for c in sorted(candidatos, key=lambda c: (abs(c[2] - preferida),
                                               c[0]["fixture_id"], c[1])):
        por_mercado.setdefault(_mercado(c[1]), []).append(c)
    filas = list(por_mercado.values())
    saida = []
    limite = limite or CANDIDATOS
    while len(saida) < limite and any(filas):
        for fila in filas:
            if fila and len(saida) < limite:
                saida.append(fila.pop(0))
    return saida


def _com_roteiro(selecao):
    nome = NOME_DO_ROTEIRO.get(selecao["chave"])
    return {**selecao, "roteiro": nome} if nome else selecao


class Usos:
    """
    Onde cada jogo ja entrou nos bilhetes do dia. Um jogo entra em ate
    `maximo` bilhetes, mas nunca com o mesmo mercado de novo nem com uma
    selecao que contradiz as que ja tem (_contradiz): um bilhete torcendo
    contra o outro no mesmo jogo nao ensina nada. `lambdas`: fixture_id ->
    (gols esperados da casa, do visitante), para checar os mercados de gol
    pela tabela de placares.
    """

    def __init__(self, maximo=MAXIMO_POR_JOGO, lambdas=None):
        self.maximo = maximo
        self.lambdas = lambdas or {}
        self.por_jogo = {}

    def disponivel(self, fixture_id):
        return len(self.por_jogo.get(fixture_id, [])) < self.maximo

    def cabe(self, fixture_id, chave):
        return self.disponivel(fixture_id) and not _contradiz(
            self.lambdas.get(fixture_id), self.por_jogo.get(fixture_id, []), chave)

    def marcar(self, fixture_id, chave):
        self.por_jogo.setdefault(fixture_id, []).append(chave)


def _contradiz(lambdas, existentes, nova):
    """
    A selecao `nova` repete um mercado das `existentes` do mesmo jogo, ou
    nao pode bater junto com elas? Gols: a tabela de placares diz se ha
    placar que satisfaz tudo. Linhas: "mais de" contra "no maximo" da mesma
    estatistica e do mesmo lado.
    """
    novas = set(bilhetes.partes(nova))
    antigas = {p for chave in existentes for p in bilhetes.partes(chave)}
    if novas & antigas:
        return True
    todas = novas | antigas
    de_gol = [c for c in todas if c in VERIFICADORES and c not in MERCADOS_DOS_EXTRAS]
    if lambdas and len(de_gol) > 1 and bilhetes.chance_conjunta(
            {"lambda_home": lambdas[0], "lambda_away": lambdas[1]}, de_gol) < 0.005:
        return True
    for a, b in itertools.permutations(todas, 2):
        ea, eb = MERCADOS_DOS_EXTRAS.get(a), MERCADOS_DOS_EXTRAS.get(b)
        if (ea and eb and ea[:2] == eb[:2] and ea[3] and not eb[3]
                and ea[2] >= eb[2]):
            return True
    return False


def _lambdas(jogos):
    return {j["fixture_id"]: (j["lambda_home"], j["lambda_away"])
            for j in jogos if j.get("lambda_home") and j.get("lambda_away")}


def _agora_utc(agora):
    return agora.astimezone(ZoneInfo("UTC")).isoformat(
        timespec="seconds").replace("+00:00", "Z")


def _um_bilhete(jogos, usos, estrategia, faixa, tipo, nome, agora):
    titulo, descricao, escolher = estrategia
    candidatos = [
        (jogo, chave, chance)
        for jogo in jogos if usos.disponivel(jogo["fixture_id"])
        for chave, chance in escolher(jogo)
        if usos.cabe(jogo["fixture_id"], chave)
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


def montar(previsoes, agora, vereditos=None, ja_no_dia=()):
    """
    Os bilhetes do dia de `agora` (Brasilia), sem gravar nada: as multiplas
    (MULTIPLAS_POR_NIVEL de cada nivel) e uma simples por jogo. `ja_no_dia`:
    as selecoes que o dia ja tem (os bilhetes feitos a mao), para nada
    contradizer nem repetir.
    """
    dia = agora.astimezone(BRASILIA).date()
    jogos = _jogos_do_dia(previsoes, dia, agora)
    todos = _jogos_do_dia(previsoes, dia, agora, confiancas=None)
    # As multiplas usam ate MAXIMO_POR_JOGO - 1 vagas de cada jogo: a ultima
    # fica para a simples dele.
    usos = Usos(maximo=MAXIMO_POR_JOGO - 1, lambdas=_lambdas(todos))
    for selecao in ja_no_dia:
        usos.marcar(selecao["fixture_id"], selecao["chave"])

    def um(estrategia, faixa, tipo, nome):
        # Confianca alta ou media primeiro; a baixa so se o nivel nao coube.
        return (_um_bilhete(jogos, usos, estrategia, faixa, tipo, nome, agora)
                or _um_bilhete(todos, usos, estrategia, faixa, tipo, nome, agora))

    # Uma de cada nivel por rodada: se as vagas dos jogos acabarem, faltam
    # igual em todos, em vez de um nivel levar tudo.
    multiplas, feitas, vezes = [], {}, {}
    rodizio = _em_rodizio(dia, vereditos)
    for _ in range(MULTIPLAS_POR_NIVEL):
        for nome, descricao, escolher, faixa in MULTIPLAS_POR_FAIXA:
            numero = feitas.get(nome, 0) + 1
            b = um((nome, descricao, escolher), faixa, "segura", f"{nome} {numero}")
            if b:
                multiplas.append(b)
                feitas[nome] = numero
        # O bingo: a proxima estrategia do rodizio que couber.
        for _ in range(len(rodizio)):
            estrategia = rodizio.pop(0)
            rodizio.append(estrategia)
            vez = vezes.get(estrategia[0], 0) + 1
            nome = estrategia[0] if vez == 1 else f"{estrategia[0]} {vez}"
            b = um(estrategia, ARRISCADA, "arriscada", nome)
            if b:
                multiplas.append(b)
                vezes[estrategia[0]] = vez
                break
    usos.maximo = MAXIMO_POR_JOGO
    return multiplas + montar_simples(todos, agora, usos)


def montar_se_for_a_hora(previsoes, db_path, agora, pasta=bilhetes.PASTA):
    """
    Monta e grava os bilhetes do dia, se ja passou das 6h e o dia ainda nao
    tem os automaticos (os ao vivo e os feitos a mao nao contam). Devolve os
    montados.
    """
    local = agora.astimezone(BRASILIA)
    dia = local.date().isoformat()
    if local.hour < HORA_DE_MONTAR:
        return []
    do_dia = bilhetes.ler_do_banco(db_path, dia)
    if any(b.get("tipo") != "ao_vivo" for b in do_dia):
        return []
    arquivo = pasta / f"{dia}.json"
    feitos_a_mao = (json.loads(arquivo.read_text(encoding="utf-8"))
                    if arquivo.exists() else [])
    ja_no_dia = [s for b in feitos_a_mao + do_dia for s in b["selecoes"]]
    # O que os bilhetes ja ensinaram ordena o rodizio das arriscadas.
    feitos = bilhetes.conferir(bilhetes.ler(pasta) + bilhetes.ler_do_banco(db_path),
                               db_path)
    vereditos = {e["estrategia"]: e["veredito"]
                 for e in bilhetes.por_estrategia(feitos)}
    novos = montar(previsoes, agora, vereditos, ja_no_dia)
    bilhetes.gravar_no_banco(db_path, dia, novos, acrescentar=True)
    return novos


def resumo_para_o_log(novos):
    linhas = []
    for b in novos:
        chance = b.get("chance") or math.prod(s["prob"] for s in b["selecoes"])
        linhas.append(f"  {b['nome']} ({b['tipo']}): {len(b['selecoes'])} seleções, "
                      f"{chance:.1%} ({1 / chance:.1f}x)")
    return "\n".join(linhas) or "  nenhum bilhete coube na faixa hoje"


# --------------------------------------------------------------------------
# Os ao vivo
# --------------------------------------------------------------------------
#
# Ate tres simples por jogo, uma em cada MOMENTO: no 1o tempo (gols ate o
# intervalo, mais cartao, escanteio, chute...), no comeco do 2o e na reta
# final (os do jogo inteiro). O pipeline leve (atualizar_ao_vivo.py) passa
# de 30 em 30 minutos e, a cada vez, monta a do momento em que cada jogo
# esta, se ele ainda nao tem - alternando SEGURA e BINGO. A chance e a de
# agora - do minuto, do placar e do que ja saiu (modelo.ao_vivo) - e o
# mercado e conferido como os outros. Testa o modelo com o jogo andando, que
# nenhum outro bilhete mede.
#
# As vagas dos ao vivo sao so deles: um jogo que ja esta na simples e em
# duas multiplas de antes do jogo ainda ganha os seus (ate 27/09/2026 as
# tres vagas do dia eram as mesmas, e o ao vivo quase nunca cabia). E ao
# vivo pode ir contra o que se apostou antes do jogo: com o placar novo,
# mudar de lado e justamente o que o bilhete mede.

# Barbada e zebra: os mesmos degraus da escada de nomes (bilhetes.RENOMEADOS).
# Os niveis do ao vivo (a escada de nomes): em cada jogo, o que tem menos
# bilhetes no dia (simples e de varios jogos juntos, pelo selo), e os outros
# se ele nao couber - como nas simples. Os de varios jogos: um mercado de
# cada jogo rolando, a chance e o produto (jogos diferentes nao dependem um
# do outro).
NIVEIS_AO_VIVO = (
    ("Ao vivo barbada", Faixa(0.60, 0.85, 0.70, 1)),
    ("Ao vivo equilibrada", Faixa(0.40, 0.595, 0.50, 1)),
    ("Ao vivo zebra", Faixa(0.15, 0.395, 0.25, 1)),
    ("Ao vivo bingo", Faixa(0.07, 0.145, 0.11, 1)),
)
MULTIPLAS_AO_VIVO_POR_LEITURA = 2
MULTIPLAS_AO_VIVO_NO_DIA = 20
Momento = namedtuple("Momento", "nome minimo maximo primeiro_tempo")
# As janelas tem ~25 a 30 minutos de jogo: com uma leitura a cada 30, cada
# jogo passa por cada uma pelo menos uma vez. Nada antes dos 12' (o jogo
# ainda nao disse nada) nem depois dos 86' (quase decidido).
MOMENTOS = (
    Momento("1º tempo", 12, 42, True),
    Momento("2º tempo", 50, 70, False),
    Momento("Reta final", 71, 86, False),
)
# O empate e o mercado mais fragil (qualquer gol derruba): so na reta final.
EMPATE_SO_DEPOIS_DE = 60
MAXIMO_AO_VIVO = 80
RODANDO = ("IN_PLAY", "PAUSED")


def momento_do_minuto(minuto):
    """O MOMENTO em que o jogo esta, ou None (fora das janelas, intervalo)."""
    if minuto is None:
        return None
    return next((m for m in MOMENTOS if m.minimo <= minuto <= m.maximo), None)


def _momento_da_selecao(selecao):
    """O momento de uma selecao ao vivo ja montada (as antigas, pelo minuto)."""
    ao_vivo = selecao.get("ao_vivo") or {}
    if ao_vivo.get("momento"):
        return ao_vivo["momento"]
    momento = momento_do_minuto(ao_vivo.get("minuto"))
    return momento.nome if momento else None


def _selecao_ao_vivo(fixture_id, previsto, partida, chave, chance, contagens,
                     momento):
    minuto = partida["minute"]
    placar = [partida["score"]["fullTime"]["home"] or 0,
              partida["score"]["fullTime"]["away"] or 0]
    rotulo = bilhetes.FRASES.get(chave, chave).format(
        casa=previsto["casa"], fora=previsto["fora"])
    texto = f"aos {minuto}', {placar[0]}x{placar[1]}"
    extra = MERCADOS_DOS_EXTRAS.get(chave)
    if extra and extra[0] in contagens:
        familia, quem, _, _ = extra
        par = contagens[familia]
        ja = {"total": par[0] + par[1], "casa": par[0], "fora": par[1]}[quem]
        texto += f", {ja} até agora"
    return {
        "fixture_id": fixture_id,
        "chave": chave,
        "jogo": f"{previsto['casa']} x {previsto['fora']}",
        "liga": previsto["liga"],
        "inicio": previsto["data"],
        "mercado": f"{rotulo} ({texto})",
        "prob": round(chance, 4),
        "escudos": [
            (previsto.get("escudos") or [None, None])[0]
            or (partida.get("homeTeam") or {}).get("crest") or None,
            (previsto.get("escudos") or [None, None])[1]
            or (partida.get("awayTeam") or {}).get("crest") or None,
        ],
        # Montada com o jogo rolando: nao e anulada por ser depois do inicio.
        "ao_vivo": {"minuto": minuto, "placar": placar, "momento": momento.nome},
    }


def _chances_ao_vivo(partida, previsto, medias, detalhe, momento=None):
    """
    (chave -> chance agora, contagens) de um jogo rolando. No 1o tempo, os
    gols sao os do 1o tempo; depois, os do jogo inteiro. Cartao, escanteio,
    chute, falta e defesa, sempre os do jogo inteiro.
    """
    from modelo import ao_vivo

    placar = partida["score"]["fullTime"]
    minuto = partida["minute"]
    momento = momento or momento_do_minuto(minuto)
    gols_casa, gols_fora = placar["home"] or 0, placar["away"] or 0
    media = medias.get(previsto["liga"])
    chances = ao_vivo.probabilidades(
        previsto["lambda_casa"], previsto["lambda_fora"], minuto,
        gols_casa, gols_fora, media)
    chaves = [c for _, _, c in ao_vivo.MERCADOS_AO_VIVO]
    # No 1o tempo, os gols ate o intervalo JUNTO dos do jogo inteiro: so os
    # do 1o tempo ficam todos entre 20% e 55% cedo no jogo, e a barbada (60%+)
    # nunca cabia (28/09/2026: os quatro primeiros ao vivo sairam ousados).
    if momento and momento.primeiro_tempo:
        do_primeiro = ao_vivo.chances_do_primeiro_tempo(
            previsto["lambda_casa"], previsto["lambda_fora"], minuto,
            gols_casa, gols_fora, media)
        chances.update(do_primeiro)
        chaves = list(do_primeiro) + chaves
    contagens = ao_vivo.contagens(detalhe or {})
    chances.update(ao_vivo.chances_dos_extras(previsto.get("extras") or {}, minuto,
                                              contagens))
    saida = {}
    for chave in chaves + list(MERCADOS_OFERECIDOS):
        if chave == "draw" and minuto < EMPATE_SO_DEPOIS_DE:
            continue
        if isinstance(chances.get(chave), float):
            saida[chave] = chances[chave]
    return saida, contagens


def _opcoes_ao_vivo(partida, chances, faixa, usos):
    return [
        (chave, chance) for chave, chance in chances.items()
        if faixa.minima <= chance <= faixa.maxima
        and (usos is None or usos.cabe(partida["id"], chave))
    ]


def _mais_perto(opcoes, alvo, usados_no_dia):
    """
    A opcao mais perto do alvo, mas variando: cada vez que o mercado ja saiu
    no ao vivo do dia pesa 5 pontos (28/09/2026: os quatro primeiros foram
    todos "mais de 1.5 no 1o tempo").
    """
    usados = usados_no_dia or {}
    return min(opcoes, key=lambda o: (abs(o[1] - alvo) + 0.05 * usados.get(o[0], 0),
                                      o[0]))


def montar_ao_vivo(partida, previsto, medias, agora, detalhe=None, numero=1,
                   usos=None, niveis=NIVEIS_AO_VIVO, usados_no_dia=None):
    """
    A simples ao vivo de um jogo rolando no momento em que ele esta, ou
    None: o primeiro nivel de `niveis` que couber (quem chama poe na frente o
    que tem menos no dia). A selecao mais perto do alvo da faixa.
    """
    minuto = partida.get("minute")
    momento = momento_do_minuto(minuto)
    if (partida.get("status") not in RODANDO or momento is None
            or not previsto or not previsto.get("lambda_casa")):
        return None
    chances, contagens = _chances_ao_vivo(partida, previsto, medias, detalhe,
                                          momento)
    for nome, faixa in niveis:
        opcoes = _opcoes_ao_vivo(partida, chances, faixa, usos)
        if not opcoes:
            continue
        chave, chance = _mais_perto(opcoes, faixa.alvo, usados_no_dia)
        return {
            "nome": f"Ao vivo {numero} · {momento.nome} · "
                    f"{previsto['casa']} x {previsto['fora']}",
            "estrategia": nome,
            "tipo": "ao_vivo",
            "origem": "automatico",
            "criado_em": _agora_utc(agora),
            "comentario": "Montado com o jogo rolando: a chance é a do minuto, do "
                          "placar e do que já saiu de cartão, escanteio e chute.",
            "valor": VALOR,
            "selecoes": [_selecao_ao_vivo(partida["id"], previsto, partida, chave,
                                          chance, contagens, momento)],
        }
    return None


def _em_ordem_de_uso(niveis, bilhetes_do_dia):
    """
    Os niveis do com menos bilhetes no dia para o com mais - contados pelo
    selo (a chance), nao pelo nome: os gravados antes de 28/09/2026 tem nome
    de outra escada.
    """
    contagem = {nome: 0 for nome, _ in niveis}
    for b in bilhetes_do_dia:
        chance = math.prod(s["prob"] for s in b["selecoes"])
        nome = "Ao vivo " + bilhetes.nivel_de(chance)
        if nome in contagem:
            contagem[nome] += 1
    return sorted(niveis, key=lambda n: contagem[n[0]])


def montar_multipla_ao_vivo(jogos, agora, numero, niveis, usos, usados_no_dia):
    """
    Um bilhete ao vivo de varios jogos: um mercado de cada (2 ou 3 jogos,
    cada um no momento em que esta), com a chance de cada parte mirando a
    raiz do alvo do nivel. `jogos`: (partida, previsto, chances, contagens).
    None se nenhum nivel couber.
    """
    for tamanho in (3, 2):
        if len(jogos) < tamanho:
            continue
        escolhidos = jogos[:tamanho]
        for nome, faixa in niveis:
            alvo = faixa.alvo ** (1 / tamanho)
            partes = []
            for partida, previsto, chances, contagens in escolhidos:
                # Cada parte perto do alvo dela, dentro de uma folga larga: o
                # que decide e o produto cair na faixa do nivel.
                opcoes = [(c, ch) for c, ch in chances.items()
                          if 0.08 <= ch <= 0.95 and usos.cabe(partida["id"], c)]
                if not opcoes:
                    break
                chave, chance = _mais_perto(opcoes, alvo, usados_no_dia)
                partes.append((partida, previsto, chave, chance, contagens))
            if len(partes) < tamanho:
                continue
            produto = math.prod(ch for _, _, _, ch, _ in partes)
            if not faixa.minima <= produto <= faixa.maxima:
                continue
            jogos_nomes = " + ".join(f"{p['casa']} x {p['fora']}"
                                     for _, p, _, _, _ in partes)
            return {
                "nome": f"Ao vivo {numero} · {jogos_nomes}",
                "estrategia": nome,
                "tipo": "ao_vivo",
                "origem": "automatico",
                "criado_em": _agora_utc(agora),
                "comentario": "Vários jogos rolando, um mercado de cada: a chance é "
                              "o produto (jogos diferentes não dependem um do outro).",
                "valor": VALOR,
                "selecoes": [
                    _selecao_ao_vivo(partida["id"], previsto, partida, chave, chance,
                                     contagens, momento_do_minuto(partida["minute"]))
                    for partida, previsto, chave, chance, contagens in partes
                ],
            }
    return None


def montar_ao_vivo_se_der(partidas, db_path, agora, pasta=bilhetes.PASTA,
                          detalhar=None):
    """
    Monta e grava os ao vivo dos jogos rolando: a simples de cada jogo que
    ainda nao tem a do momento em que esta, e ate
    MULTIPLAS_AO_VIVO_POR_LEITURA de varios jogos (um mercado de cada) - tudo
    ate MAXIMO_AO_VIVO no dia. `detalhar(partida)`: o detalhe ao vivo do
    FotMob (lances e estatisticas) - sem ele, so mercados de gol. Devolve a
    lista dos montados.
    """
    from modelo import banco

    dia = agora.astimezone(BRASILIA).date().isoformat()
    do_dia = bilhetes.ler_do_banco(db_path, dia)
    arquivo = pasta / f"{dia}.json"
    if arquivo.exists():
        do_dia += json.loads(arquivo.read_text(encoding="utf-8"))
    ao_vivo_do_dia = [b for b in do_dia if b.get("tipo") == "ao_vivo"]
    vagas = MAXIMO_AO_VIVO - len(ao_vivo_do_dia)
    if vagas <= 0:
        return []
    simples_do_dia = [b for b in ao_vivo_do_dia if len(b["selecoes"]) == 1]
    varios_do_dia = [b for b in ao_vivo_do_dia if len(b["selecoes"]) > 1]
    # So a simples conta para "este jogo ja tem o do momento": um jogo que
    # entrou num de varios ainda ganha a sua.
    feitos = {(s["fixture_id"], _momento_da_selecao(s))
              for b in simples_do_dia for s in b["selecoes"]}
    na_janela = [p for p in partidas
                 if p.get("status") in RODANDO and momento_do_minuto(p.get("minute"))]
    previstos = banco.previsoes_dos_jogos(db_path, [p["id"] for p in na_janela])
    na_janela = [p for p in na_janela if p["id"] in previstos
                 and previstos[p["id"]].get("lambda_casa")]
    # As vagas e os mercados ja usados, so entre os ao vivo do jogo: sem
    # repetir mercado.
    usos = Usos(maximo=len(MOMENTOS) + MULTIPLAS_AO_VIVO_NO_DIA)
    for b in ao_vivo_do_dia:
        for s in b["selecoes"]:
            usos.marcar(s["fixture_id"], s["chave"])
    medias = {
        liga: banco.media_de_gols_da_liga(db_path, liga)
        for liga in {v["liga"] for v in previstos.values()}
    }
    detalhes = {}

    def detalhe_de(partida):
        if partida["id"] not in detalhes:
            detalhes[partida["id"]] = None
            if detalhar:
                try:
                    detalhes[partida["id"]] = detalhar(partida)
                except Exception as erro:  # FotMob fora: segue so com gols
                    print(f"  (sem detalhe ao vivo de {partida['id']}: {erro})")
        return detalhes[partida["id"]]

    def usados_ate_aqui():
        usados = {}
        for b in ao_vivo_do_dia + novos:
            for s in b["selecoes"]:
                usados[s["chave"]] = usados.get(s["chave"], 0) + 1
        return usados

    novos = []
    for partida in na_janela:
        momento = momento_do_minuto(partida["minute"])
        if len(novos) >= vagas or (partida["id"], momento.nome) in feitos:
            continue
        bilhete = montar_ao_vivo(
            partida, previstos[partida["id"]], medias, agora, detalhe_de(partida),
            numero=len(ao_vivo_do_dia) + len(novos) + 1, usos=usos,
            niveis=_em_ordem_de_uso(NIVEIS_AO_VIVO, ao_vivo_do_dia + novos),
            usados_no_dia=usados_ate_aqui())
        if bilhete:
            selecao = bilhete["selecoes"][0]
            usos.marcar(selecao["fixture_id"], selecao["chave"])
            novos.append(bilhete)

    # Os de varios jogos: cada jogo em um so por leitura, os que estao na
    # janela ha menos tempo primeiro.
    livres = list(na_janela)
    feitos_varios = [b for b in novos if len(b["selecoes"]) > 1]
    while (len(livres) >= 2 and len(novos) < vagas
           and len(feitos_varios) < MULTIPLAS_AO_VIVO_POR_LEITURA
           and len(varios_do_dia) + len(feitos_varios) < MULTIPLAS_AO_VIVO_NO_DIA):
        jogos = []
        for partida in livres:
            chances, contagens = _chances_ao_vivo(
                partida, previstos[partida["id"]], medias, detalhe_de(partida))
            jogos.append((partida, previstos[partida["id"]], chances, contagens))
        bilhete = montar_multipla_ao_vivo(
            jogos, agora, len(ao_vivo_do_dia) + len(novos) + 1,
            _em_ordem_de_uso(NIVEIS_AO_VIVO, ao_vivo_do_dia + novos),
            usos, usados_ate_aqui())
        if not bilhete:
            break
        usados = {s["fixture_id"] for s in bilhete["selecoes"]}
        for s in bilhete["selecoes"]:
            usos.marcar(s["fixture_id"], s["chave"])
        livres = [p for p in livres if p["id"] not in usados]
        novos.append(bilhete)
        feitos_varios.append(bilhete)
    if novos:
        bilhetes.gravar_no_banco(db_path, dia, novos, acrescentar=True)
    return novos


# --------------------------------------------------------------------------
# A simples de cada jogo: um jogo, varias estatisticas
# --------------------------------------------------------------------------
#
# Todo jogo do dia ganha a sua simples, alternando SEGURA (45% a 60%
# juntas) e BINGO (pelo menos uma linha da ponta, 35% ou menos, pagando de
# 8x a 10x), com condicoes de estatisticas diferentes: gols, chutes, chutes
# no gol, defesas, cartoes, faltas, escanteios.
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
# familias medidas: mais/menos de gols, ambas marcam e quem nao marca.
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
    por_grupo = {}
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
    """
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
        perto.sort(key=lambda c: (-len(c[0]), abs(c[1] - faixa.alvo)))
        for chaves, _ in perto[:150]:
            chance = bilhetes.chance_conjunta(jogo, chaves)
            if faixa.minima <= chance <= faixa.maxima and not _redundante(
                    jogo, chaves, chance):
                saida.append((bilhetes.SEPARADOR.join(chaves), chance, len(chaves)))
        if saida:
            break
    saida.sort(key=lambda c: (-c[2], abs(c[1] - faixa.alvo), c[0]))
    return [(chave, chance) for chave, chance, _ in saida[:maximo]]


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


def montar_simples(jogos, agora, usos=None):
    """
    A simples de cada jogo de `jogos` (os do dia), num dos quatro niveis:
    o que tem menos simples no dia ate ali (e o seguinte, se ele nao couber
    no jogo) - para os quatro andarem juntos e cada um chegar logo aos 30
    que o veredito pede. Nivel que ainda ficou abaixo de MINIMO_POR_SELO
    ganha uma segunda volta pelos jogos com vaga. Sempre sem contradizer o
    que o jogo ja tem (Usos).
    """
    usos = usos or Usos(lambdas=_lambdas(jogos))
    feitas = {nome: 0 for nome, _, _, _ in NIVEIS_DA_SIMPLES}
    saida = []
    na_ordem = sorted(jogos, key=lambda j: (j["utc_date"], j["fixture_id"]))

    def uma(jogo, niveis):
        for nome, faixa, borda, descricao in niveis:
            escolhida = next(
                (c for c, _ in _simples_do_jogo(jogo, faixa, borda)
                 if usos.cabe(jogo["fixture_id"], c)), None)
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
        # O com menos primeiro; no empate, o rodizio pela ordem do jogo.
        uma(jogo, sorted(
            NIVEIS_DA_SIMPLES,
            key=lambda n: (feitas[n[0]],
                           (NIVEIS_DA_SIMPLES.index(n) - i) % len(NIVEIS_DA_SIMPLES)),
        ))
    for nivel in NIVEIS_DA_SIMPLES:
        for jogo in na_ordem:
            if feitas[nivel[0]] >= MINIMO_POR_SELO:
                break
            if usos.disponivel(jogo["fixture_id"]):
                uma(jogo, [nivel])
    return saida
