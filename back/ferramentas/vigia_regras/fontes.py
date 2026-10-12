"""
As regras das fontes de placar: o mesmo jogo visto por mais de uma fonte
(tabela jogos_fontes, banco/identidade.py).

  * fontes_divergentes: duas fontes dao placares diferentes ao mesmo jogo. A
    precedencia (football-data.org, FotMob, planilha, Flashscore) escolhe, mas
    nunca calada: alguem errou e vale olhar quem;
  * placar_em_outra_fonte: a previsao esta aberta e uma fonte do mesmo jogo ja
    tem o placar. A conferencia por jogo devia ter resolvido; se isto aparece,
    o casamento nao ligou os dois (nome diferente demais) ou a conferencia
    nao rodou.

So biblioteca padrao, como o resto do vigia.
"""

from datetime import timedelta

from ferramentas.vigia_regras import AVISO, OK, Achado

FORMATO = "%Y-%m-%dT%H:%M:%S"
DIAS_PARA_TRAS = 14
# O jogo tem de ter terminado: 2h30 depois do apito, com folga.
HORAS_ATE_O_FIM = 3
LIMITE_DE_LINHAS = 10


def _resumo(linhas):
    lista = list(linhas[:LIMITE_DE_LINHAS])
    if len(linhas) > LIMITE_DE_LINHAS:
        lista.append(f"... e mais {len(linhas) - LIMITE_DE_LINHAS}")
    return lista


def fontes_divergentes(conn, agora):
    """Jogos dos ultimos 14 dias com duas fontes em desacordo sobre o placar."""
    de = (agora - timedelta(days=DIAS_PARA_TRAS)).strftime(FORMATO)
    jogos = conn.execute(
        """
        SELECT jogo_id, MIN(liga), MIN(casa), MIN(fora), MIN(data_jogo),
               group_concat(fonte || ' ' || gols_casa || 'x' || gols_fora, ', ')
        FROM jogos_fontes
        WHERE gols_casa IS NOT NULL AND substr(data_jogo, 1, 19) >= ?
        GROUP BY jogo_id
        HAVING COUNT(DISTINCT gols_casa || 'x' || gols_fora) > 1
        ORDER BY MIN(data_jogo)
        """, (de,)).fetchall()
    if not jogos:
        return [Achado(OK, "fontes-divergentes",
                       "As fontes concordam com o placar dos jogos em comum")]
    return [Achado(AVISO, "fontes-divergentes",
                   f"{len(jogos)} jogo(s) com placares diferentes entre as fontes",
                   _resumo([f"{liga}: {casa} x {fora} ({str(quando)[:10]}): {placares}"
                            for _, liga, casa, fora, quando, placares in jogos])
                   + ["Vale o da fonte de maior precedência (football-data.org, "
                      "FotMob, planilha, Flashscore); a previsão já conferida "
                      "não muda."])]


def placar_em_outra_fonte(conn, agora):
    """Previsao aberta cujo jogo ja tem placar em outra fonte."""
    de = (agora - timedelta(days=DIAS_PARA_TRAS)).strftime(FORMATO)
    ate = (agora - timedelta(hours=HORAS_ATE_O_FIM)).strftime(FORMATO)
    abertas = conn.execute(
        """
        SELECT DISTINCT p.fixture_id, p.liga, p.casa, p.fora, p.data_jogo, b.fonte
        FROM previsoes p
        JOIN jogos_fontes a ON a.id_na_fonte = CAST(p.fixture_id AS TEXT)
         AND a.fonte = CASE WHEN p.fixture_id >= 3000000000 THEN 'fotmob'
                            WHEN p.fixture_id >= 900000000 THEN 'planilha'
                            ELSE 'football-data.org' END
        JOIN jogos_fontes b ON b.jogo_id = a.jogo_id AND b.gols_casa IS NOT NULL
        WHERE p.gols_casa IS NULL
          AND substr(p.data_jogo, 1, 19) BETWEEN ? AND ?
          AND p.fixture_id NOT IN (SELECT fixture_id FROM jogos_fora_de_jogo)
        ORDER BY p.data_jogo
        """, (de, ate)).fetchall()
    if not abertas:
        return [Achado(OK, "placar-em-outra-fonte",
                       "Nenhuma previsão aberta tem o placar numa fonte do mesmo jogo")]
    return [Achado(AVISO, "placar-em-outra-fonte",
                   f"{len(abertas)} previsão(ões) abertas com placar em outra fonte",
                   _resumo([f"{liga}: {casa} x {fora} ({str(quando)[:10]}, "
                            f"id {fixture}, placar no {fonte})"
                            for fixture, liga, casa, fora, quando, fonte in abertas]))]


REGRAS_DAS_FONTES = (fontes_divergentes, placar_em_outra_fonte)
