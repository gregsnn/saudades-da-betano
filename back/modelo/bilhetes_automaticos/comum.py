"""
O que as multiplas e os ao vivo usam junto: a faixa de chance de um bilhete
(Faixa), as vagas de cada jogo no dia (Usos, com a checagem de selecoes que
se contradizem), a linha que o modelo exagera, os jogos do dia e a hora.
"""

import itertools
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import cache
from zoneinfo import ZoneInfo

from modelo import bilhetes
from modelo.gols.conferencia import VERIFICADORES
from modelo.mercado import tem_odd
from nucleo import opcoes
from nucleo.lista_negra import na_lista_negra

BRASILIA = opcoes.BRASILIA
HORA_DE_MONTAR = 6
VALOR = 10.0
FOLGA_ANTES_DO_JOGO = timedelta(minutes=30)

# Quantos bilhetes cada selo (forma e nivel) mira no dia. O selo que ainda
# nao tem os 30 que o veredito pede (bilhetes.MINIMO_PARA_JULGAR, contando os
# que aguardam) acelera; o que ja tem segue devagar, so para nao parar de ser
# testado (29/09/2026: simples equilibrada ja tinha 32 e a multipla barbada,
# 4). Ate 28/09 eram 5 para todos; antes disso, nem cota havia (16 simples
# equilibradas para nenhuma zebra).
POR_DIA_ATRASADO = 8
POR_DIA_EM_DIA = 2


def selo_do_nome(nome):
    """O selo de um nivel do gerador: "Múltipla barbada" -> "múltipla · barbada"."""
    forma, nivel = nome.lower().rsplit(" ", 1)
    return f"{forma} · {nivel}"


def cota_do_selo(selo, contagem=None):
    """
    Quantos do selo montar hoje. `contagem`: selo -> bilhetes que ele ja
    tem (os conferidos e os que aguardam). Sem ela, todos contam como
    atrasados.
    """
    ja_tem = (contagem or {}).get(selo, 0)
    return POR_DIA_EM_DIA if ja_tem >= bilhetes.MINIMO_PARA_JULGAR else POR_DIA_ATRASADO

# Em quantas multiplas do dia um jogo pode entrar - nunca com o mesmo mercado
# duas vezes (Usos). Eram 3: nos dias de 25 a 45 jogos faltava vaga para as 20
# multiplas (5 por nivel).
MAXIMO_POR_JOGO = 4


@dataclass(frozen=True)
class Faixa:
    minima: float
    maxima: float
    alvo: float
    selecoes: int  # no maximo; no minimo, MINIMO_DE_JOGOS


def _inicio(jogo):
    return datetime.fromisoformat(jogo["utc_date"].replace("Z", "+00:00"))


def _jogos_do_dia(previsoes, dia, agora, confiancas=("alta", "media")):
    """Os jogos do dia daqui a pelo menos 30 minutos, sem os da lista negra."""
    return [
        j for j in previsoes
        if _inicio(j).astimezone(BRASILIA).date() == dia
        and _inicio(j) > agora + FOLGA_ANTES_DO_JOGO
        and (confiancas is None or j.get("confidence") in confiancas)
        and not na_lista_negra(j["home"], j["away"])
    ]


def _mercado(chave):
    """O mercado sem o lado: "home_win" e "away_win" contam como o mesmo."""
    return chave.replace("home_", "").replace("away_", "").replace(
        "_casa", "").replace("_fora", "")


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


def _parte_com_odd(jogo, chaves):
    """De 0 a 1: quantas das condicoes (chaves de um jogo) tem odd das casas."""
    mercado = jogo.get("mercado")
    if not mercado:
        return 0.0
    return sum(tem_odd(mercado, c) for c in chaves) / len(chaves)


class Usos:
    """
    Onde cada jogo ja entrou nos bilhetes do dia. Um jogo entra em ate
    `maximo` bilhetes, mas nunca com o mesmo mercado de novo nem com uma
    selecao que contradiz as que ja tem (_contradiz): um bilhete torcendo
    contra o outro no mesmo jogo nao ensina nada. `ao_vivo`: so o repetido
    fica de fora, porque com o placar novo mudar de lado e o que se mede.
    """

    def __init__(self, maximo=MAXIMO_POR_JOGO, ao_vivo=False):
        self.maximo = maximo
        self.ao_vivo = ao_vivo
        self.por_jogo = {}

    def disponivel(self, fixture_id):
        return len(self.por_jogo.get(fixture_id, [])) < self.maximo

    def cabe(self, fixture_id, chave):
        if not self.disponivel(fixture_id):
            return False
        existentes = self.por_jogo.get(fixture_id, [])
        if self.ao_vivo:
            return chave not in existentes
        return not _contradiz(existentes, chave)

    def marcar(self, fixture_id, chave):
        self.por_jogo.setdefault(fixture_id, []).append(chave)


# Os jogos possiveis (final e intervalo) com ate 3 gols de cada lado por tempo:
# o que so bate fora daqui e raro demais para valer dois bilhetes.
_JOGOS_POSSIVEIS = [
    (casa_1t + casa_2t, fora_1t + fora_2t, casa_1t, fora_1t)
    for casa_1t, fora_1t, casa_2t, fora_2t in itertools.product(range(4), repeat=4)
]


@cache
def _podem_bater_juntas(chaves):
    return any(all(VERIFICADORES[c](*jogo) for c in chaves)
               for jogo in _JOGOS_POSSIVEIS)


def _contradiz(existentes, nova):
    """
    A selecao `nova` repete um mercado das `existentes` do mesmo jogo, ou nao
    pode bater junto com elas (nenhum placar, final e do intervalo, satisfaz
    tudo)? As de cartao, escanteio e chute (so em bilhete feito a mao) nao
    contradizem gol.
    """
    novas = set(bilhetes.partes(nova))
    antigas = {p for chave in existentes for p in bilhetes.partes(chave)}
    if novas & antigas:
        return True
    return not _podem_bater_juntas(
        frozenset(c for c in novas | antigas if c in VERIFICADORES))


def _agora_utc(agora):
    return agora.astimezone(ZoneInfo("UTC")).isoformat(
        timespec="seconds").replace("+00:00", "Z")
