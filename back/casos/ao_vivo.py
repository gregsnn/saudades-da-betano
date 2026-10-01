"""
O ao vivo pronto para a tela: cada jogo com a conferencia provisoria de
cada mercado, as contagens (escanteios, cartoes...) e os passos do card; e o
estado de agora de cada bilhete ainda aguardando. A tela so desenha.
"""

from collections import defaultdict
from datetime import datetime, timedelta

from banco.conexao import Dado
from modelo import conferencia_ao_vivo as conferencia
from modelo.bilhetes.agora import agora_do_bilhete
from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS
from modelo.gols.conferencia import VERIFICADORES
from modelo.passos import com_nomes, passo
from nucleo.opcoes import BRASILIA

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
    de cada bilhete de ontem e de hoje (Brasilia) do bilhetes.json.

    Os ja conferidos vao junto (01/10/2026): a tela guarda o bilhetes.json por
    ate 5 minutos, e quando o servidor ja tinha o novo (o bilhete conferido),
    o estado dele sumia daqui, a tela voltava ao "em jogo" da copia velha e o
    "bateram" do dia descia e subia de novo.
    """
    desde = (agora.astimezone(BRASILIA).date() - timedelta(days=1)).isoformat()
    recentes = [b for b in bilhetes if b.get("id") and b.get("dia", "") >= desde]
    abertos = [b for b in recentes if b.get("situacao") == "aguardando"]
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
    estados = {b["id"]: agora_do_bilhete(b, por_id, agora) for b in recentes}
    return {**retrato, "jogos": jogos, "bilhetes": estados}
