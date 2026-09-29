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


def _sequencia_atual(historico_completo):
    """
    Ha quantos jogos seguidos o time esta invicto, ou sem vencer - contando
    do mais recente para tras, SEM o teto de JOGOS_NA_FORMA: a sequencia e
    um fato sobre o time, nao sobre quantos pontinhos cabem na tela, e pode
    ser mais longa do que os 5 mostrados.

    So um dos dois tipos por vez, decidido pelo ultimo jogo: se ele foi
    derrota, conta havera quantos jogos sem vencer (empate ou derrota); senao,
    conta ha quantos jogos invicto (vitoria ou empate). Um time que acabou de
    vencer esta, por definicao, tambem invicto - nao faz sentido mostrar as
    duas sequencias ao mesmo tempo.
    """
    if not historico_completo:
        return None
    if historico_completo[-1]["resultado"] == "D":
        tipo, rompe = "sem_vencer", "V"
    else:
        tipo, rompe = "invicto", "D"
    contagem = 0
    for jogo in reversed(historico_completo):
        if jogo["resultado"] == rompe:
            break
        contagem += 1
    return {"tipo": tipo, "contagem": contagem}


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
    "derrotas", "saldo", "forma", "sequencia", "saldo_recente"}}.

    "forma" e uma lista de dicts (resultado, adversario, mando, gols_time,
    gols_adversario, data, colocacao_adversario), do mais antigo para o mais
    recente (uma linha do tempo, esquerda -> direita).

    "sequencia" e {"tipo": "invicto"|"sem_vencer", "contagem": int} - sem
    teto de JOGOS_NA_FORMA, pode passar dos jogos mostrados em "forma".

    "saldo_recente" e o saldo de gols so dos jogos em "forma" (a janela
    mostrada) - diferente de "sequencia", que olha para tras do tamanho que
    precisar.

    Time sem jogo na temporada mais recente da liga (recem-promovido nela,
    ou sem dado ainda) simplesmente nao aparece - ausencia e a resposta
    certa, nao posicao inventada.
    """
    jogos = _normalizar(resultados)
    if not jogos:
        return {}
    tabela = _tabela(_da_temporada_atual(jogos))
    posicao = _posicoes(tabela)
    sequencia = _sequencias(jogos)

    saida = {}
    for chave, dados in tabela.items():
        liga = chave[0]
        # Mais antigo primeiro, mais recente por ultimo - lido da esquerda
        # para a direita como uma linha do tempo, nao "top 5" decrescente.
        forma = sequencia.get(chave, [])[-JOGOS_NA_FORMA:]
        # Colocacao do adversario HOJE, nao na data daquele jogo - a tabela
        # historica dia a dia nao existe aqui, e a posicao atual ja diz o
        # essencial: aquele time era forte ou fraco na temporada. Ausente
        # quando o adversario nao tem colocacao nesta liga (jogo continental
        # contra time de fora, por exemplo).
        for jogo in forma:
            jogo["colocacao_adversario"] = posicao.get((liga, jogo["adversario"]))
        saida[chave] = {
            "posicao": posicao[chave],
            "pontos": dados["pontos"],
            "jogos": dados["jogos"],
            "vitorias": dados["vitorias"],
            "empates": dados["empates"],
            "derrotas": dados["derrotas"],
            "saldo": dados["gols_pro"] - dados["gols_contra"],
            "forma": forma,
            "sequencia": _sequencia_atual(sequencia.get(chave, [])),
            # Saldo so da janela mostrada (os mesmos jogos dos pontinhos) -
            # a sequencia acima e que pode ser mais longa que isso.
            "saldo_recente": sum(
                j["gols_time"] - j["gols_adversario"] for j in forma
            ),
        }
    return saida


def _da_temporada_atual(jogos):
    """So os jogos da temporada mais recente de cada liga."""
    atual_por_liga: dict = {}
    for j in jogos:
        atual = atual_por_liga.get(j["liga"])
        if atual is None or (j["temporada"] or 0) > atual:
            atual_por_liga[j["liga"]] = j["temporada"]
    return [j for j in jogos if j["temporada"] == atual_por_liga.get(j["liga"])]


def _tabela(jogos):
    """(liga, time) -> jogos, vitorias, empates, derrotas, gols e pontos."""
    tabela: dict = defaultdict(lambda: {
        "jogos": 0, "vitorias": 0, "empates": 0, "derrotas": 0,
        "gols_pro": 0, "gols_contra": 0, "pontos": 0,
    })
    for j in jogos:
        _somar(tabela[(j["liga"], j["casa"])], j["gols_casa"], j["gols_fora"])
        _somar(tabela[(j["liga"], j["fora"])], j["gols_fora"], j["gols_casa"])
    return tabela


def _posicoes(tabela):
    """(liga, time) -> colocacao: pontos, depois saldo, depois gols pro."""
    por_liga = defaultdict(list)
    for (liga, time) in tabela:
        por_liga[liga].append(time)
    posicao = {}
    for liga, times in por_liga.items():
        def chave(time, liga=liga):
            dados = tabela[(liga, time)]
            saldo = dados["gols_pro"] - dados["gols_contra"]
            return (-dados["pontos"], -saldo, -dados["gols_pro"])

        for i, time in enumerate(sorted(times, key=chave), start=1):
            posicao[(liga, time)] = i
    return posicao


def _sequencias(jogos):
    """
    (liga, time) -> os jogos do time, do mais antigo ao mais recente, sem
    cortar na fronteira de temporada de proposito (ver docstring do modulo).
    Guarda o jogo inteiro, nao so o resultado - o hover mostra contra quem
    foi e com que placar, porque "V" contra o lanterna e "V" contra o lider
    nao valem o mesmo.
    """
    sequencia = defaultdict(list)
    for j in sorted(jogos, key=lambda j: j["data"]):
        sequencia[(j["liga"], j["casa"])].append({
            "resultado": _resultado(j["gols_casa"], j["gols_fora"]),
            "adversario": j["fora"], "mando": "casa",
            "gols_time": j["gols_casa"], "gols_adversario": j["gols_fora"],
            "data": j["data"].isoformat(),
        })
        sequencia[(j["liga"], j["fora"])].append({
            "resultado": _resultado(j["gols_fora"], j["gols_casa"]),
            "adversario": j["casa"], "mando": "fora",
            "gols_time": j["gols_fora"], "gols_adversario": j["gols_casa"],
            "data": j["data"].isoformat(),
        })
    return sequencia
