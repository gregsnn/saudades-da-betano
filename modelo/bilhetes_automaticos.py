"""
Os bilhetes do dia, montados sozinhos pelo pipeline.

Uma vez por dia, na primeira execucao depois das 6h de Brasilia, se o dia
ainda nao tem bilhete nenhum (nem montado a mao), saem dois tipos:

  * SEGURAS (1 ou 2): selecoes de 75% a 88%, chance combinada de 45% a
    60% - pagam perto de 2x e batem com frequencia. Testam a faixa de
    chance alta, onde um erro de calibracao passa despercebido.
  * ARRISCADAS (2 ou 3): de 8x a 10x (chance de 10% a 12,5%), uma
    estrategia cada - favoritos, jogo travado, chuva de gols, dupla chance,
    contra a corrente, criar aposta, margem e handicap, gols de cada time,
    escanteios, cartoes. Elas se revezam dia a dia, para todas serem
    testadas.

De 3 a 5 no total, VALOR pontos cada. Ficam no banco (tabela
bilhetes_automaticos), com a hora; a conferencia, a revisao e a banca sao
as mesmas dos montados a mao (modelo/bilhetes.py).

A escolha NAO olha a banca: a mistura de seguras e arriscadas e fixa. Um
gerador que perseguisse a banca fugiria das arriscadas (perder custa o
dobro), e o aprendizado das pontas acabaria.

Regras:
  * so jogos que comecam depois de 30 minutos da montagem, no dia;
  * so confianca alta ou media (a baixa e amostra pequena demais);
  * cada jogo entra em um bilhete so no dia: nada de um bilhete torcer
    contra o outro, e os bilhetes ficam independentes entre si;
  * entre as combinacoes que caem na faixa, a com mais jogos de confianca
    alta e mais perto do alvo.
"""

import itertools
import json
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from modelo import bilhetes
from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS

BRASILIA = ZoneInfo("America/Sao_Paulo")
HORA_DE_MONTAR = 6
VALOR = 10.0
FOLGA_ANTES_DO_JOGO = timedelta(minutes=30)
SEGURAS, ARRISCADAS = 2, 3

# Dia cheio (campeonatos rolando): com pelo menos esta quantidade de jogos
# elegiveis, o volume sobe - mais arriscadas, a simples segura e a de borda
# de cada campeonato (ate LIGAS_COM_SIMPLES) e cada jogo podendo entrar em
# ate 2 bilhetes, em grupos diferentes (Usos). Em data FIFA fica o dia
# normal: 2 seguras, 3 arriscadas, 2 simples. Volume e o que faz a medida
# chegar: com 20 bilhetes por dia, uma estrategia junta 30 conferencias em
# semanas, nao em meses.
DIA_CHEIO = 40
ARRISCADAS_NO_DIA_CHEIO = 5
LIGAS_COM_SIMPLES = 8
# Quantos candidatos entram na busca: ate C(16, 6) = 8.008 combinacoes.
CANDIDATOS = 16


@dataclass(frozen=True)
class Faixa:
    minima: float
    maxima: float
    alvo: float
    selecoes: int  # no maximo


# Selecoes de 75% a 88%: as de 90% ou mais (mais de 0.5 gol...) sao quase
# certas e ensinam pouco - e quatro delas ainda passariam de 60% juntas.
SEGURA = Faixa(0.45, 0.60, 0.52, 5)
# Ate 6 selecoes: a dupla chance (65% a 80% cada) precisa de 6 para 8x.
ARRISCADA = Faixa(0.10, 0.125, 1 / 9, 6)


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
     ["decided_by_1", "btts", "cartoes_over_3_5"]),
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


# (nome, o que ela testa, quais mercados de um jogo servem)
BASE_FIRME = ("Segura", "Seleções de 75% ou mais: a faixa de chance alta, "
              "onde um erro de calibração passa despercebido.",
              _entre(0.75, 0.88, "over_0_5", "over_1_5", "under_3_5", "under_4_5",
                     "home_or_draw", "draw_or_away", "no_draw",
                     "home_scores", "away_scores",
                     "home_not_lose_by_2", "away_not_lose_by_2",
                     "home_under_1_5", "away_under_1_5",
                     "escanteios_over_7_5", "cartoes_over_2_5", preferida=0.82))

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
    ("Margem e handicap", "Por quanto: vitória por 2 ou mais, jogo decidido por "
     "1 gol, 2 ou 3 gols no total.",
     _entre(0.3, 0.85, "home_win_by_2", "away_win_by_2", "decided_by_1",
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


def _jogos_do_dia(previsoes, dia, agora):
    return [
        j for j in previsoes
        if _inicio(j).astimezone(BRASILIA).date() == dia
        and _inicio(j) > agora + FOLGA_ANTES_DO_JOGO
        and j.get("confidence") in ("alta", "media")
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
    for tamanho in range(1, faixa.selecoes + 1):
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
    `maximo` bilhetes, e cada vez num grupo de estatistica diferente
    (GRUPOS: ataque, disciplina, bola parada): um jogo numa multipla de gols
    ainda cabe numa simples de cartao e escanteio, mas nao noutra de gols -
    dois bilhetes torcendo pela mesma coisa (ou contra) nao ensinam o dobro.
    """

    def __init__(self, maximo=1):
        self.maximo = maximo
        self.por_jogo = {}

    def livres(self, fixture_id):
        """Os grupos em que o jogo ainda pode entrar (vazio se esgotou)."""
        atual = self.por_jogo.get(fixture_id, [])
        if len(atual) >= self.maximo:
            return set()
        return set(GRUPOS) - set().union(*atual) if atual else set(GRUPOS)

    def cabe(self, fixture_id, chave):
        return _grupos(chave) <= self.livres(fixture_id)

    def marcar(self, fixture_id, chave):
        self.por_jogo.setdefault(fixture_id, []).append(_grupos(chave))


def _grupos(chave):
    return {_grupo(parte) for parte in bilhetes.partes(chave)}


def _um_bilhete(jogos, usos, estrategia, faixa, tipo, nome, agora):
    titulo, descricao, escolher = estrategia
    candidatos = [
        (jogo, chave, chance)
        for jogo in jogos if usos.livres(jogo["fixture_id"])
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
        "criado_em": agora.astimezone(ZoneInfo("UTC")).isoformat(
            timespec="seconds").replace("+00:00", "Z"),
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


def montar(previsoes, agora, vereditos=None):
    """
    Os bilhetes do dia de `agora` (Brasilia), sem gravar nada. O volume sai
    do tamanho do dia: com DIA_CHEIO jogos elegiveis ou mais, mais
    arriscadas, simples por campeonato e jogo em ate 2 bilhetes.
    """
    dia = agora.astimezone(BRASILIA).date()
    jogos = _jogos_do_dia(previsoes, dia, agora)
    cheio = len(jogos) >= DIA_CHEIO
    usos = Usos(maximo=2 if cheio else 1)
    arriscadas_no_dia = ARRISCADAS_NO_DIA_CHEIO if cheio else ARRISCADAS
    seguras, arriscadas = [], []
    for i in range(SEGURAS):
        nome = "Segura" if SEGURAS == 1 else f"Segura {i + 1}"
        b = _um_bilhete(jogos, usos, BASE_FIRME, SEGURA, "segura", nome, agora)
        if b:
            seguras.append(b)
    for estrategia in _em_rodizio(dia, vereditos):
        if len(arriscadas) >= arriscadas_no_dia:
            break
        b = _um_bilhete(jogos, usos, estrategia, ARRISCADA, "arriscada",
                        estrategia[0], agora)
        if b:
            arriscadas.append(b)
    if len(seguras) == 1:
        seguras[0]["nome"] = "Segura"
    if not cheio:
        return seguras + arriscadas + montar_simples(previsoes, agora, usos)
    # Dia cheio: a simples segura e a de borda de cada campeonato, dos que
    # tem mais jogos - cada liga testada nas estatisticas que ela tem.
    por_liga = {}
    for jogo in jogos:
        por_liga[jogo["league"]] = por_liga.get(jogo["league"], 0) + 1
    ligas = sorted(por_liga, key=lambda liga: (-por_liga[liga], liga))
    simples = []
    for liga in ligas[:LIGAS_COM_SIMPLES]:
        simples += montar_simples(previsoes, agora, usos, liga=liga)
    return seguras + arriscadas + simples


def montar_se_for_a_hora(previsoes, db_path, agora, pasta=bilhetes.PASTA):
    """
    Monta e grava os bilhetes do dia, se ja passou das 6h e o dia ainda nao
    tem nenhum (nem automatico, nem feito a mao). Devolve os montados.
    """
    local = agora.astimezone(BRASILIA)
    dia = local.date().isoformat()
    if local.hour < HORA_DE_MONTAR:
        return []
    # O ao vivo (que pode sair de madrugada) nao conta: e a parte.
    ja_tem = [b for b in bilhetes.ler_do_banco(db_path, dia)
              if b.get("tipo") != "ao_vivo"]
    if (pasta / f"{dia}.json").exists() or ja_tem:
        return []
    # O que os bilhetes ja ensinaram ordena o rodizio das arriscadas.
    feitos = bilhetes.conferir(bilhetes.ler(pasta) + bilhetes.ler_do_banco(db_path),
                               db_path)
    vereditos = {e["estrategia"]: e["veredito"]
                 for e in bilhetes.por_estrategia(feitos)}
    novos = montar(previsoes, agora, vereditos)
    bilhetes.gravar_no_banco(db_path, dia, novos)
    return novos


def resumo_para_o_log(novos):
    linhas = []
    for b in novos:
        chance = math.prod(s["prob"] for s in b["selecoes"])
        linhas.append(f"  {b['nome']} ({b['tipo']}): {len(b['selecoes'])} seleções, "
                      f"{chance:.1%} ({1 / chance:.1f}x)")
    return "\n".join(linhas) or "  nenhum bilhete coube na faixa hoje"


# --------------------------------------------------------------------------
# O bilhete ao vivo
# --------------------------------------------------------------------------
#
# Ate MAXIMO_AO_VIVO por dia, cada um com jogos que os outros ao vivo do dia
# nao usaram, e com pelo menos INTERVALO_ENTRE_AO_VIVO entre eles: o
# pipeline leve (atualizar_ao_vivo.py) passa de 30 em 30 minutos e monta
# quando algum jogo previsto esta entre os minutos MINUTO_MINIMO e
# MINUTO_MAXIMO. A chance de cada selecao e a de agora - do minuto, do
# placar e do que ja saiu de cartao, escanteio, chute, falta e defesa
# (modelo.ao_vivo) - e o mercado e de fim de jogo, conferido como os outros.
# Testa o modelo com o jogo andando, que nenhum outro bilhete mede. Paga de
# 3x a 5x: meio caminho entre as seguras e as arriscadas.

AO_VIVO = Faixa(0.20, 0.34, 0.25, 4)
# A partir dos 35': antes disso o jogo contou quase nada, e o bilhete "ao
# vivo" testaria so a previsao de antes do jogo (27/09/2026: empate aos 17'
# com 0x0, gol no minuto seguinte). Ate os 80', para ainda haver jogo.
MINUTO_MINIMO, MINUTO_MAXIMO = 35, 80
# O empate e o mercado mais fragil (qualquer gol derruba): so na reta final.
EMPATE_SO_DEPOIS_DE = 60
MAXIMO_AO_VIVO = 3
INTERVALO_ENTRE_AO_VIVO = timedelta(minutes=45)
RODANDO = ("IN_PLAY", "PAUSED")


def _contagens_ao_vivo(detalhe):
    """
    familia -> (casa, fora) do que ja saiu, do detalhe do FotMob
    (fonte_fotmob.ao_vivo). Amarelos pelos lances, como a conferencia.
    """
    numeros = detalhe.get("estatisticas") or {}
    contagens = {
        familia: tuple(numeros[familia])
        for familia in ("escanteios", "chutes", "chutes_no_gol", "faltas", "defesas")
        if numeros.get(familia)
    }
    lances = detalhe.get("lances")
    if lances is not None:
        contagens["cartoes"] = tuple(
            sum(x["tipo"] == "amarelo" and x["lado"] == lado for x in lances)
            for lado in ("casa", "fora")
        )
    return contagens


def _selecao_ao_vivo(fixture_id, previsto, partida, chave, chance, contagens):
    minuto = partida["minute"]
    placar = [partida["score"]["fullTime"]["home"] or 0,
              partida["score"]["fullTime"]["away"] or 0]
    rotulo = bilhetes.FRASES.get(chave, chave).format(
        casa=previsto["casa"], fora=previsto["fora"])
    momento = f"aos {minuto}', {placar[0]}x{placar[1]}"
    extra = MERCADOS_DOS_EXTRAS.get(chave)
    if extra and extra[0] in contagens:
        familia, quem, _, _ = extra
        par = contagens[familia]
        ja = {"total": par[0] + par[1], "casa": par[0], "fora": par[1]}[quem]
        momento += f", {ja} até agora"
    return {
        "fixture_id": fixture_id,
        "chave": chave,
        "jogo": f"{previsto['casa']} x {previsto['fora']}",
        "liga": previsto["liga"],
        "inicio": previsto["data"],
        "mercado": f"{rotulo} ({momento})",
        "prob": round(chance, 4),
        # Montada com o jogo rolando: nao e anulada por ser depois do inicio.
        "ao_vivo": {"minuto": minuto, "placar": placar},
    }


def montar_ao_vivo(partidas, previstos, medias, agora, detalhes=None, numero=1,
                   usos=None):
    """
    Um bilhete ao vivo, ou None. `partidas`: as do dia (com minuto e placar);
    `previstos`: fixture_id -> previsao do banco (banco.previsoes_dos_jogos,
    com as medias dos extras); `medias`: liga -> media de gols; `detalhes`:
    fixture_id -> o detalhe ao vivo do FotMob (lances e estatisticas).
    """
    from modelo import ao_vivo

    detalhes = detalhes or {}
    candidatos, contexto = [], {}
    for partida in partidas:
        previsto = previstos.get(partida["id"])
        minuto = partida.get("minute")
        if (partida.get("status") not in RODANDO or not previsto or minuto is None
                or not MINUTO_MINIMO <= minuto <= MINUTO_MAXIMO
                or not previsto.get("lambda_casa")):
            continue
        placar = partida["score"]["fullTime"]
        chances = ao_vivo.probabilidades(
            previsto["lambda_casa"], previsto["lambda_fora"], minuto,
            placar["home"] or 0, placar["away"] or 0, medias.get(previsto["liga"]),
        )
        contagens = _contagens_ao_vivo(detalhes.get(partida["id"]) or {})
        chances.update(ao_vivo.chances_dos_extras(
            previsto.get("extras") or {}, minuto, contagens))
        contexto[partida["id"]] = (partida, previsto, contagens)
        jogo = {"fixture_id": partida["id"], "confidence": "alta"}
        chaves = [c for _, _, c in ao_vivo.MERCADOS_AO_VIVO] + list(MERCADOS_DOS_EXTRAS)
        for chave in chaves:
            if chave == "draw" and minuto < EMPATE_SO_DEPOIS_DE:
                continue
            if usos and not usos.cabe(partida["id"], chave):
                continue
            chance = chances.get(chave)
            if chance is not None and 0.2 <= chance <= 0.85:
                candidatos.append((jogo, chave, chance))
    if not candidatos:
        return None
    # Alternando entre mercados (gols, cartoes, escanteios, chutes...), perto
    # de 40%: com um jogo so, a simples tem de estar entre 20% e 34%, e com
    # dois, duas de uns 50% - a busca precisa ver as duas pontas.
    combo = _melhor_combinacao(_alternados(candidatos, 0.4, limite=24), AO_VIVO)
    if not combo:
        return None
    nome = "Ao vivo" if numero == 1 else f"Ao vivo {numero}"
    return {
        "nome": nome,
        "estrategia": "Ao vivo",
        "tipo": "ao_vivo",
        "origem": "automatico",
        "criado_em": agora.astimezone(ZoneInfo("UTC")).isoformat(
            timespec="seconds").replace("+00:00", "Z"),
        "comentario": "Montado com os jogos rolando: a chance é a do minuto, do "
                      "placar e do que já saiu de cartão, escanteio e chute.",
        "valor": VALOR,
        "selecoes": [
            _selecao_ao_vivo(jogo["fixture_id"], contexto[jogo["fixture_id"]][1],
                             contexto[jogo["fixture_id"]][0], chave, chance,
                             contexto[jogo["fixture_id"]][2])
            for jogo, chave, chance in combo
        ],
    }


def montar_ao_vivo_se_der(partidas, db_path, agora, pasta=bilhetes.PASTA,
                          detalhar=None):
    """
    Monta e grava um bilhete ao vivo, se o dia ainda nao tem MAXIMO_AO_VIVO,
    o ultimo foi ha INTERVALO_ENTRE_AO_VIVO ou mais, e der. Jogo de outro
    ao vivo do dia fica de fora; nos pre-jogo, vale a regra dos grupos
    (Usos). `detalhar(fixture_id)`: o detalhe ao vivo do FotMob (lances e
    estatisticas) - sem ele, so mercados de gol.
    """
    from modelo import banco

    dia = agora.astimezone(BRASILIA).date().isoformat()
    do_dia = bilhetes.ler_do_banco(db_path, dia)
    arquivo = pasta / f"{dia}.json"
    if arquivo.exists():
        do_dia += json.loads(arquivo.read_text(encoding="utf-8"))
    ao_vivo_do_dia = [b for b in do_dia if b.get("tipo") == "ao_vivo"]
    if len(ao_vivo_do_dia) >= MAXIMO_AO_VIVO:
        return None
    ultimo = max((b["criado_em"] for b in ao_vivo_do_dia), default=None)
    if ultimo and agora - datetime.fromisoformat(ultimo.replace("Z", "+00:00")) \
            < INTERVALO_ENTRE_AO_VIVO:
        return None
    ja_ao_vivo = {s["fixture_id"] for b in ao_vivo_do_dia for s in b["selecoes"]}
    usos = Usos(maximo=2)
    for b in do_dia:
        for s in b["selecoes"]:
            usos.marcar(s["fixture_id"], s["chave"])
    partidas = [p for p in partidas
                if p["id"] not in ja_ao_vivo and usos.livres(p["id"])]
    previstos = banco.previsoes_dos_jogos(db_path, [p["id"] for p in partidas])
    medias = {
        liga: banco.media_de_gols_da_liga(db_path, liga)
        for liga in {p["liga"] for p in previstos.values()}
    }
    detalhes = {}
    if detalhar:
        for p in partidas:
            if (p["id"] in previstos and p.get("status") in RODANDO
                    and MINUTO_MINIMO <= (p.get("minute") or 0) <= MINUTO_MAXIMO):
                try:
                    detalhes[p["id"]] = detalhar(p["id"])
                except Exception as erro:  # FotMob fora: segue so com gols
                    print(f"  (sem detalhe ao vivo de {p['id']}: {erro})")
    bilhete = montar_ao_vivo(partidas, previstos, medias, agora, detalhes,
                             numero=len(ao_vivo_do_dia) + 1, usos=usos)
    if bilhete:
        bilhetes.gravar_no_banco(db_path, dia, [bilhete], acrescentar=True)
    return bilhete


# --------------------------------------------------------------------------
# As duas simples do dia: um jogo, varias estatisticas
# --------------------------------------------------------------------------
#
# Alem das multiplas, duas simples por dia - um jogo so, com condicoes de
# estatisticas diferentes (gols, chutes, chutes no gol, defesas, cartoes,
# faltas, escanteios): uma SEGURA (45% a 60% juntas) e uma de BORDA (com
# pelo menos uma linha da ponta, 35% ou menos, pagando de 8x a 10x).
#
# No maximo uma condicao de cada grupo. Os grupos sao os que andam muito
# juntos, medido em ferramentas/medir_correlacoes.py: chute no gol e
# defesa (o goleiro so defende o que vai no gol), chute e gol; cartao e
# falta. Entre grupos a dependencia e pequena e o fator medido de cada par
# corrige; dentro do grupo, juntar tres coisas seria confiar demais numa
# correcao feita par a par.

GRUPOS = {
    "ataque": {"gols", "chutes", "chutes_no_gol", "defesas"},
    "disciplina": {"cartoes", "faltas"},
    "bola parada": {"escanteios"},
}
DE_GOL_NA_SIMPLES = ("over_1_5", "over_2_5", "over_3_5", "under_2_5", "under_3_5",
                     "btts", "home_clean_sheet", "away_clean_sheet", "home_win",
                     "away_win", "home_or_draw",
                     "draw_or_away", "home_over_1_5", "away_over_1_5")
SIMPLES_SEGURA = Faixa(0.45, 0.60, 0.52, 3)
SIMPLES_DE_BORDA = Faixa(0.10, 0.125, 1 / 9, 3)
BORDA = 0.35  # uma linha e "da ponta" com esta chance ou menos


def _familia(chave):
    extra = MERCADOS_DOS_EXTRAS.get(chave)
    return extra[0] if extra else "gols"


def _grupo(chave):
    familia = _familia(chave)
    return next(g for g, familias in GRUPOS.items() if familia in familias)


def _partes_do_jogo(jogo, livres=None):
    """
    grupo -> [(chave, chance)] das linhas do jogo que servem numa simples,
    so dos grupos `livres` (os que o jogo ainda nao usou no dia).
    """
    por_grupo = {}
    chaves = list(DE_GOL_NA_SIMPLES) + list(MERCADOS_DOS_EXTRAS)
    for chave in chaves:
        chance = jogo.get(chave)
        grupo = _grupo(chave)
        if livres is not None and grupo not in livres:
            continue
        if isinstance(chance, float) and 0.15 <= chance <= 0.93:
            por_grupo.setdefault(grupo, []).append((chave, chance))
    return por_grupo


def _melhor_simples(jogo, faixa, borda, livres=None):
    """(chave composta, chance) da melhor simples do jogo, ou None."""
    por_grupo = _partes_do_jogo(jogo, livres)
    if len(por_grupo) < 2:
        return None
    melhor, nota_melhor = None, None
    grupos = list(por_grupo.values())
    for tamanho in (3, 2):
        for escolha in itertools.combinations(grupos, tamanho):
            for partes in itertools.product(*escolha):
                chaves = [c for c, _ in partes]
                # Pelo menos uma estatistica que nao e gol: e o ponto da simples.
                if all(_familia(c) == "gols" for c in chaves):
                    continue
                if borda and not any(ch <= BORDA for _, ch in partes):
                    continue
                # Conta rapida (produto x fatores) so para descartar o que
                # esta longe; a que vale e a de verdade, logo abaixo.
                rapida = math.prod(ch for _, ch in partes)
                for (a, _), (b, _) in itertools.combinations(partes, 2):
                    rapida *= bilhetes.fator_do_par(a, b)
                if not faixa.minima * 0.7 <= rapida <= faixa.maxima * 1.3:
                    continue
                chance = bilhetes.chance_conjunta(jogo, chaves)
                if not faixa.minima <= chance <= faixa.maxima:
                    continue
                nota = (tamanho, -abs(chance - faixa.alvo))
                if nota_melhor is None or nota > nota_melhor:
                    melhor, nota_melhor = (chaves, chance), nota
    if not melhor:
        return None
    return bilhetes.SEPARADOR.join(melhor[0]), melhor[1]


def montar_simples(previsoes, agora, usos=None, liga=None):
    """
    A simples segura e a de borda do dia (as que couberem), cada uma num
    jogo diferente, nos grupos que cada jogo ainda tem livres (Usos). Com
    `liga`, so jogos dela - e o nome leva o campeonato.
    """
    dia = agora.astimezone(BRASILIA).date()
    usos = usos or Usos()
    saida = []
    for nome, faixa, borda, descricao in (
        ("Simples segura", SIMPLES_SEGURA, False,
         "Um jogo, estatísticas diferentes, de 45% a 60% juntas."),
        ("Simples de borda", SIMPLES_DE_BORDA, True,
         "Um jogo, com pelo menos uma linha da ponta (35% ou menos): "
         "testa as bordas do modelo, de 8x a 10x."),
    ):
        melhores = []
        for jogo in _jogos_do_dia(previsoes, dia, agora):
            livres = usos.livres(jogo["fixture_id"])
            if not livres or (liga and jogo["league"] != liga):
                continue
            achado = _melhor_simples(jogo, faixa, borda, livres)
            if achado:
                partes = len(bilhetes.partes(achado[0]))
                nota = (partes, jogo["confidence"] == "alta",
                        -abs(achado[1] - faixa.alvo))
                melhores.append((nota, jogo, achado[0]))
        if not melhores:
            continue
        _, jogo, chave = max(melhores, key=lambda m: (m[0], -m[1]["fixture_id"]))
        usos.marcar(jogo["fixture_id"], chave)
        saida.append({
            "nome": f"{nome} · {jogo.get('league_curto') or liga}" if liga else nome,
            "estrategia": nome,
            "tipo": "simples",
            "origem": "automatico",
            "criado_em": agora.astimezone(ZoneInfo("UTC")).isoformat(
                timespec="seconds").replace("+00:00", "Z"),
            "comentario": descricao,
            "valor": VALOR,
            "selecoes": [bilhetes.selecao_de(jogo, chave)],
        })
    return saida
