"""
A conferencia: cada selecao contra o que o banco ja conferiu, o bilhete
inteiro, e por que falhou (azar ou leitura errada, pelo xG). O banco e lido
em casos/bilhetes.py; aqui chega a resposta.
"""

import math
from datetime import UTC, datetime, timedelta

from modelo.bilhetes.selecoes import partes
from modelo.bilhetes.tipos import (
    Bilhete,
    BilheteConferido,
    Jogos,
    Resultados,
    Selecao,
    SelecaoConferida,
    SituacaoDaSelecao,
    SituacaoDoBilhete,
    TipoDoMotivo,
)


def a_perguntar(bilhetes: list[Bilhete]) -> tuple[set[tuple[int, str]], set[int]]:
    """
    O que perguntar ao banco: os mercados simples de cada selecao (a
    composta, parte a parte) e os jogos.
    """
    pares = {(s["fixture_id"], s["chave"]) for b in bilhetes for s in b["selecoes"]}
    simples = {(f, parte) for f, chave in pares for parte in partes(chave)}
    return simples, {f for f, _ in pares}


def _bateu(resultados: Resultados, fixture_id: int, chave: str) -> bool | None:
    """Uma composta bate se todas as partes batem; cai se uma cai."""
    lidos = [resultados.get((fixture_id, parte)) for parte in partes(chave)]
    if any(r is False for r in lidos):
        return False
    if all(r is True for r in lidos):
        return True
    return None


# Por que a selecao foi anulada, pelo status do jogo.
POR_QUE_ANULADA = {
    "CANCELLED": "Jogo cancelado: seleção anulada, fora da conta do bilhete.",
    "POSTPONED": "Jogo adiado: seleção anulada, fora da conta do bilhete.",
    "SUSPENDED": "Jogo suspenso: seleção anulada, fora da conta do bilhete.",
}


# Jogo com placar e mercado ainda sem numero depois disto: a fonte nao tem os
# numeros daquele jogo (liga sem estatisticas, por exemplo) e a selecao sai
# da conta, como a casa anula o mercado sem resultado.
SEM_NUMERO_DEPOIS = timedelta(days=3)
POR_QUE_SEM_NUMERO = ("Sem os números do jogo 3 dias depois: seleção anulada, "
                      "fora da conta do bilhete.")


def _sem_numero_ha_muito(selecao: Selecao, placar, agora: datetime | None) -> bool:
    if agora is None or not placar or placar[0] is None or placar[1] is None:
        return False
    inicio = datetime.fromisoformat(selecao["inicio"].replace("Z", "+00:00"))
    if inicio.tzinfo is None:
        inicio = inicio.replace(tzinfo=UTC)
    return agora - inicio >= SEM_NUMERO_DEPOIS


def _situacao(selecao: Selecao, criado_em: str, bateu: bool | None,
              fora: tuple[str, str] | None = None) -> SituacaoDaSelecao:
    # Jogo cancelado, adiado ou suspenso depois do bilhete montado: a selecao
    # nao vale, nem green nem red (como nas casas). O bilhete montado depois,
    # com o jogo ja remarcado, vale.
    if fora and criado_em[:19] < fora[1][:19]:
        return "anulada"
    # Os dois em UTC; os 19 primeiros caracteres (ate os segundos) comparam
    # certo mesmo com milissegundos num e nao no outro. A selecao ao vivo e
    # montada com o jogo rolando de proposito: ela nao se anula.
    if selecao["inicio"][:19] <= criado_em[:19] and not selecao.get("ao_vivo"):
        return "anulada"
    if bateu is None:
        return "aguardando"
    return "bateu" if bateu else "nao_bateu"


def _regras_do_xg(xc, xf):
    """
    mercado -> (o xG concorda, o xG contradiz), com margens largas de
    proposito: so conta o que o xG mostra com folga. Cartao, escanteio,
    chute e falta nao estao aqui: o xG nao mede esses mercados.
    """
    total, d, menor = xc + xf, xc - xf, min(xc, xf)
    return {
        "home_win": (d >= 0.4, d <= 0),
        "away_win": (-d >= 0.4, -d <= 0),
        "home_or_draw": (d >= -0.2, d <= -0.6),
        "draw_or_away": (d <= 0.2, d >= 0.6),
        "no_draw": (abs(d) >= 0.6, abs(d) <= 0.2),
        "draw": (abs(d) <= 0.3, abs(d) >= 0.8),
        "over_1_5": (total >= 1.8, total <= 1.3),
        "over_2_5": (total >= 2.7, total <= 2.2),
        "over_3_5": (total >= 3.7, total <= 3.0),
        "under_1_5": (total <= 1.2, total >= 1.7),
        "under_2_5": (total <= 2.2, total >= 2.8),
        "under_3_5": (total <= 3.0, total >= 3.6),
        "btts": (menor >= 0.8, menor <= 0.4),
        "btts_nao": (menor <= 0.5, menor >= 0.9),
        "home_scores": (xc >= 1.0, xc <= 0.5),
        "away_scores": (xf >= 1.0, xf <= 0.5),
        "home_clean_sheet": (xf <= 0.5, xf >= 1.0),
        "away_clean_sheet": (xc <= 0.5, xc >= 1.0),
        # Margem e handicap: pela diferenca de xG.
        "home_win_by_2": (d >= 1.0, d <= 0.4),
        "away_win_by_2": (-d >= 1.0, -d <= 0.4),
        "home_win_by_1": (0.3 <= d <= 0.9, d <= 0 or d >= 1.5),
        "away_win_by_1": (0.3 <= -d <= 0.9, -d <= 0 or -d >= 1.5),
        "home_not_lose_by_2": (d >= -0.6, d <= -1.2),
        "away_not_lose_by_2": (-d >= -0.6, -d <= -1.2),
        "total_2_or_3": (2.2 <= total <= 3.2, total <= 1.6 or total >= 3.8),
        "draw_with_goals": (abs(d) <= 0.3 and total >= 1.8,
                            abs(d) >= 0.8 or total <= 1.2),
        # Gols de cada time: pelo xG do time.
        "home_over_1_5": (xc >= 1.8, xc <= 1.0),
        "away_over_1_5": (xf >= 1.8, xf <= 1.0),
        "home_over_2_5": (xc >= 2.6, xc <= 1.8),
        "away_over_2_5": (xf >= 2.6, xf <= 1.8),
        "home_under_1_5": (xc <= 1.2, xc >= 1.9),
        "away_under_1_5": (xf <= 1.2, xf >= 1.9),
    }


def _xg_concordava(chave, xc, xf):
    """O xG do jogo concordava com a selecao? True, False, ou None no meio."""
    regra = _regras_do_xg(xc, xf).get(chave)
    if regra is None:
        return None
    sim, nao = regra
    return True if sim else False if nao else None


def por_que_falhou(selecao: Selecao, placar, xg) -> tuple[TipoDoMotivo, str]:
    """(tipo, texto) de uma selecao que nao bateu: azar, leitura, indefinido, sem_xg."""
    gols = f" ({placar[0]}x{placar[1]})" if placar and placar[0] is not None else ""
    chance = f"{selecao['prob']:.0%}"
    if selecao["chave"] not in _regras_do_xg(1.0, 1.0):
        # Cartao, escanteio, chute, falta: ter xG no jogo nao ajuda.
        quanto = ("Surpresa" if selecao["prob"] >= 0.65 else "Dentro do esperado")
        return "sem_xg", (f"{quanto}: tinha {chance} de chance{gols}. "
                          "O xG não mede este mercado.")
    if xg:
        xc, xf = xg
        numeros = f"xG {xc:.1f} × {xf:.1f}".replace(".", ",")
        concordava = _xg_concordava(selecao["chave"], xc, xf)
        if concordava is True:
            return "azar", (f"Azar: pelo {numeros}, o jogo deu razão ao modelo; "
                            f"o placar{gols}, não.")
        if concordava is False:
            return "leitura", f"Leitura errada: pelo {numeros}, o jogo foi outro{gols}."
        return "indefinido", (f"Jogo equilibrado no {numeros}{gols}: "
                              "nem azar claro, nem erro claro.")
    if selecao["prob"] >= 0.65:
        return "sem_xg", f"Surpresa: tinha {chance} de chance{gols}. Sem xG deste jogo."
    return "sem_xg", f"Dentro do esperado: tinha {chance}{gols}. Sem xG deste jogo."


def conferir(bilhetes: list[Bilhete], resultados: Resultados,
             jogos: Jogos, fora: dict | None = None,
             agora: datetime | None = None) -> list[BilheteConferido]:
    """
    Cada bilhete com a situacao de cada selecao, a chance, os pontos e o
    porque. `resultados`: (fixture_id, chave) -> bateu; `jogos`:
    fixture_id -> (placar, xg); `fora`: fixture_id -> (status, visto_em) dos
    jogos cancelados, adiados ou suspensos - o que `a_perguntar` pediu ao
    banco; `agora`: quando dar por anulada a selecao de jogo com placar e
    sem numero ha 3 dias (sem ele, nunca).
    """
    fora = fora or {}
    conferidos: list[BilheteConferido] = []
    for b in bilhetes:
        selecoes: list[SelecaoConferida] = []
        for s in b["selecoes"]:
            saiu = fora.get(s["fixture_id"])
            da_selecao = _situacao(
                s, b["criado_em"], _bateu(resultados, s["fixture_id"], s["chave"]),
                saiu,
            )
            selecao: SelecaoConferida = {**s, "situacao": da_selecao}
            if da_selecao == "anulada" and saiu and b["criado_em"][:19] < saiu[1][:19]:
                selecao["motivo"] = POR_QUE_ANULADA.get(saiu[0], POR_QUE_ANULADA[
                    "CANCELLED"])
            placar, xg = jogos.get(s["fixture_id"], (None, None))
            if da_selecao == "aguardando" and _sem_numero_ha_muito(s, placar, agora):
                selecao["situacao"] = da_selecao = "anulada"
                selecao["motivo"] = POR_QUE_SEM_NUMERO
            # O placar do jogo encerrado vai junto: o card mostra mesmo
            # depois que o jogo sai do ao vivo (o do dia seguinte).
            if placar and placar[0] is not None and placar[1] is not None:
                selecao["placar_final"] = [placar[0], placar[1]]
            if da_selecao == "nao_bateu":
                # Na composta, o porque e o da primeira parte que caiu.
                caiu = next(
                    (p for p in s.get("partes") or []
                     if resultados.get((s["fixture_id"], p["chave"])) is False),
                    None,
                )
                tipo, texto = por_que_falhou(
                    {**s, "chave": caiu["chave"]} if caiu else s, placar, xg
                )
                if caiu:
                    texto = f"Caiu em «{caiu['mercado']}». {texto}"
                selecao["motivo_tipo"], selecao["motivo"] = tipo, texto
            selecoes.append(selecao)
        validas = [s for s in selecoes if s["situacao"] != "anulada"]
        chance = math.prod(s["prob"] for s in validas) if validas else None
        situacoes = {s["situacao"] for s in validas}
        situacao: SituacaoDoBilhete
        if not validas:
            situacao = "anulado"
        elif "nao_bateu" in situacoes:
            situacao = "nao_bateu"
        elif "aguardando" in situacoes:
            situacao = "aguardando"
        else:
            situacao = "bateu"
        valor = float(b.get("valor", 1))
        conferidos.append({
            "nome": b["nome"],
            "estrategia": b.get("estrategia"),
            "tipo": b.get("tipo"),
            "origem": b.get("origem", "manual"),
            "valor": valor,
            "dia": b["dia"],
            "criado_em": b["criado_em"],
            "comentario": b.get("comentario"),
            "selecoes": selecoes,
            "chance": chance,
            "situacao": situacao,
            # Quantas selecoes falharam: "caiu por uma" tambem e informacao.
            "falharam": sum(s["situacao"] == "nao_bateu" for s in selecoes),
            "pontos": (valor / chance if situacao == "bateu" and chance else 0.0)
            if situacao in ("bateu", "nao_bateu") else None,
        })
    return conferidos
