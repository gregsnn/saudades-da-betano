"""
A media das odds das casas de cada jogo previsto (tabela odds_do_mercado). A
leitura de antes congela no apito, como a previsao: depois dele a BSD mistura
o preco do jogo rolando. O fechamento chega depois, e cada preco entra uma vez.
"""

from collections.abc import Iterable, Mapping
from datetime import UTC, datetime, timedelta

from banco.conexao import Caminho, Dado, _abrir

VENCEDOR = ("casa", "empate", "fora")
# As linhas que so comparam com o preco da casa: a que nao veio na leitura sai,
# para um preco velho nao passar por conferido agora.
SO_COMPARAM = ("mais_1_5", "menos_1_5", "mais_3_5", "menos_3_5")
PRECOS = (*VENCEDOR, "mais_2_5", "menos_2_5", *SO_COMPARAM)
ABERTURA = [f"{p}_abertura" for p in PRECOS]
FECHAMENTO = [f"{p}_fechamento" for p in PRECOS]


def guardar_odds(db_path: Caminho, previsoes: Iterable[Dado],
                 medias: Mapping[int, Dado], ids: Mapping[int, int]) -> int:
    """Grava as medias dos jogos por vir e os fechamentos; devolve quantas."""
    agora = datetime.now(UTC).isoformat(timespec="seconds")
    colunas = ["fixture_id", "id_bsd", "data_jogo", "visto_em", "casas",
               *PRECOS, *ABERTURA]
    linhas = []
    for p in previsoes:
        id_bsd = ids.get(p["fixture_id"])
        media = medias.get(id_bsd) if id_bsd is not None else None
        if media and all(c in media["atual"] for c in VENCEDOR):
            linhas.append([p["fixture_id"], id_bsd, p["utc_date"], agora,
                           media["casas"],
                           *(media["atual"].get(c) for c in PRECOS),
                           *(media["abertura"].get(c) for c in PRECOS)])
    trocas = [f"{c} = excluded.{c}" if c in SO_COMPARAM
              else f"{c} = COALESCE(excluded.{c}, {c})" for c in colunas[5:]]
    fechadas = [[*(m["fechamento"].get(c) for c in PRECOS), id_bsd]
                for id_bsd, m in medias.items() if m["fechamento"]]
    conn = _abrir(db_path)
    try:
        with conn:
            # So antes do apito, pela data de agora (o adiado troca de data). O
            # preco que nao veio desta vez fica com a leitura de antes. As casas
            # sao o maximo ja visto: os grupos de casas da BSD que nao mudaram
            # nas ultimas horas nao vem, e a contagem cairia com o preco igual.
            conn.executemany(
                f"""
                INSERT INTO odds_do_mercado ({', '.join(colunas)})
                SELECT {', '.join(f'?{i + 1}' for i in range(len(colunas)))}
                WHERE substr(?4, 1, 19) < substr(?3, 1, 19)
                ON CONFLICT(fixture_id) DO UPDATE SET
                {', '.join(f'{c} = excluded.{c}' for c in colunas[1:4])},
                casas = MAX(COALESCE(excluded.casas, 0), COALESCE(casas, 0)),
                {', '.join(trocas)}
                """, linhas)
            colunas_do_fechamento = ", ".join(
                f"{c} = COALESCE({c}, ?)" for c in FECHAMENTO)
            conn.executemany(
                f"UPDATE odds_do_mercado SET {colunas_do_fechamento} "
                "WHERE id_bsd = ?", fechadas)
    finally:
        conn.close()
    return len(linhas)


def odds_dos_proximos(db_path: Caminho) -> dict[int, Dado]:
    """
    {fixture_id: a ultima leitura antes do apito}. O jogo que comecou ha pouco
    vem junto: a fonte ainda pode lista-lo como marcado, e sem as odds a
    previsao dele seria regravada pelo calculo do app.
    """
    desde = (datetime.now(UTC) - timedelta(days=1)).isoformat()[:19]
    campos = ("fixture_id", "visto_em", "casas", *PRECOS)
    conn = _abrir(db_path)
    try:
        linhas = conn.execute(
            f"SELECT {', '.join(campos)} FROM odds_do_mercado "
            "WHERE substr(data_jogo, 1, 19) > ?", (desde,)).fetchall()
        return {linha[0]: dict(zip(campos, linha, strict=True)) for linha in linhas}
    finally:
        conn.close()


def odds_finais(db_path: Caminho) -> dict[int, Dado]:
    """{fixture_id: a media das casas no apito}, dos jogos que ja a tem."""
    conn = _abrir(db_path)
    try:
        linhas = conn.execute(
            f"SELECT fixture_id, visto_em, casas, {', '.join(FECHAMENTO)} "
            "FROM odds_do_mercado WHERE casa_fechamento IS NOT NULL").fetchall()
        campos = ("fixture_id", "visto_em", "casas", *PRECOS)
        return {linha[0]: dict(zip(campos, linha, strict=True)) for linha in linhas}
    finally:
        conn.close()
