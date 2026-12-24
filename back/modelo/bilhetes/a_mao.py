"""
O bilhete que o dono monta (pela tela ou por ferramentas/bilhete.py): os
palpites que cada jogo oferece, a conferencia do que ele escolheu e a chance.
Guardar e com casos/bilhete_a_mao.py.
"""

import math
from datetime import UTC, datetime

from modelo.bilhetes.selecoes import SEPARADOR, rotulo, selecao_de
from modelo.mercados_do_app import (
    GOLS_NO_1T,
    MINIMO_DE_JOGOS,
    TOTAL_DE_GOLS,
    VITORIA,
    VITORIA_NO_1T,
)
from nucleo.lista_negra import na_lista_negra
from nucleo.opcoes import BRASILIA

GRUPOS = (
    ("Total de gols", TOTAL_DE_GOLS),
    ("Quem vence", VITORIA),
    ("Gols no 1º tempo", GOLS_NO_1T),
    ("Quem vence o 1º tempo", VITORIA_NO_1T),
)
ORDEM = [chave for _, chaves in GRUPOS for chave in chaves]
# Os mesmos pontos dos automaticos: os dois entram na mesma conta.
VALOR = 10.0
NOME = "Meu bilhete"
# Menos que isto os palpites do jogo se excluem (a tabela de placares nao da
# zero exato nas pontas).
CHANCE_MINIMA = 0.0005


class EscolhaInvalida(ValueError):
    """O bilhete nao pode ser montado assim; o texto diz por que, para a tela."""


def palpites(jogo):
    """[{titulo, opcoes: [{chave, rotulo, chance}]}]: o que da para escolher."""
    return [{"titulo": titulo, "opcoes": [
        {"chave": c, "rotulo": rotulo(jogo, c), "chance": jogo[c]}
        for c in chaves if isinstance(jogo.get(c), float)]}
        for titulo, chaves in GRUPOS]


def _inicio(jogo):
    return datetime.fromisoformat(jogo["utc_date"].replace("Z", "+00:00"))


def _selecao(jogo, chaves, agora):
    """Os palpites de um jogo numa selecao so (chance conjunta, nao produto)."""
    nome = f"{jogo['home']} x {jogo['away']}"
    if barrado := na_lista_negra(jogo["home"], jogo["away"]):
        raise EscolhaInvalida(f"{barrado} está na sua lista negra: tire do bilhete.")
    if _inicio(jogo) <= agora:
        raise EscolhaInvalida(f"{nome} já começou: tire do bilhete.")
    if any(c not in ORDEM or not isinstance(jogo.get(c), float) for c in chaves):
        raise EscolhaInvalida(f"{nome} não tem um desses palpites.")
    selecao = selecao_de(jogo, SEPARADOR.join(sorted(chaves, key=ORDEM.index)))
    if selecao["prob"] < CHANCE_MINIMA:
        raise EscolhaInvalida(f"{nome}: esses palpites não acontecem juntos.")
    return selecao


def montar(escolhas, jogos, agora, nome="", comentario=None):
    """
    (dia, bilhete) das `escolhas`, [(fixture_id, chave)], com as chances de
    agora. `jogos`: fixture_id -> o jogo de jogos.json. O dia e o do primeiro
    jogo (Brasilia), como nos automaticos. Levanta EscolhaInvalida.
    """
    por_jogo: dict[int, set[str]] = {}
    for fixture_id, chave in escolhas:
        por_jogo.setdefault(fixture_id, set()).add(chave)
    if not por_jogo:
        raise EscolhaInvalida("Escolha pelo menos um palpite.")
    if set(por_jogo) - set(jogos):
        raise EscolhaInvalida("Um dos jogos saiu da lista: tire do bilhete.")
    primeiro = min(_inicio(jogos[f]) for f in por_jogo)
    selecoes = [_selecao(jogos[f], chaves, agora) for f, chaves in por_jogo.items()]
    return primeiro.astimezone(BRASILIA).date().isoformat(), {
        "nome": nome.strip() or NOME,
        "origem": "manual",
        "criado_em": agora.astimezone(UTC).isoformat(timespec="seconds")
        .replace("+00:00", "Z"),
        **({"comentario": comentario} if comentario else {}),
        "valor": VALOR,
        "selecoes": sorted(selecoes, key=lambda s: (s["inicio"], s["fixture_id"])),
    }


def falta(bilhete):
    """O que falta para o bilhete poder ser guardado, ou None."""
    faltam = MINIMO_DE_JOGOS - len(bilhete["selecoes"])
    if faltam <= 0:
        return None
    return (f"{'Falta 1 jogo' if faltam == 1 else f'Faltam {faltam} jogos'}: "
            f"o bilhete tem pelo menos {MINIMO_DE_JOGOS}.")


def chance_de(bilhete):
    return math.prod(s["prob"] for s in bilhete["selecoes"])


def mesmas_selecoes(a, b):
    return ({(s["fixture_id"], s["chave"]) for s in a["selecoes"]}
            == {(s["fixture_id"], s["chave"]) for s in b["selecoes"]})


def da_para_apagar(bilhete, agora):
    """So o feito a mao, e so antes do primeiro jogo: depois, o resultado fica."""
    return bilhete.get("origem") == "manual" and all(
        datetime.fromisoformat(s["inicio"].replace("Z", "+00:00")) > agora
        for s in bilhete["selecoes"])
