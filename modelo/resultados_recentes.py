"""
As duas ultimas rodadas de cada campeonato.

A aba de proximos jogos responde "qual a chance". Esta responde a pergunta
que vem antes, e que quase ninguem faz em voz alta: **quanto tem saido de
gol neste campeonato, nas ultimas rodadas?**

Um jogo com 2,7 gols esperados significa uma coisa num campeonato que vem
saindo 3,1 por rodada e outra bem diferente num que vem saindo 2,2. O modelo
ja leva isso em conta por dentro; quem aposta nao ve. E sem ver, um bilhete
de varias pernas e um salto no escuro.

Duas rodadas, e nao o historico inteiro. Tres rodadas atras ja e outro
momento do campeonato - lesao, troca de tecnico, calendario - e mandar
dezenas de milhares de jogos para a tela so deixaria a pagina pesada sem
responder melhor.

De onde sai a rodada:

  * a football-data.org informa o numero dela em cada jogo, e ai e exato
  * a football-data.co.uk nao informa, entao agrupamos por data: jogos
    separados por mais de tres dias sao rodadas diferentes

O segundo caminho junta rodada de fim de semana com rodada de meio de
semana quando elas ficam coladas. E o preco de nao ter o dado, e preferimos
isso a nao mostrar nada nas catorze divisoes que so aquela fonte cobre.
"""

import sqlite3
from collections import defaultdict
from datetime import date, datetime

# Jogos separados por mais que isto sao de rodadas diferentes. Tres dias
# cobrem uma rodada que comeca sexta e termina segunda.
DIAS_ENTRE_RODADAS = 3

# Quantas rodadas por campeonato vao para a tela.
RODADAS = 2


def _quando(texto):
    """A data de um jogo, aceitando os formatos das duas fontes."""
    if isinstance(texto, date):
        return texto
    return datetime.fromisoformat(str(texto).replace("Z", "+00:00")).date()


def _normalizar(resultados):
    """Fica so com o que tem placar, ja com as contas derivadas prontas."""
    limpos = []
    for linha in resultados:
        casa, fora = linha.get("home_goals"), linha.get("away_goals")
        if casa is None or fora is None:
            continue
        limpos.append({
            "fixture_id": linha.get("fixture_id"),
            "liga": linha["league"],
            "temporada": linha.get("season"),
            "rodada": linha.get("matchday"),
            "data": _quando(linha["date"]),
            "casa": linha["home"],
            "fora": linha["away"],
            "gols_casa": casa,
            "gols_fora": fora,
            "total": casa + fora,
            "btts": casa >= 1 and fora >= 1,
            "casa_venceu": casa > fora,
            "empate": casa == fora,
        })
    return limpos


def _separar_em_rodadas(jogos_da_liga):
    """
    Agrupa os jogos de um campeonato em rodadas, da mais recente para tras.

    Duas armadilhas, as duas ja tendo mordido:

    **A rodada so identifica um jogo junto com a temporada.** A rodada 38 de
    2025 e a 38 de 2026 tem o mesmo numero e nao tem nada a ver uma com a
    outra. E ordenar por numero faria a 38 do ano passado passar na frente
    da rodada 5 de agora, que e a que interessa - por isso a ordem e pela
    data, sempre.

    **Nem todo jogo traz o numero.** No Championship sao seis em mil e
    duzentos. Exigir que todos tenham jogaria o campeonato inteiro no modo
    aproximado por causa de seis jogos; o jogo sem numero e encaixado na
    rodada mais proxima em data.
    """
    por_data = sorted(jogos_da_liga, key=lambda j: j["data"], reverse=True)
    com_numero = [j for j in por_data if j["rodada"] is not None]

    # Metade dos jogos com numero ja basta: abaixo disso a fonte nao informa
    # rodada nesta competicao e o agrupamento por data e o unico caminho.
    if len(com_numero) < len(por_data) / 2:
        return _agrupar_por_data(por_data)

    grupos = defaultdict(list)
    for jogo in com_numero:
        grupos[(jogo["temporada"], jogo["rodada"])].append(jogo)

    # O jogo sem numero vai para a rodada cuja janela de datas o contem, ou
    # para a mais proxima dela.
    for jogo in por_data:
        if jogo["rodada"] is not None:
            continue
        vizinha = min(
            grupos,
            key=lambda chave: min(
                abs((jogo["data"] - outro["data"]).days)
                for outro in grupos[chave]
            ),
        )
        grupos[vizinha].append(jogo)

    # Ordena por temporada e numero, e nao pela data mais recente do grupo:
    # uma partida adiada joga a data do grupo inteiro para frente, e a
    # rodada 21 com um jogo remarcado apareceria na frente da 27. Dentro de
    # uma temporada o numero ja e a ordem cronologica.
    ordenados = sorted(grupos.items(), key=lambda item: item[0], reverse=True)
    return [(chave[1], jogos, True) for chave, jogos in ordenados]


def _agrupar_por_data(por_data):
    """
    Rodadas inferidas pela data, para quando a fonte nao informa o numero.

    Um intervalo sozinho nao basta: campeonato que joga sabado e terca nunca
    abre tres dias de folga, e o agrupamento engoliria um mes inteiro numa
    "rodada" so - foi o que aconteceu na primeira versao. Por isso a rodada
    tambem fecha quando ja tem jogos para todos os times.
    """
    times = {j["casa"] for j in por_data} | {j["fora"] for j in por_data}
    por_rodada = max(1, len(times) // 2)

    grupos, atual = [], []
    for jogo in por_data:
        estourou = len(atual) >= por_rodada
        folga = atual and (atual[-1]["data"] - jogo["data"]).days > DIAS_ENTRE_RODADAS
        if atual and (estourou or folga):
            grupos.append(atual)
            atual = []
        atual.append(jogo)
    if atual:
        grupos.append(atual)
    return [(None, jogos, False) for jogos in grupos]


def _resumo(jogos):
    """As quatro perguntas que se faz sobre uma rodada."""
    total = len(jogos)
    return {
        "jogos": total,
        "gols": sum(j["total"] for j in jogos),
        "gols_por_jogo": sum(j["total"] for j in jogos) / total,
        "over_2_5": sum(j["total"] > 2.5 for j in jogos) / total,
        "btts": sum(j["btts"] for j in jogos) / total,
        "casa_venceu": sum(j["casa_venceu"] for j in jogos) / total,
        "empates": sum(j["empate"] for j in jogos) / total,
    }


def _media_da_temporada(jogos_da_liga):
    """
    A media do campeonato nesta temporada, para comparar com as rodadas.

    Comparar a Serie A italiana com a holandesa diz pouco - elas sempre
    foram diferentes. O que informa e o campeonato contra ele mesmo.
    """
    if not jogos_da_liga:
        return None
    mais_recente = max(j["data"] for j in jogos_da_liga)
    desta_temporada = [
        j for j in jogos_da_liga if (mais_recente - j["data"]).days <= 330
    ]
    return _resumo(desta_temporada) if desta_temporada else None


def _o_que_previmos(db_path, ids):
    """
    O que dissemos antes daqueles jogos, quando havia previsao.

    So le. A conferencia de resultado acontece em `banco.conferir_previsoes`,
    e duplicar a regra aqui seria pedir para as duas versoes divergirem.
    """
    if not ids or not db_path:
        return {}
    conexao = sqlite3.connect(db_path)
    try:
        achados, lista = {}, list(ids)
        # SQLite tem teto de variaveis por consulta; vai em lotes.
        for inicio in range(0, len(lista), 500):
            lote = lista[inicio:inicio + 500]
            marcadores = ",".join("?" * len(lote))
            for linha in conexao.execute(
                f"""
                SELECT fixture_id, lambda_casa, lambda_fora, p_over_2_5, p_btts
                FROM previsoes WHERE fixture_id IN ({marcadores})
                """,
                lote,
            ):
                achados[linha[0]] = {
                    "gols_esperados": (linha[1] or 0) + (linha[2] or 0),
                    "over_2_5": linha[3],
                    "btts": linha[4],
                }
        return achados
    except sqlite3.Error:
        # Banco novo, sem a tabela ainda: a aba funciona sem esta parte.
        return {}
    finally:
        conexao.close()


def montar(resultados, db_path=None, rodadas=RODADAS):
    """
    As ultimas rodadas de cada campeonato, com placar e com o que previmos.

    Devolve uma lista de campeonatos, cada um com as suas rodadas e a media
    da temporada ao lado - que e a unica comparacao que informa alguma coisa.
    """
    jogos = _normalizar(resultados)
    if not jogos:
        return {"campeonatos": [], "jogos_no_historico": 0}

    por_liga = defaultdict(list)
    for jogo in jogos:
        por_liga[jogo["liga"]].append(jogo)

    saida = []
    for liga, todos in por_liga.items():
        grupos = _separar_em_rodadas(todos)[:rodadas]
        if not grupos:
            continue

        temporada = _media_da_temporada(todos)
        # Antes de qualquer coisa: daqui para baixo as datas dos jogos viram
        # texto, e comparar texto com data nao da erro util - da TypeError
        # no meio de uma execucao de vinte minutos.
        ultimo_jogo = max(j["data"] for j in todos).isoformat()

        ids = {j["fixture_id"] for _, lista, _ in grupos for j in lista}
        previsoes = _o_que_previmos(db_path, ids)

        rodadas_prontas = []
        for numero, lista, exata in grupos:
            resumo = _resumo(lista)
            for jogo in lista:
                previsto = previsoes.get(jogo["fixture_id"])
                if previsto:
                    jogo["previmos"] = previsto
                jogo["data"] = jogo["data"].isoformat()
            rodadas_prontas.append({
                "numero": numero,
                "numero_exato": exata,
                "de": min(j["data"] for j in lista),
                "ate": max(j["data"] for j in lista),
                "resumo": resumo,
                "diferenca_de_gols": (
                    resumo["gols_por_jogo"] - temporada["gols_por_jogo"]
                    if temporada else None
                ),
                "jogos": sorted(lista, key=lambda j: j["data"], reverse=True),
            })

        saida.append({
            "liga": liga,
            "temporada": temporada,
            "rodadas": rodadas_prontas,
            "ultimo_jogo": ultimo_jogo,
        })

    # Campeonato com jogo mais recente primeiro: e o que esta acontecendo.
    saida.sort(key=lambda c: c["ultimo_jogo"], reverse=True)
    return {"campeonatos": saida, "jogos_no_historico": len(jogos)}
