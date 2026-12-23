"""
As previsoes orfas: o jogo que a fonte deixou de listar e que ficou parado no
banco para sempre. Em 27/09/2026 duas fontes listaram a Serie A ao mesmo tempo
(football-data.org e FotMob, cada uma com o id dela); uma parou, e as 18
previsoes dela nunca mais foram atualizadas nem ganharam placar. O vigia as
via como "jogo sem placar".

Orfa = sem placar, sem atualizacao ha 2 dias ou mais, e a ultima atualizacao
mais de 1 dia antes do jogo. A segunda condicao e o que separa a orfa do jogo
de verdade que so espera o resultado: o jogo vivo e refeito a cada execucao
ate a hora do apito, entao a ultima atualizacao dele fica a horas do inicio.
Ficam de fora o jogo com bilhete e o jogo cancelado ou adiado, e o jogo de
liga que nao foi atualizada em nenhum jogo nos ultimos 2 dias: ai nao e a
fonte de um id que parou, e a liga inteira (ou o pipeline) fora do ar.
"""

import logging
import re
import sqlite3
from datetime import UTC, datetime, timedelta

from banco.conexao import Caminho, Dado, _abrir

log = logging.getLogger(__name__)

# Tudo que a tabela previsoes tem por fixture_id.
TABELAS_DO_JOGO = (
    "mercados", "previsao_extras", "antes_do_jogo", "depois_do_jogo",
    "desfalques", "escalacoes", "escalacao_titulares", "lances", "estatisticas",
    "odds_do_mercado",
)
DIAS_SEM_ATUALIZAR = 2
DIAS_ANTES_DO_JOGO = 1
# Mais que isto de uma vez nao e limpeza, e uma fonte inteira fora do ar: nao
# apaga nada e deixa o log dizer.
MAXIMO_POR_EXECUCAO = 60


def _instante(texto: str) -> datetime:
    quando = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    return quando if quando.tzinfo else quando.replace(tzinfo=UTC)


def _palavras(nome: str) -> set[str]:
    return {p for p in re.findall(r"[a-z0-9]+", str(nome).lower()) if len(p) >= 4}


def _parecidos(a: str, b: str) -> bool:
    """Palavra de 4+ letras em comum ou que comeca a outra ("Genoa", "Genoa CFC")."""
    return any(x.startswith(y) or y.startswith(x)
               for x in _palavras(a) for y in _palavras(b))


def _adotar_gemeos(conn: sqlite3.Connection, agora: datetime,
                   ligas_vivas: set[str]) -> int:
    """
    A selecao de bilhete presa a uma orfa passa para o gemeo do jogo (a mesma
    liga e hora, os dois times parecidos, ja com placar): o bilhete ao vivo de
    Como x Roma (11/10/2026) nasceu com o id da fonte que parou e nunca fecharia.
    A orfa fica, sem bilhete, para a proxima rodada limpar.
    """
    presas = conn.execute(
        """
        SELECT fixture_id, liga, casa, fora, data_jogo, atualizado_em
        FROM previsoes p WHERE gols_casa IS NULL
          AND EXISTS (SELECT 1 FROM bilhete_selecoes b
                      WHERE b.fixture_id = p.fixture_id)
        """).fetchall()
    adotadas = 0
    for f, liga, casa, fora, data, atualizado in presas:
        if (liga not in ligas_vivas
                or agora - _instante(atualizado) < timedelta(days=DIAS_SEM_ATUALIZAR)):
            continue
        gemeo = next((g for g, c2, f2 in conn.execute(
            "SELECT fixture_id, casa, fora FROM previsoes WHERE liga = ? "
            "AND data_jogo = ? AND fixture_id != ? AND gols_casa IS NOT NULL",
            (liga, data, f)) if _parecidos(casa, c2) and _parecidos(fora, f2)), None)
        if gemeo is not None:
            conn.execute("UPDATE bilhete_selecoes SET fixture_id = ? "
                         "WHERE fixture_id = ?", (gemeo, f))
            adotadas += 1
    return adotadas


def remover_previsoes_orfas(db_path: Caminho,
                            agora: datetime | None = None) -> list[Dado]:
    """Remove as orfas e devolve quais eram (fixture_id, liga, casa, fora, data)."""
    agora = agora or datetime.now(UTC)
    conn = _abrir(db_path)
    try:
        candidatas = conn.execute(
            """
            SELECT fixture_id, liga, casa, fora, data_jogo, atualizado_em
            FROM previsoes p
            WHERE gols_casa IS NULL
              AND NOT EXISTS (SELECT 1 FROM bilhete_selecoes b
                              WHERE b.fixture_id = p.fixture_id)
              AND NOT EXISTS (SELECT 1 FROM jogos_fora_de_jogo f
                              WHERE f.fixture_id = p.fixture_id)
            """
        ).fetchall()
        ligas_vivas = {liga for (liga,) in conn.execute(
            "SELECT DISTINCT liga FROM previsoes "
            "WHERE substr(atualizado_em, 1, 19) >= ?",
            ((agora - timedelta(days=DIAS_SEM_ATUALIZAR)).strftime(
                "%Y-%m-%dT%H:%M:%S"),))}
        with conn:
            _adotar_gemeos(conn, agora, ligas_vivas)
        orfas = [
            {"fixture_id": f, "league": liga, "home": casa, "away": fora,
             "utc_date": data}
            for f, liga, casa, fora, data, atualizado in candidatas
            if liga in ligas_vivas
            and agora - _instante(atualizado) >= timedelta(days=DIAS_SEM_ATUALIZAR)
            and _instante(data) - _instante(atualizado)
            > timedelta(days=DIAS_ANTES_DO_JOGO)
        ]
        if len(orfas) > MAXIMO_POR_EXECUCAO:
            log.warning(f"  [AVISO] {len(orfas)} previsões órfãs de uma vez (o limite "
                        f"é {MAXIMO_POR_EXECUCAO}): nada apagado, olhar a fonte")
            return []
        with conn:
            for orfa in orfas:
                for tabela in (*TABELAS_DO_JOGO, "previsoes"):
                    conn.execute(f"DELETE FROM {tabela} WHERE fixture_id = ?",
                                 (orfa["fixture_id"],))
    finally:
        conn.close()
    return orfas
