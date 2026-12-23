"""
A estrutura do banco, em passos numerados. O numero do ultimo passo feito
fica dentro do proprio arquivo (PRAGMA user_version); ao abrir, `migrar`
faz so os que faltam, em ordem, cada um numa transacao.

Mudar a estrutura = acrescentar um passo no fim de MIGRACOES. Passo que ja
rodou no banco de producao nunca muda: ele ja esta depois do passo.

O passo 1 e o banco como estava em 30/09/2026, antes daqui: cada modulo
criava a sua tabela ao abrir e acrescentava coluna quando faltava. Por isso
ele aceita qualquer banco daquela epoca (vazio, antigo, completo) e deixa
todos iguais.
"""

import sqlite3
from collections.abc import Callable

from .base import rodar
from .bilhetes import bilhetes_em_tabelas
from .estrutura_inicial import estrutura_de_30_09_2026
from .fora_de_jogo_e_roteiro import FORA_DE_JOGO, ROTEIRO
from .identidade import JOGOS_EM_VARIAS_FONTES
from .jogos import jogos_em_tabelas
from .odds import ODDS_DE_1_5_E_3_5, ODDS_DO_MERCADO
from .previsoes import INDICES, PREVISOES_NUMA_FORMA_SO

# (numero, o que muda, como). So acrescentar no fim.
MIGRACOES: list[tuple[int, str, str | Callable[[sqlite3.Connection], None]]] = [
    (1, "a estrutura de 30/09/2026", estrutura_de_30_09_2026),
    (2, "previsoes na mesma forma em todo banco", PREVISOES_NUMA_FORMA_SO),
    (3, "indices das previsoes: a conferir, liga e data", INDICES),
    (4, "bilhetes automaticos em tabelas, nao em JSON", bilhetes_em_tabelas),
    (5, "o antes e o depois dos jogos e os extras em tabelas", jogos_em_tabelas),
    (6, "jogos cancelados, adiados ou suspensos", FORA_DE_JOGO),
    (7, "o roteiro da selecao", ROTEIRO),
    (8, "o mesmo jogo em varias fontes e de onde veio o placar",
     JOGOS_EM_VARIAS_FONTES),
    (9, "a media das odds das casas", ODDS_DO_MERCADO),
    (10, "as odds de 1.5 e 3.5 gols", ODDS_DE_1_5_E_3_5),
]


def versao(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def migrar(conn: sqlite3.Connection) -> int:
    """Faz os passos que faltam; devolve quantos fez."""
    feitos = 0
    if versao(conn) >= MIGRACOES[-1][0]:
        return feitos
    conn.commit()
    antes, conn.isolation_level = conn.isolation_level, None  # BEGIN/COMMIT a mao
    try:
        for numero, _, passo in MIGRACOES:
            if numero <= versao(conn):
                continue
            conn.execute("BEGIN IMMEDIATE")
            try:
                if callable(passo):
                    passo(conn)
                else:
                    rodar(conn, passo)
                conn.execute(f"PRAGMA user_version = {int(numero)}")
                conn.execute("COMMIT")
            except BaseException:
                conn.execute("ROLLBACK")
                raise
            feitos += 1
    finally:
        conn.isolation_level = antes
    return feitos
