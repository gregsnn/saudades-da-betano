"""
As regras das fontes de placar: o mesmo jogo visto por mais de uma fonte
(tabela jogos_fontes, banco/identidade.py).

  * fontes_divergentes: duas fontes dao placares diferentes ao mesmo jogo. A
    precedencia (football-data.org, BSD, planilha, Flashscore) escolhe, mas
    nunca calada: alguem errou e vale olhar quem;
  * placar_em_outra_fonte: a previsao esta aberta e uma fonte do mesmo jogo ja
    tem o placar. A conferencia por jogo devia ter resolvido; se isto aparece,
    o casamento nao ligou os dois (nome diferente demais) ou a conferencia
    nao rodou;
  * jogos_sem_odds: um jogo grande dos proximos dois dias esta sem a media das
    odds, e fica no calculo do app, que erra mais (modelo/mercado.py), ou com
    uma leitura velha.

So biblioteca padrao, como o resto do vigia.
"""

from datetime import timedelta

from ferramentas.vigia_regras import AVISO, OK, Achado
from nucleo.foco import em_foco

FORMATO = "%Y-%m-%dT%H:%M:%S"
DIAS_PARA_TRAS = 14
# O jogo tem de ter terminado: 2h30 depois do apito, com folga.
HORAS_ATE_O_FIM = 3
# As casas abrem as odds dos jogos grandes dias antes.
HORAS_COM_ODDS = 48
# Leitura mais velha que isto: a BSD parou de responder ou de reler.
HORAS_DA_LEITURA = 48
# A marca da previsao que saiu das odds (modelo/mercado.py, VERSAO): ter a linha
# no banco nao basta, com poucas casas o jogo fica no calculo do app.
VERSAO_DAS_ODDS = "mercado-v1"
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
                      "BSD, planilha, Flashscore); a previsão já conferida "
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
         AND a.fonte != 'flashscore'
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


def jogos_sem_odds(conn, agora):
    """Jogos em foco das proximas 48 horas sem a media das odds das casas."""
    linhas = conn.execute(
        """
        SELECT p.liga, p.casa, p.fora, p.data_jogo,
               p.versao = ? AND substr(o.visto_em, 1, 19) >= ?
        FROM previsoes p LEFT JOIN odds_do_mercado o ON o.fixture_id = p.fixture_id
        WHERE p.gols_casa IS NULL AND substr(p.data_jogo, 1, 19) BETWEEN ? AND ?
          AND p.fixture_id NOT IN (SELECT fixture_id FROM jogos_fora_de_jogo)
        ORDER BY p.data_jogo
        """, (VERSAO_DAS_ODDS,
              (agora - timedelta(hours=HORAS_DA_LEITURA)).strftime(FORMATO),
              agora.strftime(FORMATO),
              (agora + timedelta(hours=HORAS_COM_ODDS)).strftime(FORMATO))).fetchall()
    linhas = [linha for linha in linhas if em_foco(linha[0])]
    sem = [linha for linha in linhas if not linha[4]]
    if not sem:
        return [Achado(OK, "sem-odds",
                       "Todo jogo grande dos próximos dois dias tem a média das odds")]
    return [Achado(AVISO, "sem-odds",
                   f"{len(sem)} de {len(linhas)} jogo(s) grandes dos próximos dois "
                   "dias sem a média das odds, ou com uma de mais de dois dias",
                   _resumo([f"{liga}: {casa} x {fora} ({str(quando)[:16]})"
                            for liga, casa, fora, quando, _ in sem]))]


REGRAS_DAS_FONTES = (fontes_divergentes, placar_em_outra_fonte, jogos_sem_odds)
