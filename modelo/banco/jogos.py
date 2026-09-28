"""
O antes e o depois de cada jogo (escalacao, desfalques, lances,
estatisticas) e a conferencia dos mercados de cartao, escanteio, chute,
falta e defesa com os numeros do FotMob.
"""

import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fontes.fonte_fotmob import VERSAO_DO_RESUMO
from modelo.banco.conexao import (
    ESTRUTURA_DO_ANTES_DO_JOGO,
    ESTRUTURA_DO_DEPOIS_DO_JOGO,
    ESTRUTURA_DOS_MERCADOS,
    _abrir,
    _so_leitura,
    _uma,
)
from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS, extra_bateu


def guardar_antes_do_jogo(db_path, previsoes):
    """
    A ultima leitura antes do inicio dos desfalques e da escalacao de cada
    jogo previsto que os tem (JSON). Congela quando o jogo comeca.
    """
    agora = datetime.now(UTC).isoformat(timespec="seconds")
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DO_ANTES_DO_JOGO)
    with conn:
        for p in previsoes:
            if p.get("desfalques") is None and p.get("escalacao") is None:
                continue
            conn.execute(
                """
                INSERT INTO antes_do_jogo (fixture_id, liga, data_jogo,
                                           visto_em, desfalques, escalacao)
                VALUES (?,?,?,?,?,?)
                ON CONFLICT(fixture_id) DO UPDATE SET
                    visto_em = excluded.visto_em,
                    desfalques = excluded.desfalques,
                    escalacao = excluded.escalacao
                WHERE substr(excluded.visto_em, 1, 19)
                    < substr(antes_do_jogo.data_jogo, 1, 19)
                """,
                (p["fixture_id"], p.get("league"), p.get("utc_date"), agora,
                 json.dumps(p.get("desfalques"), ensure_ascii=False),
                 json.dumps(p.get("escalacao"), ensure_ascii=False)),
            )
    conn.close()


def encerrados_sem_detalhe(db_path, dias=10, dias_para_nome=3):
    """
    Jogos previstos, ja com placar, dos ultimos `dias`, ainda sem detalhe -
    e os dos ultimos `dias_para_nome` com lance sem nome de jogador: o
    FotMob manda "<TBD>" e as vezes preenche horas depois - e os guardados
    com uma versao de resumo mais velha (campo novo).
    """
    desde = (datetime.now(UTC) - timedelta(days=dias)).isoformat()[:19]
    desde_nome = (datetime.now(UTC) - timedelta(days=dias_para_nome)).isoformat()[:19]
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DO_DEPOIS_DO_JOGO)
    ids = [
        linha[0] for linha in conn.execute(
            """
            SELECT p.fixture_id FROM previsoes p
            LEFT JOIN depois_do_jogo d ON d.fixture_id = p.fixture_id
            WHERE p.gols_casa IS NOT NULL
              AND ((d.fixture_id IS NULL AND substr(p.data_jogo, 1, 19) >= ?)
                   OR (d.lances LIKE '%"jogador": ""%'
                       AND substr(p.data_jogo, 1, 19) >= ?)
                   OR (d.estatisticas NOT LIKE ?
                       AND substr(p.data_jogo, 1, 19) >= ?))
            """,
            (desde, desde_nome, f'%"versao": {VERSAO_DO_RESUMO}%', desde),
        )
    ]
    conn.close()
    return ids


def guardar_depois_do_jogo(db_path, detalhes):
    """detalhes: fixture_id -> {lances, estatisticas, escalacao}."""
    agora = datetime.now(UTC).isoformat(timespec="seconds")
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DO_DEPOIS_DO_JOGO)
    with conn:
        for fixture_id, d in detalhes.items():
            conn.execute(
                "INSERT OR REPLACE INTO depois_do_jogo VALUES (?,?,?,?,?)",
                (fixture_id, agora,
                 json.dumps(d.get("lances"), ensure_ascii=False),
                 json.dumps(d.get("estatisticas"), ensure_ascii=False),
                 json.dumps(d.get("escalacao"), ensure_ascii=False)),
            )
    conn.close()


# --------------------------------------------------------------------------
# Os mercados de cartao e escanteio: conferidos pela contagem de cada jogo
# --------------------------------------------------------------------------


def jogos_com_extra_pendente(db_path):
    """Jogos ja com placar e mercado de cartao/escanteio sem conferir."""
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DOS_MERCADOS)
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


def _amarelos_dos_lances(lances, gols_casa, gols_fora):
    """(casa, fora), ou None quando a lista de lances nao confere com o placar."""
    gols = sum(x["tipo"].startswith("gol") for x in lances)
    if gols != (gols_casa or 0) + (gols_fora or 0):
        return None
    return tuple(
        sum(x["tipo"] == "amarelo" and x["lado"] == lado for x in lances)
        for lado in ("casa", "fora")
    )


def contagens_do_fotmob(db_path, fixture_ids):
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
    conn.executescript(ESTRUTURA_DO_DEPOIS_DO_JOGO)
    saida = {}
    try:
        for fixture_id in fixture_ids:
            linha = conn.execute(
                "SELECT d.lances, d.estatisticas, p.gols_casa, p.gols_fora "
                "FROM depois_do_jogo d "
                "JOIN previsoes p ON p.fixture_id = d.fixture_id "
                "WHERE d.fixture_id = ?", (fixture_id,),
            ).fetchone()
            if not linha:
                continue
            contagem = {}
            lances = json.loads(linha[0]) if linha[0] else None
            if lances is not None:
                amarelos = _amarelos_dos_lances(lances, linha[2], linha[3])
                if amarelos is not None:
                    contagem["cartoes"] = amarelos
            estatisticas = (json.loads(linha[1]) if linha[1] else None) or {}
            for familia in ("escanteios", "chutes", "chutes_no_gol", "faltas",
                            "defesas"):
                if estatisticas.get(familia):
                    contagem[familia] = tuple(estatisticas[familia])
            if contagem:
                saida[fixture_id] = contagem
    finally:
        conn.close()
    return saida


def conferir_extras(db_path, contagens):
    """Confere os mercados de cartao e escanteio pendentes com as contagens."""
    conn = _abrir(db_path)
    conn.executescript(ESTRUTURA_DOS_MERCADOS)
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


def escudos_dos_jogos(db_path, fixture_ids):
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


def placar_e_xg(db_path, fixture_ids):
    """fixture_id -> ((gols_casa, gols_fora) ou None, xg do FotMob ou None)."""
    if not fixture_ids or not Path(db_path).exists():
        return {}
    conn = sqlite3.connect(db_path)
    try:
        saida = {}
        for fixture_id in fixture_ids:
            placar = _uma(conn, "SELECT gols_casa, gols_fora FROM previsoes "
                                "WHERE fixture_id = ?", (fixture_id,))
            depois = _uma(conn, "SELECT estatisticas FROM depois_do_jogo "
                                "WHERE fixture_id = ?", (fixture_id,))
            estatisticas = json.loads(depois[0]) if depois and depois[0] else None
            saida[fixture_id] = (placar, (estatisticas or {}).get("xg"))
        return saida
    finally:
        conn.close()


def jogo_guardado(db_path, fixture_id):
    """
    Tudo o que o banco guarda de um jogo, em bruto, so lendo: a previsao
    (dict), os mercados [(chave, prob, bateu)], o antes e o depois (os JSON
    ja lidos). None se o banco nao conhece o jogo.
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
        antes = _uma(conn, "SELECT desfalques, escalacao FROM antes_do_jogo "
                           "WHERE fixture_id = ?", (fixture_id,))
        depois = _uma(conn, "SELECT lances, estatisticas, escalacao "
                            "FROM depois_do_jogo WHERE fixture_id = ?", (fixture_id,))

        def lido(texto):
            return json.loads(texto) if texto else None

        return {
            "previsao": dict(zip(colunas, linha, strict=True)),
            "mercados": mercados,
            "desfalques": lido(antes[0]) if antes else None,
            "escalacao_prevista": lido(antes[1]) if antes else None,
            "lances": lido(depois[0]) if depois else None,
            "estatisticas": lido(depois[1]) if depois else None,
            "escalacao": lido(depois[2]) if depois else None,
        }
    finally:
        conn.close()
