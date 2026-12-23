"""
A BSD como reserva da football-data.org.

Se a football-data.org falhar num dia - fora do ar, cota estourada, erro
numa competição -, a mesma temporada vem da BSD.

O cuidado é o nome dos times. Se a reserva entregasse "Atlético Mineiro" onde as
temporadas anteriores têm "CA Mineiro", o time viraria outro para o modelo,
e a força dele recomeçaria do zero. Por isso a reserva devolve a temporada
já com os nomes da football-data.org - os que estão no cache das
temporadas anteriores -, pelo par de cada time (fontes.pares_bsd). Time
sem par (recém-promovido, por exemplo) fica com o nome da BSD.

O que não dá para esconder: o id de cada jogo é o da BSD. Se a
football-data.org voltar no dia seguinte, o mesmo jogo pode ganhar uma
segunda previsão, com o id de lá. As duas são conferidas; o preço é esse
jogo contar duas vezes na medição.
"""

import json
from pathlib import Path

from fontes import fonte_bsd as bsd
from fontes import pares_bsd
from nucleo import opcoes

# Código da football-data.org -> (id da liga na BSD, nome da competição
# como a football-data.org devolve).
CODIGOS = {
    "PL": (1, "Premier League"),
    "ELC": (12, "Championship"),
    "PD": (3, "Primera Division"),
    "SA": (4, "Serie A"),
    "BL1": (5, "Bundesliga"),
    "FL1": (6, "Ligue 1"),
    "DED": (10, "Eredivisie"),
    "PPL": (2, "Primeira Liga"),
    "BSA": (9, "Campeonato Brasileiro Série A"),
    "CL": (7, "UEFA Champions League"),
    "CLI": (32, "Copa Libertadores"),
    "EC": (66, "European Championship"),
    "WC": (27, "FIFA World Cup"),
}


def _arquivo_de_nomes(codigo):
    return Path(opcoes.CACHE_DA_API) / f"nomes_{codigo}.json"


def lembrar_nomes(codigo, resposta):
    """
    Guarda os nomes de time da temporada atual, a cada vez que a
    football-data.org responde. A temporada atual nao fica em cache (ela
    muda todo dia), e sem isto a reserva nao conheceria os recem-promovidos:
    medido no Brasileirao 2026, 3 dos 20 times (Chapecoense, Coritiba e
    Remo) so existem na temporada atual.
    """
    nomes = sorted({
        nome
        for p in resposta.get("matches") or []
        for lado in ("homeTeam", "awayTeam")
        if (nome := (p.get(lado) or {}).get("name"))
    })
    if nomes:
        arquivo = _arquivo_de_nomes(codigo)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(json.dumps(nomes, ensure_ascii=False), encoding="utf-8")


def nossos_nomes(codigo):
    """Os nomes de time que a football-data.org usa nesta competição, do cache."""
    nomes = set()
    lembrados = _arquivo_de_nomes(codigo)
    if lembrados.exists():
        nomes.update(json.loads(lembrados.read_text(encoding="utf-8")))
    for arquivo in Path(opcoes.CACHE_DA_API).glob(f"{codigo}_*.json"):
        try:
            dados = json.loads(arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for partida in dados.get("matches") or []:
            for lado in ("homeTeam", "awayTeam"):
                nome = (partida.get(lado) or {}).get("name")
                if nome:
                    nomes.add(nome)
    return nomes


def _dados_da_temporada(liga, ano):
    """A temporada da BSD que começa no ano pedido, ou None."""
    atual = bsd.temporada(liga)
    if atual["temporada"] == str(ano):
        return atual
    if str(ano) not in bsd.temporadas_disponiveis(atual):
        return None
    return bsd.temporada(liga, str(ano), encerrada=True)


def temporada(codigo, ano):
    """
    A temporada no formato da resposta da football-data.org
    ({"competition": ..., "matches": [...]}), com os nomes de time dela.
    Levanta ErroDaBsd se a BSD também falhar, ou se não houver a
    temporada lá.
    """
    liga, nome = CODIGOS[codigo]
    dados = _dados_da_temporada(liga, ano)
    if dados is None:
        raise bsd.ErroDaBsd(f"BSD sem a temporada {ano} de {codigo}")
    partidas = bsd.partidas(dados, codigo, nome)

    da_bsd = {}
    for partida in partidas:
        for lado in ("homeTeam", "awayTeam"):
            time = partida[lado]
            da_bsd[time["name"]] = time["id"] - bsd.BASE_ID
    pares, _ = pares_bsd.casar_times(nossos_nomes(codigo), da_bsd)
    nosso_por_deles = {deles: nosso for nosso, (deles, _) in pares.items()}

    for partida in partidas:
        for lado in ("homeTeam", "awayTeam"):
            time = partida[lado]
            time["name"] = nosso_por_deles.get(time["name"], time["name"])
    return {"competition": {"name": nome, "code": codigo}, "matches": partidas}
