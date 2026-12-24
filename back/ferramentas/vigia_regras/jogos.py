"""As regras dos jogos: o placar que a fonte nao mandou, o mercado sem numeros."""

from datetime import UTC, timedelta

from ferramentas.vigia_regras import (
    ALERTA,
    AVISO,
    OK,
    Achado,
)
from nucleo.foco import em_foco

# Jogo sem placar 26 horas depois do inicio: a fonte nao mandou (ou foi
# adiado). Uns poucos sao normais; muitos, a fonte parou.
SEM_PLACAR_DEPOIS = timedelta(hours=26)
SEM_PLACAR_ALERTA = 10
# Mercado sem conferir 3 dias depois de um jogo com placar: a BSD nao
# mandou os numeros (cartao, escanteio...).
MERCADO_PARADO_DEPOIS = timedelta(days=3)
# A odd final chega na atualizacao seguinte ao apito (a BSD a grava na hora).
ODD_FINAL_ATE = timedelta(hours=6)


def jogos_sem_placar(conn, agora):
    limite = (agora - SEM_PLACAR_DEPOIS).astimezone(UTC).isoformat()[:19]
    # Cancelado, adiado ou suspenso nao tem placar mesmo (migracao 6). O
    # remarcado para depois (a data guardada passou da de quando saiu de
    # jogo) volta a contar: ele ainda vai ser jogado (03/10/2026).
    tem_fora = conn.execute("SELECT 1 FROM sqlite_master WHERE name = "
                            "'jogos_fora_de_jogo'").fetchone()
    sem_os_fora = (" AND NOT EXISTS (SELECT 1 FROM jogos_fora_de_jogo f "
                   "WHERE f.fixture_id = previsoes.fixture_id AND (f.inicio IS NULL "
                   "OR substr(f.inicio, 1, 16) >= substr(previsoes.data_jogo, 1, 16)))"
                   if tem_fora else "")
    linhas = conn.execute(
        "SELECT liga, casa, fora, data_jogo FROM previsoes WHERE gols_casa IS NULL "
        f"AND substr(data_jogo, 1, 19) < ?{sem_os_fora} ORDER BY data_jogo DESC",
        (limite,),
    ).fetchall()
    # Liga que saiu do painel nao e mais lida: o jogo velho dela fica assim.
    linhas = [linha for linha in linhas if em_foco(linha[0])]
    if not linhas:
        return [Achado(OK, "sem-placar", "Todo jogo que já acabou tem placar")]
    nivel = ALERTA if len(linhas) >= SEM_PLACAR_ALERTA else AVISO
    return [Achado(nivel, "sem-placar",
                   f"{len(linhas)} jogo(s) sem placar mais de 26h depois do início",
                   [f"{liga}: {casa} x {fora} ({data[:16]})"
                    for liga, casa, fora, data in linhas[:8]]
                   + ([f"... e mais {len(linhas) - 8}"] if len(linhas) > 8 else []))]


def mercados_parados(conn, agora):
    limite = (agora - MERCADO_PARADO_DEPOIS).astimezone(UTC).isoformat()[:19]
    linhas = conn.execute(
        """
        SELECT CASE WHEN instr(m.chave, '_')
                    THEN substr(m.chave, 1, instr(m.chave, '_') - 1)
                    ELSE m.chave END AS familia,
               COUNT(*), COUNT(DISTINCT m.fixture_id)
        FROM mercados m JOIN previsoes p ON p.fixture_id = m.fixture_id
        WHERE m.bateu IS NULL AND p.gols_casa IS NOT NULL
          AND substr(p.data_jogo, 1, 19) < ?
        GROUP BY 1 ORDER BY 2 DESC
        """, (limite,)).fetchall()
    if not linhas:
        return [Achado(OK, "mercados-parados", "Nenhum mercado parado sem conferir")]
    total = sum(n for _, n, _ in linhas)
    return [Achado(AVISO, "mercados-parados",
                   f"{total} mercado(s) sem conferir 3 dias depois do jogo",
                   [f"{familia}: {n} mercados em {jogos} jogos"
                    for familia, n, jogos in linhas[:8]]
                   + ["Normalmente é a BSD sem os números daquele jogo."])]


def odds_finais_faltando(conn, agora):
    """Jogo com odds antes do apito e sem a final: o bilhete dele nao se compara."""
    de, ate = ((agora - d).astimezone(UTC).isoformat()[:19]
               for d in (MERCADO_PARADO_DEPOIS, ODD_FINAL_ATE))
    linhas = conn.execute(
        """
        SELECT p.casa, p.fora, o.data_jogo
        FROM odds_do_mercado o JOIN previsoes p ON p.fixture_id = o.fixture_id
        WHERE o.casa_fechamento IS NULL
          AND substr(o.data_jogo, 1, 19) BETWEEN ? AND ?
        ORDER BY o.data_jogo DESC
        """, (de, ate)).fetchall()
    if not linhas:
        return []
    return [Achado(AVISO, "odds-finais",
                   f"{len(linhas)} jogo(s) sem a odd final 6h depois do início",
                   [f"{casa} x {fora} ({quando[:16]})"
                    for casa, fora, quando in linhas[:8]])]
