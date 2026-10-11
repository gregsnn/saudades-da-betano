"""
As regras de omissao: o que deveria estar no painel e nao esta. As outras
regras conferem o que existe e esta errado; em 08/10/2026 a Super Lig e mais
seis divisoes tinham rodada no dia seguinte e nenhum jogo no painel, e nada
avisou - so apareceu porque o dono sabia que a liga ia rodar.

  * jogos_ausentes: o FotMob mostra mais jogos de uma liga nossa, amanha e
    depois, do que temos previstos (a unica que olha para fora do banco);
  * liga_muda: jogou nos ultimos 14 dias e nao tem nenhum jogo nos proximos 7;
  * copas_sem_liga: time de copa que nao tem a liga nacional dele no banco;
  * jogos_duplicados: o mesmo jogo duas vezes no banco, cada um com o id de uma
    fonte (27/09/2026: a Serie A listada por football-data.org e FotMob);
  * planilha_parada: a football-data.co.uk, de onde vem chute, escanteio e
    cartao das ligas europeias, parou de atualizar (20/09/2026: tres semanas
    sem uma linha, 62 bilhetes abertos, e nenhum aviso).

So biblioteca padrao, como o resto do vigia.
"""

import csv
import io
import json
import re
import urllib.request
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from ferramentas.vigia_regras import AVISO, OK, Achado, data

CONFIG = Path(__file__).resolve().parents[2] / "config" / "ligas_fotmob.txt"
ENDERECO = "https://www.fotmob.com/api/data/matches"
# Os dias a frente que o vigia confere no FotMob (hoje fica de fora: o jogo
# de hoje ja entrou em alguma rodada). Um teste confere que cabem na janela de
# previsao (nucleo.opcoes.DIAS_A_FRENTE).
DIAS_A_CONFERIR = (1, 2)
# "Liga muda": jogou nos ultimos 14 dias e nao tem nada nos proximos 7.
DIAS_PARA_TRAS = 14
DIAS_A_FRENTE_SEM_JOGO = 7
# As copas que juntam times de ligas diferentes: as com C no arquivo de
# ligas do FotMob e as duas da football-data.org. A Copa do Brasil fica de
# fora de proposito: tem time de divisao que nao acompanhamos.
COPAS_DA_FOOTBALL_DATA = {"UEFA Champions League", "Copa Libertadores"}
COPA_DO_BRASIL = "Copa do Brasil"
FORMATO = "%Y-%m-%dT%H:%M:%S"
TAMANHO_DA_PALAVRA = 4
# Palavras que times diferentes da mesma liga repetem (Swansea City e Bristol
# City, West Ham United e Sheffield United): nao provam que e o mesmo time.
PALAVRAS_COMUNS = frozenset({
    "city", "united", "town", "wanderers", "rovers", "albion", "county",
    "athletic", "sporting", "calcio", "club", "real", "sport", "dynamo",
})
# A planilha da Premier League e o termometro da fonte inteira. Mais de 7 dias
# sem linha nova, com a liga jogando, e fonte parada.
PLANILHA = "https://www.football-data.co.uk/mmz4281/{temporada}/E0.csv"
LIGA_TERMOMETRO = "Premier League"
DIAS_DA_PLANILHA_PARADA = 7


def ligas_do_fotmob(caminho=None):
    """{id: (nome, prefixo)} do config/ligas_fotmob.txt (prefixo: "", S, C ou K)."""
    caminho = Path(caminho or CONFIG)
    if not caminho.exists():
        return {}
    saida = {}
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        codigo, _, nome = linha.split("#", 1)[0].strip().partition(" ")
        prefixo = codigo[:1].upper() if codigo[:1].isalpha() else ""
        numero = codigo[len(prefixo):]
        if numero.isdigit() and prefixo in ("", "S", "C", "K"):
            saida[int(numero)] = (nome.strip(), prefixo)
    return saida


def jogos_do_fotmob(agora, buscar=None):
    """
    {(dia UTC, id da liga): jogos} dos proximos DIAS_A_CONFERIR no FotMob,
    sem os cancelados. Dois pedidos por execucao. `buscar` troca a rede nos
    testes. Levanta OSError (rede, 403/429) ou ValueError (resposta estranha).
    """
    buscar = buscar or _buscar
    contagem: Counter = Counter()
    for dias in DIAS_A_CONFERIR:
        dia = (agora + timedelta(days=dias)).strftime("%Y%m%d")
        for bloco in buscar(dia).get("leagues") or []:
            for jogo in bloco.get("matches") or []:
                status = jogo.get("status") or {}
                quando = status.get("utcTime")
                if quando and not status.get("cancelled"):
                    contagem[(str(quando)[:10], bloco["primaryId"])] += 1
    return dict(contagem)


def _buscar(dia):
    pedido = urllib.request.Request(
        f"{ENDERECO}?date={dia}",
        headers={"User-Agent": "Mozilla/5.0 futebol-gols-vigia/1.0"})
    with urllib.request.urlopen(pedido, timeout=30) as resposta:
        return json.loads(resposta.read())


def jogos_ausentes(conn, fotmob, ligas=None):
    """
    `fotmob`: o que jogos_do_fotmob devolveu, ou o texto do erro (o vigia
    nunca diz "tudo ok" sem ter comparado).
    """
    if isinstance(fotmob, str):
        return [Achado(AVISO, "omissao-fotmob",
                       "Não deu para comparar os jogos de amanhã com o FotMob",
                       [fotmob])]
    ligas = ligas if ligas is not None else ligas_do_fotmob()
    faltas = []
    for (dia, id_da_liga), n_fotmob in sorted(fotmob.items()):
        if id_da_liga not in ligas:
            continue          # liga que nao acompanhamos: nao e omissao
        nome = ligas[id_da_liga][0]
        n_nosso = conn.execute(
            "SELECT COUNT(*) FROM previsoes WHERE liga = ? "
            "AND substr(data_jogo, 1, 10) = ?", (nome, dia)).fetchone()[0]
        if n_fotmob > n_nosso:
            faltas.append(f"{nome} ({dia}): o FotMob mostra {n_fotmob} jogo(s), "
                          f"temos {n_nosso} previsto(s)")
    if not faltas:
        return [Achado(OK, "omissao-jogos", "Os jogos de amanhã e depois do FotMob "
                       "estão todos no painel")]
    return [Achado(AVISO, "omissao-jogos",
                   f"{len(faltas)} liga(s) com jogo no FotMob que o painel não tem",
                   faltas[:10] + ([f"... e mais {len(faltas) - 10}"]
                                  if len(faltas) > 10 else []))]


def liga_muda(conn, agora, ligas=None):
    ligas = ligas if ligas is not None else ligas_do_fotmob()
    # Selecao para nos intervalos da data FIFA: nao e liga muda.
    selecoes = {nome for nome, prefixo in ligas.values() if prefixo == "S"}
    hoje = agora.strftime(FORMATO)
    de = (agora - timedelta(days=DIAS_PARA_TRAS)).strftime(FORMATO)
    ate = (agora + timedelta(days=DIAS_A_FRENTE_SEM_JOGO)).strftime(FORMATO)
    linhas = conn.execute(
        """
        SELECT liga, MAX(CASE WHEN substr(data_jogo, 1, 19) <= ? THEN data_jogo END)
        FROM previsoes GROUP BY liga
        HAVING SUM(substr(data_jogo, 1, 19) BETWEEN ? AND ?) > 0
           AND SUM(substr(data_jogo, 1, 19) > ? AND substr(data_jogo, 1, 19) <= ?) = 0
        ORDER BY 2 DESC
        """, (hoje, de, hoje, hoje, ate)).fetchall()
    mudas = [(liga, ultimo) for liga, ultimo in linhas if liga not in selecoes]
    if not mudas:
        return [Achado(OK, "liga-muda", "Toda liga que jogou nas últimas 2 semanas "
                       "tem jogo previsto na próxima semana")]
    return [Achado(AVISO, "liga-muda",
                   f"{len(mudas)} liga(s) jogaram e não têm jogo previsto à frente",
                   [f"{liga}: último jogo em {str(ultimo)[:10]} "
                    f"({(agora - data(ultimo)).days} dia(s))"
                    for liga, ultimo in mudas[:10]]
                   + ["Pausa ou fim de temporada é normal; se o FotMob mostra "
                      "jogo, o aviso de jogos ausentes também aparece."])]


def copas_sem_liga(conn, agora, ligas=None):
    ligas = ligas if ligas is not None else ligas_do_fotmob()
    copas = sorted(
        ({nome for nome, prefixo in ligas.values() if prefixo == "C"}
         | COPAS_DA_FOOTBALL_DATA) - {COPA_DO_BRASIL})
    marcas = ",".join("?" * len(copas))
    # Quem tem liga nacional: linha de qualquer competicao que nao seja copa,
    # e a Copa do Brasil e copa (so nao entra na regra).
    todas = [*copas, COPA_DO_BRASIL]
    marcas_todas = ",".join("?" * len(todas))
    hoje = agora.strftime(FORMATO)
    sem_liga = conn.execute(
        f"""
        WITH da_copa AS (
            SELECT liga, casa AS time FROM previsoes
            WHERE liga IN ({marcas}) AND gols_casa IS NULL
              AND substr(data_jogo, 1, 19) > ?
            UNION
            SELECT liga, fora FROM previsoes
            WHERE liga IN ({marcas}) AND gols_casa IS NULL
              AND substr(data_jogo, 1, 19) > ?
        ),
        com_liga AS (
            SELECT casa AS time FROM previsoes WHERE liga NOT IN ({marcas_todas})
            UNION
            SELECT fora FROM previsoes WHERE liga NOT IN ({marcas_todas})
        )
        SELECT liga, time FROM da_copa
        WHERE time NOT IN (SELECT time FROM com_liga) ORDER BY liga, time
        """, (*copas, hoje, *copas, hoje, *todas, *todas)).fetchall()
    if not sem_liga:
        return [Achado(OK, "copas-sem-liga",
                       "Todo time de copa tem a liga nacional dele no painel")]
    return [Achado(AVISO, "copas-sem-liga",
                   f"{len(sem_liga)} time(s) de copa sem a liga nacional no painel",
                   [f"{time} ({liga})" for liga, time in sem_liga[:10]]
                   + (["... e mais " + str(len(sem_liga) - 10)]
                      if len(sem_liga) > 10 else [])
                   + ["Sem a liga, o time joga a copa só com a campanha dela "
                      "(config/ligas_fotmob.txt, linha K ou tradução de nomes)."])]


def temporada_da_planilha(agora):
    """'2627' para 11/10/2026: a temporada comeca em julho."""
    ano = agora.year if agora.month >= 7 else agora.year - 1
    return f"{ano % 100:02d}{(ano + 1) % 100:02d}"


def ultima_data_da_planilha(agora, buscar=None):
    """A data da ultima linha da planilha da Premier League (OSError: rede)."""
    buscar = buscar or _baixar_planilha
    texto = buscar(PLANILHA.format(temporada=temporada_da_planilha(agora)))
    datas = []
    for linha in csv.DictReader(io.StringIO(texto)):
        bruta = (linha.get("Date") or "").strip()
        for formato in ("%d/%m/%Y", "%d/%m/%y"):
            try:
                datas.append(datetime.strptime(bruta, formato).date())
                break
            except ValueError:
                continue
    if not datas:
        raise ValueError("a planilha veio sem nenhuma data")
    return max(datas)


def _baixar_planilha(url):
    pedido = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0 futebol-gols-vigia/1.0"})
    with urllib.request.urlopen(pedido, timeout=30) as resposta:
        return resposta.read().decode("latin-1")


def planilha_parada(conn, agora, ultima):
    """
    `ultima`: a data da ultima linha (ultima_data_da_planilha), o texto do
    erro, ou None para nao conferir. So avisa com a liga jogando: no verao a
    planilha fica parada de verdade.
    """
    if isinstance(ultima, str):
        return [Achado(AVISO, "planilha-fora",
                       "Não deu para olhar a planilha da football-data.co.uk",
                       [ultima])]
    jogando = conn.execute(
        "SELECT COUNT(*) FROM previsoes WHERE liga = ? AND gols_casa IS NOT NULL "
        "AND substr(data_jogo, 1, 10) >= ?",
        (LIGA_TERMOMETRO,
         (agora - timedelta(days=DIAS_DA_PLANILHA_PARADA)).strftime("%Y-%m-%d"))
    ).fetchone()[0]
    atraso = (agora.date() - ultima).days
    if jogando and atraso > DIAS_DA_PLANILHA_PARADA:
        return [Achado(AVISO, "planilha-parada",
                       f"A planilha da football-data.co.uk parou há {atraso} dias",
                       [f"Última linha: {ultima.isoformat()}, com a {LIGA_TERMOMETRO} "
                        "jogando. Chute, escanteio e cartão das ligas europeias "
                        "vêm de lá; o FotMob confere os mercados no lugar.",
                        "O aviso some quando a planilha voltar a trazer jogos novos."])]
    return [Achado(OK, "planilha-parada", f"A planilha está em dia (última linha: "
                   f"{ultima.isoformat()})")]


def _palavras(nome):
    return re.findall(r"[a-z0-9]+", str(nome).lower())


def _palavras_do_time(nome):
    return [p for p in _palavras(nome)
            if len(p) >= TAMANHO_DA_PALAVRA and p not in PALAVRAS_COMUNS]


def _parecidos(a, b):
    """
    Os dois nomes tem uma palavra em comum (de 4 letras ou mais, para "FC" e
    "AC" nao casarem tudo), ou uma que comeca a outra: "Genoa" e "Genoa CFC",
    "Inter" e "Internazionale", "Roma" e "AS Roma".
    """
    return any(
        x == y or x.startswith(y) or y.startswith(x)
        for x in _palavras_do_time(a)
        for y in _palavras_do_time(b))


def jogos_duplicados(conn, agora):
    """O mesmo jogo duas vezes: mesma liga e hora, e os dois times parecidos."""
    de = (agora - timedelta(days=DIAS_PARA_TRAS)).strftime(FORMATO)
    pares = conn.execute(
        """
        SELECT a.fixture_id, b.fixture_id, a.liga, a.data_jogo,
               a.casa, a.fora, b.casa, b.fora
        FROM previsoes a JOIN previsoes b
          ON a.liga = b.liga AND a.data_jogo = b.data_jogo
         AND a.fixture_id < b.fixture_id
        WHERE substr(a.data_jogo, 1, 19) >= ?
        ORDER BY a.data_jogo
        """, (de,)).fetchall()
    dobrados = [p for p in pares if _parecidos(p[4], p[6]) and _parecidos(p[5], p[7])]
    if not dobrados:
        return [Achado(OK, "jogos-duplicados", "Nenhum jogo aparece duas vezes")]
    return [Achado(AVISO, "jogos-duplicados",
                   f"{len(dobrados)} jogo(s) aparecem duas vezes no banco",
                   [f"{liga}: {c1} x {f1} (ids {a} e {b}, {str(quando)[:10]})"
                    for a, b, liga, quando, c1, f1, _c2, _f2 in dobrados[:10]]
                   + (["... e mais " + str(len(dobrados) - 10)]
                      if len(dobrados) > 10 else [])
                   + ["Duas fontes listando a mesma liga; a que parou deixa o jogo "
                      "sem placar (a limpeza de órfãs tira o que não tem bilhete)."])]
