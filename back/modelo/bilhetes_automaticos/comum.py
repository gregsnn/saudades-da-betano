"""
O que as multiplas, as simples e os ao vivo usam junto: a faixa de chance
de um bilhete (Faixa), as vagas de cada jogo no dia (Usos, com a checagem
de selecoes que se contradizem), os jogos do dia e a hora.
"""

import itertools
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from modelo import bilhetes
from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS
from modelo.gols.conferencia import VERIFICADORES
from nucleo import opcoes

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
# Em quantos bilhetes do dia um jogo pode entrar: a simples dele e ate tres
# multiplas - nunca com o mesmo mercado duas vezes (Usos). Eram 3: nos dias
# de 25 a 45 jogos faltava vaga para as 20 multiplas (5 por nivel).
MAXIMO_POR_JOGO = 4


@dataclass(frozen=True)
class Faixa:
    minima: float
    maxima: float
    alvo: float
    selecoes: int  # no maximo
    pelo_menos: int = 1  # selecoes, no minimo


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


# Os mercados que a media das odds das casas da direto (modelo/mercado.py):
# neles a chance do bilhete e a do mercado, e da para comparar com o preco.
MERCADOS_COM_ODD = frozenset({
    "home_win", "draw", "away_win", "home_or_draw", "no_draw", "draw_or_away",
    "over_2_5", "under_2_5"})


def _parte_com_odd(jogo, chaves):
    """De 0 a 1: quantas das condicoes (chaves de um jogo) tem odd das casas."""
    if not jogo.get("mercado"):
        return 0.0
    return sum(c in MERCADOS_COM_ODD for c in chaves) / len(chaves)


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
