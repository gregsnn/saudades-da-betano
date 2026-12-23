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

import re
from collections import defaultdict
from datetime import date, datetime

# Jogos separados por mais que isto sao de rodadas diferentes. Tres dias
# cobrem uma rodada que comeca sexta e termina segunda.
DIAS_ENTRE_RODADAS = 3

# Quantas rodadas por campeonato vao para a tela.
RODADAS = 2

# O nome de cada fase como as fontes mandam (a football-data.org em codigo,
# a BSD em ingles) e como vai para a tela. Fase que so diz "temporada
# regular" nao vira nome: a rodada ja diz tudo. Fase que nao esta aqui vai
# com o nome da fonte arrumado (_nome_da_fase), nunca vazia.
FASES = {
    "regular_season": None,
    "league_stage": "Fase de liga",
    "group_stage": "Fase de grupos",
    "playoffs": "Playoffs",
    "play_offs": "Playoffs",
    "copa sudamericana play-off": "Playoff da Sul-Americana",
    "1/16": "16 avos de final",
    "16th finals": "16 avos de final",
    "last_32": "16 avos de final",
    "round_of_32": "16 avos de final",
    "round of 32": "16 avos de final",
    "1/8": "Oitavas de final",
    "8th finals": "Oitavas de final",
    "last_16": "Oitavas de final",
    "round_of_16": "Oitavas de final",
    "round of 16": "Oitavas de final",
    "1/4": "Quartas de final",
    "quarter-finals": "Quartas de final",
    "quarter_finals": "Quartas de final",
    "quarterfinals": "Quartas de final",
    "1/2": "Semifinal",
    "semi-finals": "Semifinal",
    "semi_finals": "Semifinal",
    "semifinals": "Semifinal",
    "third_place": "Disputa do 3º lugar",
    "match for 3rd place": "Disputa do 3º lugar",
    "league phase": "Fase de liga",
    "group stage": "Fase de grupos",
    "playoff round": "Playoffs",
    "final": "Final",
    "relegation round": "Fase do rebaixamento",
}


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
            "fase": linha.get("stage"),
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


def _chave(jogo):
    """
    O que identifica a rodada de um jogo: temporada, fase e numero. A fase
    separa o Apertura do Clausura (a rodada 10 de cada um e outra rodada) e
    identifica sozinha o mata-mata (oitavas, final), que nao tem numero.
    None quando a fonte nao diz nada.
    """
    if jogo["rodada"] is not None:
        return (jogo["temporada"], jogo["fase"] or "", jogo["rodada"])
    if jogo["fase"]:
        return (jogo["temporada"], jogo["fase"], None)
    return None


def _nome_da_fase(fase):
    """"QUARTER_FINALS" -> "Quartas de final"; None quando nao ha o que dizer."""
    if not fase:
        return None
    chave = str(fase).strip().lower()
    if chave in FASES:
        return FASES[chave]
    # As fases numeradas das copas na BSD: "Round 3", "Qualification Round 1".
    numerada = re.fullmatch(r"(qualification )?round (\d+)", chave)
    if numerada:
        return f"{numerada[2]}ª fase" + (" preliminar" if numerada[1] else "")
    return str(fase).replace("_", " ").strip().capitalize()


def _mediana(jogos):
    """A data da rodada: a mediana (a de baixo), que um jogo adiado nao move."""
    datas = sorted(j["data"] for j in jogos)
    return datas[(len(datas) - 1) // 2]


def _separar_em_rodadas(jogos_da_liga):
    """
    Agrupa os jogos de um campeonato em rodadas, da mais recente para tras.

    Tres armadilhas, as tres ja tendo mordido:

    **A rodada so identifica um jogo junto com a temporada e a fase.** A
    rodada 38 de 2025 e a 38 de 2026 nao tem nada a ver uma com a outra, nem
    a rodada 10 do Apertura com a 10 do Clausura (Paraguaio, 29/09/2026).

    **Nem todo jogo traz o numero.** No Championship sao seis em mil e
    duzentos: o jogo sem numero vai para a rodada a ate DIAS_ENTRE_RODADAS
    dias dele. Mais longe que isso ele nao e daquela rodada - ate 29/09/2026
    ia para a mais proxima sem limite, e o Clausura colombiano inteiro (sem
    numero na fonte) virou uma rodada de quatro meses. Os que sobram sao
    agrupados por data.

    **Rodada com mais jogos do que o campeonato tem de times e agrupamento
    errado** (fonte que repete o numero): ela e refeita por data.

    A ordem e pela data mediana de cada rodada: um jogo adiado nao arrasta a
    rodada inteira para frente.
    """
    por_data = sorted(jogos_da_liga, key=lambda j: j["data"], reverse=True)
    com_chave = [j for j in por_data if _chave(j) is not None]

    # Metade dos jogos com rodada ja basta: abaixo disso a fonte nao informa
    # rodada nesta competicao e o agrupamento por data e o unico caminho.
    if len(com_chave) < len(por_data) / 2:
        return _agrupar_por_data(por_data)

    grupos = defaultdict(list)
    for jogo in com_chave:
        grupos[_chave(jogo)].append(jogo)

    soltos = []
    for jogo in por_data:
        if _chave(jogo) is not None:
            continue
        def distancia(chave, jogo=jogo):
            return min(abs((jogo["data"] - outro["data"]).days)
                       for outro in grupos[chave])

        vizinha = min(grupos, key=distancia)
        if distancia(vizinha) <= DIAS_ENTRE_RODADAS:
            grupos[vizinha].append(jogo)
        else:
            soltos.append(jogo)

    times = {j["casa"] for j in por_data} | {j["fora"] for j in por_data}
    cabem = max(1, len(times) // 2)
    rodadas = []
    for chave, jogos in grupos.items():
        if len(jogos) > cabem:
            do_mais_novo = sorted(jogos, key=lambda j: j["data"], reverse=True)
            rodadas += _agrupar_por_data(do_mais_novo)
        else:
            rodadas.append((chave[2], jogos, True, _nome_da_fase(chave[1])))
    if soltos:
        rodadas += _agrupar_por_data(soltos)
    rodadas.sort(key=lambda r: (r[1][0]["temporada"] or 0, _mediana(r[1])),
                 reverse=True)
    return rodadas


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

    grupos: list = []
    atual: list = []
    for jogo in por_data:
        estourou = len(atual) >= por_rodada
        folga = atual and (atual[-1]["data"] - jogo["data"]).days > DIAS_ENTRE_RODADAS
        if atual and (estourou or folga):
            grupos.append(atual)
            atual = []
        atual.append(jogo)
    if atual:
        grupos.append(atual)
    return [(None, jogos, False, None) for jogos in grupos]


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


def montar(resultados, o_que_previmos, rodadas=RODADAS):
    """
    As ultimas rodadas de cada campeonato, com placar e com o que previmos.
    `o_que_previmos(ids)`: fixture_id -> o que dissemos antes do jogo
    (casos/resultados_recentes.py le do banco).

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

        ids = {j["fixture_id"] for _, lista, _, _ in grupos for j in lista}
        previsoes = o_que_previmos(ids)

        rodadas_prontas = []
        for numero, lista, exata, fase in grupos:
            resumo = _resumo(lista)
            for jogo in lista:
                previsto = previsoes.get(jogo["fixture_id"])
                if previsto:
                    jogo["previmos"] = previsto
                jogo["data"] = jogo["data"].isoformat()
            rodadas_prontas.append({
                "numero": numero,
                "numero_exato": exata,
                # O nome da fase (mata-mata, Apertura/Clausura): no mata-mata
                # e o unico nome da rodada, que la nao tem numero.
                "fase": fase,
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
