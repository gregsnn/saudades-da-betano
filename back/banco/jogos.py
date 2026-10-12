"""
O antes e o depois de cada jogo (escalacao, desfalques, lances,
estatisticas) e a conferencia dos mercados de cartao, escanteio, chute,
falta e defesa com os numeros do FotMob. Cada coisa na sua tabela (o de
ida e volta em detalhes_do_jogo.py); antes_do_jogo e depois_do_jogo ficam
com quando foi visto e o que havia.
"""

import sqlite3
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from banco import detalhes_do_jogo as detalhe
from banco.conexao import (
    Caminho,
    Dado,
    _abrir,
    _so_leitura,
    _uma,
)
from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS, extra_bateu
from nucleo import opcoes


def guardar_antes_do_jogo(db_path: Caminho, previsoes: Iterable[Dado]) -> None:
    """
    A ultima leitura antes do inicio dos desfalques e da escalacao de cada
    jogo previsto que os tem. Congela quando o jogo comeca.
    """
    agora = datetime.now(UTC).isoformat(timespec="seconds")
    conn = _abrir(db_path)
    with conn:
        for p in previsoes:
            if p.get("desfalques") is None and p.get("escalacao") is None:
                continue
            gravou = conn.execute(
                """
                INSERT INTO antes_do_jogo (fixture_id, liga, data_jogo, visto_em,
                                           com_desfalques)
                VALUES (?,?,?,?,?)
                ON CONFLICT(fixture_id) DO UPDATE SET
                    visto_em = excluded.visto_em,
                    com_desfalques = excluded.com_desfalques
                WHERE substr(excluded.visto_em, 1, 19)
                    < substr(antes_do_jogo.data_jogo, 1, 19)
                """,
                (p["fixture_id"], p.get("league"), p.get("utc_date"), agora,
                 int(p.get("desfalques") is not None)),
            ).rowcount
            if gravou:
                detalhe.gravar_desfalques(conn, p["fixture_id"], p.get("desfalques"))
                detalhe.gravar_escalacao(conn, p["fixture_id"], "antes",
                                         p.get("escalacao"))
    conn.close()


def encerrados_sem_detalhe(db_path: Caminho, versao_do_resumo: int, dias: int = 10,
                           dias_para_nome: int = 3) -> list[int]:
    """
    Jogos previstos, ja com placar, dos ultimos `dias`, ainda sem detalhe -
    e os dos ultimos `dias_para_nome` com lance sem nome de jogador: o
    FotMob manda "<TBD>" e as vezes preenche horas depois - e os guardados
    com uma versao de resumo diferente de `versao_do_resumo` (campo novo) - e
    os dos ultimos dias com menos estatisticas do que a pagina completa traz
    (o FotMob publica os numeros horas depois do apito).
    """
    desde = (datetime.now(UTC) - timedelta(days=dias)).isoformat()[:19]
    desde_nome = (datetime.now(UTC) - timedelta(days=dias_para_nome)).isoformat()[:19]
    desde_numeros = (datetime.now(UTC) - timedelta(
        days=opcoes.DIAS_PARA_NOVA_TENTATIVA)).isoformat()[:19]
    conn = _abrir(db_path)
    ids = [
        linha[0] for linha in conn.execute(
            """
            SELECT p.fixture_id FROM previsoes p
            LEFT JOIN depois_do_jogo d ON d.fixture_id = p.fixture_id
            WHERE p.gols_casa IS NOT NULL
              AND ((d.fixture_id IS NULL AND substr(p.data_jogo, 1, 19) >= ?)
                   OR (EXISTS (SELECT 1 FROM lances l
                               WHERE l.fixture_id = p.fixture_id
                                 AND l.jogador = '')
                       AND substr(p.data_jogo, 1, 19) >= ?)
                   OR (d.fixture_id IS NOT NULL
                       AND d.versao_estatisticas IS NOT ?
                       AND substr(p.data_jogo, 1, 19) >= ?)
                   OR (d.fixture_id IS NOT NULL
                       AND substr(p.data_jogo, 1, 19) >= ?
                       AND (SELECT COUNT(*) FROM estatisticas e
                            WHERE e.fixture_id = p.fixture_id
                              AND e.tempo = 'jogo') < ?))
            """,
            (desde, desde_nome, versao_do_resumo, desde, desde_numeros,
             opcoes.ESTATISTICAS_COMPLETAS),
        )
    ]
    conn.close()
    return ids


def guardar_depois_do_jogo(db_path: Caminho,
                           detalhes: dict[int, Dado]) -> None:
    """detalhes: fixture_id -> {lances, estatisticas, escalacao}."""
    agora = datetime.now(UTC).isoformat(timespec="seconds")
    conn = _abrir(db_path)
    with conn:
        for fixture_id, d in detalhes.items():
            detalhe.gravar_lances(conn, fixture_id, d.get("lances"))
            versao = detalhe.gravar_estatisticas(conn, fixture_id,
                                                 d.get("estatisticas"))
            detalhe.gravar_escalacao(conn, fixture_id, "depois", d.get("escalacao"))
            conn.execute(
                "INSERT OR REPLACE INTO depois_do_jogo (fixture_id, guardado_em, "
                "com_lances, com_estatisticas, versao_estatisticas) VALUES (?,?,?,?,?)",
                (fixture_id, agora, int(d.get("lances") is not None),
                 int(d.get("estatisticas") is not None), versao),
            )
    conn.close()


# --------------------------------------------------------------------------
# Os mercados de cartao e escanteio: conferidos pela contagem de cada jogo
# --------------------------------------------------------------------------


def jogos_com_extra_pendente(db_path: Caminho) -> list[Dado]:
    """Jogos ja com placar e mercado de cartao/escanteio sem conferir."""
    conn = _abrir(db_path)
    try:
        linhas = conn.execute(
            """
            SELECT DISTINCT p.fixture_id, p.liga, p.data_jogo, p.casa, p.fora
            FROM mercados m JOIN previsoes p ON p.fixture_id = m.fixture_id
            WHERE (m.chave LIKE 'cartoes_%' OR m.chave LIKE 'escanteios_%'
                   OR m.chave LIKE 'chutes_%' OR m.chave LIKE 'faltas_%'
                   OR m.chave LIKE 'defesas_%')
              AND m.bateu IS NULL AND p.gols_casa IS NOT NULL
            """
        ).fetchall()
    finally:
        conn.close()
    return [{"fixture_id": f, "league": liga, "utc_date": data, "home": casa,
             "away": fora} for f, liga, data, casa, fora in linhas]


def _amarelos_dos_lances(lances: list[Dado], gols_casa: int | None,
                         gols_fora: int | None) -> tuple[int, ...] | None:
    """(casa, fora), ou None quando a lista de lances nao confere com o placar."""
    gols = sum(x["tipo"].startswith("gol") for x in lances)
    if gols != (gols_casa or 0) + (gols_fora or 0):
        return None
    return tuple(
        sum(x["tipo"] == "amarelo" and x["lado"] == lado for x in lances)
        for lado in ("casa", "fora")
    )


def _soma_dos_tempos(estatisticas: Dado, familia: str) -> tuple[Any, ...] | None:
    """
    (casa, fora) somando os dois tempos, para o jogo cuja pagina so traz as
    estatisticas por tempo (Pau FC x Laval, 09/10/2026). Falta um dos tempos:
    nada, porque meio jogo nao decide mercado de jogo inteiro.
    """
    por_tempo = estatisticas.get("por_tempo") or {}
    partes = [por_tempo.get(tempo, {}).get(familia) for tempo in ("1t", "2t")]
    if not all(partes):
        return None
    return (partes[0][0] + partes[1][0], partes[0][1] + partes[1][1])


def contagens_do_fotmob(db_path: Caminho, fixture_ids: Iterable[int]
                        ) -> dict[int, dict[str, tuple[Any, ...]]]:
    """
    fixture_id -> {"cartoes": (casa, fora), "escanteios": (casa, fora)}, do
    que o FotMob contou (depois_do_jogo). Os amarelos saem dos lances, e so
    quando os lances conferem com o placar (os gols todos la) - senao a
    lista pode estar incompleta. Escanteios, chutes, chutes no gol, faltas e
    defesas, das estatisticas.
    """
    if not fixture_ids:
        return {}
    conn = _abrir(db_path)
    saida = {}
    try:
        for fixture_id in fixture_ids:
            linha = conn.execute(
                "SELECT d.com_lances, d.com_estatisticas, d.versao_estatisticas, "
                "p.gols_casa, p.gols_fora FROM depois_do_jogo d "
                "JOIN previsoes p ON p.fixture_id = d.fixture_id "
                "WHERE d.fixture_id = ?", (fixture_id,),
            ).fetchone()
            if not linha:
                continue
            com_lances, com_estatisticas, versao, gols_casa, gols_fora = linha
            contagem = {}
            if com_lances:
                amarelos = _amarelos_dos_lances(
                    detalhe.ler_lances(conn, fixture_id), gols_casa, gols_fora)
                if amarelos is not None:
                    contagem["cartoes"] = amarelos
            estatisticas = (detalhe.ler_estatisticas(conn, fixture_id, versao)
                            if com_estatisticas else {})
            for familia in ("escanteios", "chutes", "chutes_no_gol", "faltas",
                            "defesas"):
                if estatisticas.get(familia):
                    contagem[familia] = tuple(estatisticas[familia])
                else:
                    soma = _soma_dos_tempos(estatisticas, familia)
                    if soma:
                        contagem[familia] = soma
            if contagem:
                saida[fixture_id] = contagem
    finally:
        conn.close()
    return saida


def conferir_extras(db_path: Caminho,
                    contagens: dict[int, dict[str, tuple[Any, ...]]]) -> int:
    """Confere os mercados de cartao e escanteio pendentes com as contagens."""
    conn = _abrir(db_path)
    conferidos = 0
    with conn:
        pendentes = conn.execute(
            "SELECT fixture_id, chave FROM mercados WHERE bateu IS NULL "
            "AND (chave LIKE 'cartoes_%' OR chave LIKE 'escanteios_%' "
            "OR chave LIKE 'chutes_%' OR chave LIKE 'faltas_%' "
            "OR chave LIKE 'defesas_%')"
        ).fetchall()
        for fixture_id, chave in pendentes:
            if fixture_id not in contagens or chave not in MERCADOS_DOS_EXTRAS:
                continue
            bateu = extra_bateu(chave, contagens[fixture_id])
            if bateu is None:
                continue
            conn.execute(
                "UPDATE mercados SET bateu = ? WHERE fixture_id = ? AND chave = ?",
                (1 if bateu else 0, fixture_id, chave),
            )
            conferidos += 1
    conn.close()
    return conferidos


def guardar_fora_de_jogo(db_path: Caminho,
                         jogos: Sequence[tuple[int, str, str | None]],
                         remarcados: bool = False) -> int:
    """
    jogos: [(fixture_id, status, inicio)] cancelados, adiados ou suspensos.
    Fica a primeira vez que cada um foi visto assim (e ela que anula os
    bilhetes montados antes). Devolve quantos sao novos.

    `remarcados` (a data mudou, pipeline/coleta._remarcados): fica a ultima
    mudanca, com a data de antes dela. Remarcado duas vezes, o bilhete
    montado entre uma e outra tambem e anulado (03/10/2026).
    """
    if not jogos:
        return 0
    agora = datetime.now(UTC).isoformat(timespec="seconds")
    comando = ("INSERT INTO jogos_fora_de_jogo VALUES (?,?,?,?) "
               "ON CONFLICT(fixture_id) DO UPDATE SET status = excluded.status, "
               "inicio = excluded.inicio, visto_em = excluded.visto_em"
               if remarcados else
               "INSERT OR IGNORE INTO jogos_fora_de_jogo VALUES (?,?,?,?)")
    conn = _abrir(db_path)
    with conn:
        novos = sum(conn.execute(
            comando, (int(fixture_id), status, inicio, agora)).rowcount
            for fixture_id, status, inicio in jogos)
    conn.close()
    return novos


def fora_de_jogo(db_path: Caminho,
                 fixture_ids: Iterable[int]) -> dict[int, tuple[str, str]]:
    """fixture_id -> (status, visto_em) dos jogos pedidos que sairam de jogo."""
    ids = [int(i) for i in fixture_ids]
    if not ids or not Path(db_path).exists():
        return {}
    conn = sqlite3.connect(db_path)
    try:
        saida = {}
        for inicio in range(0, len(ids), 500):
            lote = ids[inicio:inicio + 500]
            marcadores = ",".join("?" * len(lote))
            try:
                linhas = conn.execute(
                    "SELECT fixture_id, status, visto_em FROM jogos_fora_de_jogo "
                    f"WHERE fixture_id IN ({marcadores})", lote).fetchall()
            except sqlite3.OperationalError:
                return {}          # banco de antes da migracao 6
            saida.update({f: (status, visto) for f, status, visto in linhas})
        return saida
    finally:
        conn.close()


def escudos_dos_jogos(db_path: Caminho,
                      fixture_ids: Iterable[int]) -> dict[int, list[str | None]]:
    """fixture_id -> [escudo da casa, do visitante], dos que a previsao guardou."""
    ids = [int(i) for i in fixture_ids]
    if not ids:
        return {}
    conn = _abrir(db_path)
    try:
        marcadores = ",".join("?" * len(ids))
        return {
            f: [c, v] for f, c, v in conn.execute(
                "SELECT fixture_id, escudo_casa, escudo_fora FROM previsoes "
                f"WHERE fixture_id IN ({marcadores})", ids)
            if c or v
        }
    finally:
        conn.close()


def placar_e_xg(db_path: Caminho, fixture_ids: Iterable[int]
                ) -> dict[int, tuple[Any, list[Any] | None]]:
    """fixture_id -> ((gols_casa, gols_fora) ou None, xg do FotMob ou None)."""
    if not fixture_ids or not Path(db_path).exists():
        return {}
    conn = sqlite3.connect(db_path)
    try:
        saida = {}
        for fixture_id in fixture_ids:
            placar = _uma(conn, "SELECT gols_casa, gols_fora FROM previsoes "
                                "WHERE fixture_id = ?", (fixture_id,))
            xg = _uma(conn, "SELECT casa, fora FROM estatisticas WHERE fixture_id = ? "
                            "AND tempo = 'jogo' AND nome = 'xg'", (fixture_id,))
            saida[fixture_id] = (placar, list(xg) if xg else None)
        return saida
    finally:
        conn.close()


def jogo_guardado(db_path: Caminho, fixture_id: int) -> Dado | None:
    """
    Tudo o que o banco guarda de um jogo, em bruto, so lendo: a previsao
    (dict), os mercados [(chave, prob, bateu)], o antes e o depois (os
    dicionarios de cada um). None se o banco nao conhece o jogo.
    """
    if not Path(db_path).exists():
        return None
    conn = _so_leitura(db_path)
    try:
        colunas = ("liga", "data_jogo", "casa", "fora", "lambda_casa", "lambda_fora",
                   "p_casa", "p_empate", "p_fora", "gols_casa", "gols_fora", "versao",
                   "arbitro", "escudo_casa", "escudo_fora")
        linha = _uma(conn, f"SELECT {', '.join(colunas)} FROM previsoes "
                           "WHERE fixture_id = ?", (fixture_id,))
        if not linha:
            return None
        try:
            mercados = conn.execute(
                "SELECT chave, prob, bateu FROM mercados WHERE fixture_id = ?",
                (fixture_id,),
            ).fetchall()
        except sqlite3.OperationalError:
            mercados = []
        antes = _uma(conn, "SELECT com_desfalques FROM antes_do_jogo "
                           "WHERE fixture_id = ?", (fixture_id,))
        depois = _uma(conn, "SELECT com_lances, com_estatisticas, "
                            "versao_estatisticas FROM depois_do_jogo "
                            "WHERE fixture_id = ?", (fixture_id,))
        try:
            desfalques = (detalhe.ler_desfalques(conn, fixture_id)
                          if antes and antes[0] else None)
            prevista = detalhe.ler_escalacao(conn, fixture_id, "antes")
            lances = (detalhe.ler_lances(conn, fixture_id)
                      if depois and depois[0] else None)
            estatisticas = (detalhe.ler_estatisticas(conn, fixture_id, depois[2])
                            if depois and depois[1] else None)
            escalacao = detalhe.ler_escalacao(conn, fixture_id, "depois")
        except sqlite3.OperationalError:
            # Banco ainda de antes da migracao 5, aberto so para ler: sem detalhe.
            desfalques = prevista = lances = estatisticas = escalacao = None
        return {
            "previsao": dict(zip(colunas, linha, strict=True)),
            "mercados": mercados,
            "desfalques": desfalques,
            "escalacao_prevista": prevista,
            "lances": lances,
            "estatisticas": estatisticas,
            "escalacao": escalacao,
        }
    finally:
        conn.close()
