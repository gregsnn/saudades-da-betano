"""
A tabela mercados: cada mercado de cada previsao, conferido depois do jogo,
e o acerto por mercado e por faixa de chance. Os mercados antigos viram
somas por faixa (compactar_mercados), para o banco nao crescer sem fim.
"""

import itertools
import math
import sqlite3
from collections.abc import Collection, Iterable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from banco.conexao import Caminho, Dado, Linha, _abrir, _uma
from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS
from modelo.mercados_do_app import DA_TELA
from modelo.modelo_de_gols import VERIFICADORES, conferir_no_fim

# Quanto tempo um mercado conferido fica linha a linha (o modal do jogo
# mostra cada um; os bilhetes conferem por ele). Depois, vira soma.
DIAS_DE_MERCADO_VIVO = 60

# As faixas de chance da conferencia: de 10 em 10 pontos.
FAIXAS_DE_CHANCE = [i / 10 for i in range(11)]


def _mercados_da_previsao(p: Dado) -> list[tuple[str, float]]:
    """(chave, chance) de cada mercado da previsao que sabe se conferir."""
    saida = []
    for chave, valor in p.items():
        if chave in VERIFICADORES and isinstance(valor, float):
            saida.append((chave, valor))
    for rotulo, valor in (p.get("combinadas") or {}).items():
        if rotulo in VERIFICADORES and isinstance(valor, float):
            saida.append((rotulo, valor))
    # Os de cartao e escanteio (escanteios_e_cartoes.MERCADOS_DOS_EXTRAS),
    # conferidos a parte, pela contagem de cada jogo (conferir_extras).
    for chave in MERCADOS_DOS_EXTRAS:
        if isinstance(p.get(chave), float):
            saida.append((chave, p[chave]))
    return saida


def guardar_mercados(db_path: Caminho, previsoes: Iterable[Dado]) -> None:
    """
    Cada mercado de cada previsao, qualquer que seja a chance. Como a
    previsao, congela depois que o jogo ganha placar.
    """
    conn = _abrir(db_path)
    with conn:
        for p in previsoes:
            for chave, prob in _mercados_da_previsao(p):
                conn.execute(
                    """
                    INSERT INTO mercados (fixture_id, chave, prob) VALUES (?,?,?)
                    ON CONFLICT(fixture_id, chave) DO UPDATE SET
                        prob = excluded.prob
                    WHERE mercados.bateu IS NULL
                    """,
                    (p["fixture_id"], chave, prob),
                )
    conn.close()


def _intervalo_pelos_lances(conn: sqlite3.Connection, fixture_id: int,
                            final: tuple[int, int]) -> tuple[int, int] | None:
    """
    O placar do intervalo pelos gols com minuto (lances), para o jogo sem
    ele na fonte. So vale se os lances chegam ao placar final: com gol
    faltando, o intervalo sairia errado.
    """
    gols = conn.execute(
        "SELECT minuto, placar_casa, placar_fora FROM lances "
        "WHERE fixture_id = ? AND tipo IN ('gol', 'gol_contra') ORDER BY ordem",
        (fixture_id,),
    ).fetchall()
    if not gols or (gols[-1][1], gols[-1][2]) != final:
        return None
    intervalo = (0, 0)
    for minuto, casa, fora in gols:
        digitos = "".join(itertools.takewhile(str.isdigit, str(minuto)))
        if not digitos:
            return None
        if int(digitos) <= 45:
            intervalo = (casa, fora)
    return intervalo


def conferir_mercados(db_path: Caminho, fixture_rows: Iterable[Dado]) -> int:
    """
    Confere cada mercado guardado contra o placar. Os de primeiro e segundo
    tempo precisam do placar do intervalo, a nao ser que o final ja decida
    (conferir_no_fim: 0x0 nao teve gol no 1o tempo); senao, ficam esperando.
    """
    placares = {
        f["fixture_id"]: (
            f["home_goals"], f["away_goals"],
            f.get("home_goals_ht"), f.get("away_goals_ht"),
        )
        for f in fixture_rows
        if f.get("home_goals") is not None and f.get("away_goals") is not None
    }
    conn = _abrir(db_path)
    conferidos = 0
    with conn:
        pendentes = conn.execute(
            "SELECT fixture_id, chave FROM mercados WHERE bateu IS NULL"
        ).fetchall()
        intervalos: dict[int, tuple[int, int] | None] = {}
        for fixture_id, chave in pendentes:
            placar = placares.get(fixture_id)
            if not placar or chave not in VERIFICADORES:
                continue
            bateu = conferir_no_fim(chave, *placar)
            if bateu is None and placar[2] is None:
                # Sem o intervalo da fonte: os minutos dos gols decidem (uma
                # leitura por jogo, nao por mercado).
                if fixture_id not in intervalos:
                    intervalos[fixture_id] = _intervalo_pelos_lances(
                        conn, fixture_id, placar[:2])
                intervalo = intervalos[fixture_id]
                if intervalo:
                    bateu = conferir_no_fim(chave, *placar[:2], *intervalo)
            if bateu is None:
                continue
            conn.execute(
                "UPDATE mercados SET bateu = ? WHERE fixture_id = ? AND chave = ?",
                (1 if bateu else 0, fixture_id, chave),
            )
            conferidos += 1
    conn.close()
    return conferidos


def _desvio(saiu: float, esperado: float, variancia: float) -> float | None:
    return (saiu - esperado) / math.sqrt(variancia) if variancia > 0 else None


def acerto_dos_mercados(db_path: Caminho,
                        minimo_para_veredito: int = 30) -> Dado:
    """
    O acerto dos mercados do app (DA_TELA) conferidos: por mercado e por faixa
    de chance. Em cada linha, o previsto medio, o que aconteceu e o desvio em
    unidades de variacao natural (soma de moedas viciadas) - o mesmo
    criterio da aba de revisao.
    """
    conn = _abrir(db_path)
    do_app = f"chave IN ({', '.join('?' * len(DA_TELA))})"
    # As somas de cada (chave, faixa): das linhas vivas e das compactadas.
    somas: dict[tuple, list] = {}
    for chave, prob, bateu in conn.execute(
        f"SELECT chave, prob, bateu FROM mercados WHERE bateu IS NOT NULL AND {do_app}",
        DA_TELA,
    ):
        _somar(somas, (chave, _faixa(prob)), 1, prob, bateu,
               (prob - bateu) ** 2, prob * (1 - prob))
    for chave, faixa, n, sp, sy, sb, sv in conn.execute(
        "SELECT chave, faixa, n, soma_prob, soma_bateu, soma_brier, soma_var "
        f"FROM mercados_antigos WHERE {do_app}", DA_TELA
    ):
        _somar(somas, (chave, faixa), n, sp, sy, sb, sv)
    pendentes = conn.execute(
        f"SELECT COUNT(*) FROM mercados WHERE bateu IS NULL AND {do_app}", DA_TELA
    ).fetchone()[0]
    conn.close()

    def resumo(grupo: list[Any]) -> Dado:
        n, esperado, saiu, brier, variancia = grupo
        z = _desvio(saiu, esperado, variancia)
        if n < minimo_para_veredito or z is None:
            veredito = "poucos jogos"
        elif abs(z) < 2:
            veredito = "dentro do esperado"
        else:
            veredito = "acima do previsto" if z > 0 else "abaixo do previsto"
        return {
            "jogos": n,
            "previsto": esperado / n,
            "aconteceu": saiu / n,
            "brier": brier / n,
            "z": z,
            "veredito": veredito,
        }

    por_chave: dict = {}
    por_faixa: dict = {}
    for (chave, faixa), grupo in somas.items():
        _somar(por_chave, chave, *grupo)
        _somar(por_faixa, faixa, *grupo)

    faixas = [
        {"faixa": f"{FAIXAS_DE_CHANCE[i]:.0%} a {FAIXAS_DE_CHANCE[i + 1]:.0%}",
         **resumo(por_faixa[i])}
        for i in sorted(por_faixa)
    ]
    return {
        "conferidos": sum(g[0] for g in por_chave.values()),
        "pendentes": pendentes,
        "mercados": sorted(
            ({"chave": chave, **resumo(g)} for chave, g in por_chave.items()),
            key=lambda m: (-m["jogos"], m["chave"]),
        ),
        "faixas": faixas,
    }


def _faixa(prob: float) -> int:
    """A faixa de chance (0 a 9) de FAIXAS_DE_CHANCE; 100% fica na ultima."""
    return min(int(prob * 10), 9)


def _somar(somas: dict[Any, list[float]], chave: Any, n: float, soma_prob: float,
           soma_bateu: float, soma_brier: float, soma_var: float) -> None:
    atual = somas.setdefault(chave, [0, 0.0, 0.0, 0.0, 0.0])
    for i, valor in enumerate((n, soma_prob, soma_bateu, soma_brier, soma_var)):
        atual[i] += valor


def compactar_mercados(db_path: Caminho, protegidos: Collection[int] = (),
                       agora: datetime | None = None,
                       dias: int = DIAS_DE_MERCADO_VIVO) -> int:
    """
    Os mercados conferidos de jogos com mais de `dias` viram somas
    (mercados_antigos por chave e faixa; familias_antigas por familia, com o
    desvio somado jogo a jogo) e as linhas saem. Jogo em `protegidos` (os
    dos bilhetes, que conferem por linha) fica. Devolve quantas sairam.
    """
    from modelo.bilhetes import familia_de
    from modelo.bilhetes.placar import variancia_do_jogo

    agora = agora or datetime.now(UTC)
    corte = (agora - timedelta(days=dias)).isoformat()[:19]
    protegidos = {int(f) for f in protegidos}
    conn = _abrir(db_path)
    linhas = [
        linha for linha in conn.execute(
            """
            SELECT m.fixture_id, m.chave, m.prob, m.bateu
            FROM mercados m JOIN previsoes p ON p.fixture_id = m.fixture_id
            WHERE m.bateu IS NOT NULL AND substr(p.data_jogo, 1, 19) < ?
            """, (corte,),
        )
        if linha[0] not in protegidos
    ]
    if not linhas:
        conn.close()
        return 0
    por_chave: dict = {}
    por_familia: dict[str, list] = {}
    por_jogo: dict[tuple, tuple[float, float]] = {}
    for fixture_id, chave, prob, bateu in linhas:
        _somar(por_chave, (chave, _faixa(prob)), 1, prob, bateu,
               (prob - bateu) ** 2, prob * (1 - prob))
        familia = familia_de(chave)
        atual = por_familia.setdefault(familia, [0, 0.0, 0.0])
        atual[0] += 1
        atual[1] += prob
        atual[2] += bateu
        sobra, variancia = por_jogo.get((familia, fixture_id), (0.0, 0.0))
        por_jogo[(familia, fixture_id)] = (sobra + bateu - prob,
                                           variancia + prob * (1 - prob))
    # A mesma conta de calibracao_por_familia, guardada ja somada.
    quadrados: dict[str, float] = {}
    for (familia, _), (sobra, variancia) in por_jogo.items():
        quadrados[familia] = (quadrados.get(familia, 0.0)
                              + variancia_do_jogo(sobra, variancia))
    with conn:
        for (chave, faixa), (n, sp, sy, sb, sv) in por_chave.items():
            conn.execute(
                """
                INSERT INTO mercados_antigos VALUES (?,?,?,?,?,?,?)
                ON CONFLICT(chave, faixa) DO UPDATE SET
                    n = n + excluded.n,
                    soma_prob = soma_prob + excluded.soma_prob,
                    soma_bateu = soma_bateu + excluded.soma_bateu,
                    soma_brier = soma_brier + excluded.soma_brier,
                    soma_var = soma_var + excluded.soma_var
                """, (chave, faixa, n, sp, sy, sb, sv),
            )
        for familia, (n, sp, sy) in por_familia.items():
            conn.execute(
                """
                INSERT INTO familias_antigas VALUES (?,?,?,?,?)
                ON CONFLICT(familia) DO UPDATE SET
                    n = n + excluded.n,
                    soma_prob = soma_prob + excluded.soma_prob,
                    soma_bateu = soma_bateu + excluded.soma_bateu,
                    soma_quadrados = soma_quadrados + excluded.soma_quadrados
                """, (familia, n, sp, sy, quadrados[familia]),
            )
        conn.executemany(
            "DELETE FROM mercados WHERE fixture_id = ? AND chave = ?",
            [(f, c) for f, c, _, _ in linhas],
        )
    # Devolve o espaco ao arquivo: e o tamanho dele que vai para cada backup.
    conn.execute("VACUUM")
    conn.close()
    return len(linhas)


def fixtures_com_mercados_pendentes(db_path: Caminho, id_minimo: int = 0) -> set[int]:
    """Os jogos com algum mercado ainda sem conferencia (a partir do id)."""
    conn = _abrir(db_path)
    try:
        return {
            linha[0] for linha in conn.execute(
                "SELECT DISTINCT fixture_id FROM mercados "
                "WHERE bateu IS NULL AND fixture_id >= ?", (int(id_minimo),),
            )
        }
    finally:
        conn.close()


def bateu_de_cada(db_path: Caminho, pares: Iterable[tuple[int, str]]
                  ) -> dict[tuple[int, str], bool | None]:
    """
    (fixture_id, chave) -> bateu (True, False ou None, se ainda nao
    conferido ou nao guardado), para cada par pedido.
    """
    if not pares or not Path(db_path).exists():
        return {}
    conn = sqlite3.connect(db_path)
    try:
        saida = {}
        for fixture_id, chave in pares:
            linha = _uma(
                conn, "SELECT bateu FROM mercados WHERE fixture_id = ? AND chave = ?",
                (fixture_id, chave),
            )
            saida[(fixture_id, chave)] = (
                None if not linha or linha[0] is None else bool(linha[0])
            )
        return saida
    finally:
        conn.close()


def conferidos_e_familias_antigas(db_path: Caminho
                                  ) -> tuple[list[Linha], dict[str, Linha]] | None:
    """
    ([(fixture_id, chave, prob, bateu)] de todos os mercados conferidos,
    {familia: (n, soma_prob, soma_bateu, soma_quadrados)} dos ja compactados).
    None se o banco ainda nao tem a tabela mercados.
    """
    if not Path(db_path).exists():
        return None
    conn = sqlite3.connect(db_path)
    try:
        linhas = conn.execute(
            "SELECT fixture_id, chave, prob, bateu FROM mercados "
            "WHERE bateu IS NOT NULL"
        ).fetchall()
        try:
            antigas = {
                familia: (n, sp, sy, sq) for familia, n, sp, sy, sq in conn.execute(
                    "SELECT familia, n, soma_prob, soma_bateu, soma_quadrados "
                    "FROM familias_antigas")
            }
        except sqlite3.OperationalError:
            antigas = {}
        return linhas, antigas
    except sqlite3.OperationalError:
        return None
    finally:
        conn.close()
