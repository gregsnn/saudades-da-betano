"""
O FotMob como reserva da football-data.org.

Se a football-data.org falhar num dia - fora do ar, cota estourada, erro
numa competição -, a mesma temporada vem do FotMob. Os dados são os
mesmos: comparados jogo a jogo, a Premier League 2025/26 bateu 380 de 380
placares, e o Brasileirão 2025, 342 de 342.

O cuidado é o nome dos times. Se a reserva entregasse "Atlético-MG" onde as
temporadas anteriores têm "CA Mineiro", o time viraria outro para o modelo,
e a força dele recomeçaria do zero. Por isso a reserva devolve a temporada
já com os nomes da football-data.org - os que estão no cache das
temporadas anteriores -, pelo par de cada time (fontes.pares_fotmob). Time
sem par (recém-promovido, por exemplo) fica com o nome do FotMob.

O que não dá para esconder: o id de cada jogo é o do FotMob. Se a
football-data.org voltar no dia seguinte, o mesmo jogo pode ganhar uma
segunda previsão, com o id de lá. As duas são conferidas; o preço é esse
jogo contar duas vezes na medição.
"""

import json
from pathlib import Path

from fontes import fonte_fotmob as fotmob
from fontes import pares_fotmob
from nucleo import opcoes

# Código da football-data.org -> (id da liga no FotMob, nome da competição
# como a football-data.org devolve).
CODIGOS = {
    "PL": (47, "Premier League"),
    "ELC": (48, "Championship"),
    "PD": (87, "Primera Division"),
    "SA": (55, "Serie A"),
    "BL1": (54, "Bundesliga"),
    "FL1": (53, "Ligue 1"),
    "DED": (57, "Eredivisie"),
    "PPL": (61, "Primeira Liga"),
    "BSA": (268, "Campeonato Brasileiro Série A"),
    "CL": (42, "UEFA Champions League"),
    "CLI": (45, "Copa Libertadores"),
    "EC": (50, "European Championship"),
    "WC": (77, "FIFA World Cup"),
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
    """O JSON do FotMob da temporada que começa no ano pedido, ou None."""
    atual = fotmob.temporada(liga)
    escolhida = (atual.get("details") or {}).get("selectedSeason") or ""
    rotulos = fotmob.temporadas_disponiveis(atual)
    rotulo = next((s for s in rotulos if str(s).startswith(str(ano))), None)
    if rotulo is None:
        return None
    if rotulo == escolhida:
        return atual
    return fotmob.temporada(liga, rotulo, encerrada=True)


def temporada(codigo, ano):
    """
    A temporada no formato da resposta da football-data.org
    ({"competition": ..., "matches": [...]}), com os nomes de time dela.
    Levanta ErroDoFotmob se o FotMob também falhar, ou se não houver a
    temporada lá.
    """
    liga, nome = CODIGOS[codigo]
    dados = _dados_da_temporada(liga, ano)
    if dados is None:
        raise fotmob.ErroDoFotmob(f"FotMob sem a temporada {ano} de {codigo}")
    partidas = fotmob.partidas(dados, codigo, nome)

    do_fotmob = {}
    for partida in partidas:
        for lado in ("homeTeam", "awayTeam"):
            time = partida[lado]
            do_fotmob[time["name"]] = time["id"] - fotmob.BASE_ID
    pares, _ = pares_fotmob.casar_times(nossos_nomes(codigo), do_fotmob)
    nosso_por_deles = {deles: nosso for nosso, (deles, _) in pares.items()}

    for partida in partidas:
        for lado in ("homeTeam", "awayTeam"):
            time = partida[lado]
            time["name"] = nosso_por_deles.get(time["name"], time["name"])
    return {"competition": {"name": nome, "code": codigo}, "matches": partidas}
