"""
Colocação na tabela e os últimos 5 jogos de cada time.

É contexto, não é modelo - não entra em cálculo de gol esperado nem de
probabilidade nenhuma, e por isso vive separado do que `modelo_de_gols.py`
calcula. A pergunta que responde é a que um torcedor faz antes de olhar
qualquer número: "como esse time está chegando nesse jogo?"

Duas contas, as duas a partir do mesmo `resultados` que o resto do projeto
já usa - nenhuma fonte nova, nenhuma requisição a mais:

  * a colocação usa só a temporada mais recente de cada liga (a anterior
    tem outro elenco, outro técnico, não diz nada sobre agora)
  * os últimos 5 jogos ignoram a fronteira de temporada de propósito - um
    time que jogou 3 vezes na temporada nova ainda é, em grande parte, o
    mesmo time da temporada passada, e 3 pontinhos contam menos do que 5

O critério de desempate da colocação é o clássico (pontos, depois saldo de
gols, depois gols pró) - não é a regra oficial de cada campeonato (que às
vezes usa confronto direto, ou desconta ponto por punição), e por isso é
contexto, nunca "a" tabela oficial.
"""

from collections import defaultdict
from datetime import date, datetime

# Quantos jogos recentes entram na forma.
JOGOS_NA_FORMA = 5


def _quando(texto):
    if isinstance(texto, date):
        return texto
    return datetime.fromisoformat(str(texto).replace("Z", "+00:00")).date()


def _normalizar(resultados):
    limpos = []
    for linha in resultados:
        casa, fora = linha.get("home_goals"), linha.get("away_goals")
        if casa is None or fora is None:
            continue
        limpos.append({
            "liga": linha["league"], "temporada": linha.get("season"),
            "data": _quando(linha["date"]),
            "casa": linha["home"], "fora": linha["away"],
            "gols_casa": casa, "gols_fora": fora,
        })
    return limpos


def _resultado(gols_proprios, gols_adversario):
    if gols_proprios > gols_adversario:
        return "V"
    if gols_proprios < gols_adversario:
        return "D"
    return "E"


def _somar(acumulado, gols_proprios, gols_adversario):
    acumulado["jogos"] += 1
    acumulado["gols_pro"] += gols_proprios
    acumulado["gols_contra"] += gols_adversario
    resultado = _resultado(gols_proprios, gols_adversario)
    if resultado == "V":
        acumulado["vitorias"] += 1
        acumulado["pontos"] += 3
    elif resultado == "E":
        acumulado["empates"] += 1
        acumulado["pontos"] += 1
    else:
        acumulado["derrotas"] += 1


def montar(resultados):
    """
    {(liga, time): {"posicao", "pontos", "jogos", "vitorias", "empates",
    "derrotas", "saldo", "forma"}} - forma e uma lista de "V"/"E"/"D", do
    mais antigo para o mais recente (uma linha do tempo, esquerda -> direita).

    Time sem jogo na temporada mais recente da liga (recem-promovido nela,
    ou sem dado ainda) simplesmente nao aparece - ausencia e a resposta
    certa, nao posicao inventada.
    """
    jogos = _normalizar(resultados)
    if not jogos:
        return {}

    temporada_atual_por_liga = {}
    for j in jogos:
        atual = temporada_atual_por_liga.get(j["liga"])
        if atual is None or (j["temporada"] or 0) > atual:
            temporada_atual_por_liga[j["liga"]] = j["temporada"]

    jogos_da_temporada = [
        j for j in jogos
        if j["temporada"] == temporada_atual_por_liga.get(j["liga"])
    ]

    acumulado = defaultdict(lambda: {
        "jogos": 0, "vitorias": 0, "empates": 0, "derrotas": 0,
        "gols_pro": 0, "gols_contra": 0, "pontos": 0,
    })
    for j in jogos_da_temporada:
        _somar(acumulado[(j["liga"], j["casa"])], j["gols_casa"], j["gols_fora"])
        _somar(acumulado[(j["liga"], j["fora"])], j["gols_fora"], j["gols_casa"])

    por_liga = defaultdict(list)
    for (liga, time) in acumulado:
        por_liga[liga].append(time)

    posicao = {}
    for liga, times in por_liga.items():
        def chave(time, liga=liga):
            dados = acumulado[(liga, time)]
            saldo = dados["gols_pro"] - dados["gols_contra"]
            return (-dados["pontos"], -saldo, -dados["gols_pro"])

        ordenados = sorted(times, key=chave)
        for i, time in enumerate(ordenados, start=1):
            posicao[(liga, time)] = i

    # Forma: os ultimos JOGOS_NA_FORMA, sem cortar na fronteira de temporada
    # de proposito (ver docstring do modulo).
    sequencia = defaultdict(list)
    for j in sorted(jogos, key=lambda j: j["data"]):
        sequencia[(j["liga"], j["casa"])].append(
            _resultado(j["gols_casa"], j["gols_fora"])
        )
        sequencia[(j["liga"], j["fora"])].append(
            _resultado(j["gols_fora"], j["gols_casa"])
        )

    saida = {}
    for chave, dados in acumulado.items():
        # Mais antigo primeiro, mais recente por ultimo - lido da esquerda
        # para a direita como uma linha do tempo, nao "top 5" decrescente.
        forma = sequencia.get(chave, [])[-JOGOS_NA_FORMA:]
        saida[chave] = {
            "posicao": posicao[chave],
            "pontos": dados["pontos"],
            "jogos": dados["jogos"],
            "vitorias": dados["vitorias"],
            "empates": dados["empates"],
            "derrotas": dados["derrotas"],
            "saldo": dados["gols_pro"] - dados["gols_contra"],
            "forma": forma,
        }
    return saida
