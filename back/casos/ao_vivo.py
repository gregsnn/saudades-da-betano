"""
O ao vivo pronto para a tela: cada jogo com a conferencia provisoria de
cada mercado, as contagens (escanteios, cartoes...) e os passos do card; e o
estado de agora de cada bilhete ainda aguardando. A tela so desenha.
"""

from collections import defaultdict
from datetime import datetime

from banco.conexao import Dado
from modelo import conferencia_ao_vivo as conferencia
from modelo.bilhetes.agora import agora_do_bilhete
from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS
from modelo.gols.conferencia import VERIFICADORES
from modelo.passos import com_nomes, passo

# Todo mercado que o modelo preve: o modal do jogo mostra todos.
TODOS_OS_MERCADOS = frozenset(VERIFICADORES) | frozenset(MERCADOS_DOS_EXTRAS)


def passo_com_nomes(chave: str, casa: str, fora: str) -> Dado:
    """O passo do mercado (modelo/passos.py) com os nomes dos times."""
    pronto = passo(chave)
    pronto["linha"] = com_nomes(pronto["linha"], casa, fora)
    return pronto


def _partes_por_jogo(abertos: list[Dado]) -> dict[int, set[str]]:
    partes = defaultdict(set)
    for bilhete in abertos:
        for selecao in bilhete["selecoes"]:
            partes[selecao["fixture_id"]].update(selecao["chave"].split("+"))
    return partes


def para_a_tela(retrato: Dado, bilhetes: list[Dado], agora: datetime) -> Dado:
    """
    O `retrato` do ao vivo (com os lances e numeros do FotMob) com cada jogo
    conferido, e `bilhetes`: id -> estado de agora (modelo/bilhetes/agora.py)
    dos bilhetes do bilhetes.json que ainda aguardam a conferencia oficial.
    """
    abertos = [b for b in bilhetes if b.get("situacao") == "aguardando" and b.get("id")]
    partes = _partes_por_jogo(abertos)
    jogos = []
    for jogo in retrato.get("jogos", []):
        chaves = TODOS_OS_MERCADOS | partes.get(jogo["id"], set())
        jogos.append({
            **jogo,
            "conferencia": conferencia.conferencia_do_jogo(jogo, chaves),
            "contagens": conferencia.contagens(jogo),
            "passos": {c: passo_com_nomes(c, jogo.get("casa", ""),
                                          jogo.get("fora", ""))
                       for c in jogo.get("mercados") or []},
        })
    por_id = {j["id"]: j for j in jogos}
    estados = {b["id"]: agora_do_bilhete(b, por_id, agora) for b in abertos}
    return {**retrato, "jogos": jogos, "bilhetes": estados}
