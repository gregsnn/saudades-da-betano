"""
Quem é quem no FotMob: as nossas ligas e os nossos times, do lado de lá.

A football-data.org e as planilhas da football-data.co.uk chamam os times
do jeito delas ("CA Mineiro", "Sp Lisbon"); o FotMob, do dele
("Atlético-MG", "Sporting CP"). Para pegar do FotMob o que as outras duas
não dão - escudo, cartões, árbitro antes do jogo, e servir de reserva
quando a football-data.org cair - cada time nosso precisa do par dele lá.

O casamento é por liga: dentro de uma liga, os nomes candidatos são
poucos (20 times), e o casamento automático de nomes (nucleo.nomes_de_times)
acerta quase todos. O que ele não acha vai em APELIDOS, escrito à mão.

Os times de cada liga do FotMob ficam em cache por uma semana: elenco de
liga não muda no meio da temporada, e cada liga custaria uma requisição.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

from fontes import fonte_fotmob as fotmob
from nucleo import opcoes
from nucleo.nomes_de_times import casar, montar_indice

# Nosso nome de liga (o `league` que o projeto usa) -> id da liga no FotMob.
LIGAS = {
    # football-data.org
    "Premier League": 47,
    "Championship": 48,
    "Primera Division": 87,
    "Serie A": 55,
    "Bundesliga": 54,
    "Ligue 1": 53,
    "Eredivisie": 57,
    "Primeira Liga": 61,
    "Campeonato Brasileiro Série A": 268,
    "UEFA Champions League": 42,
    "Copa Libertadores": 45,
    # planilhas da football-data.co.uk
    "Campeonato Belga": 40,
    "Segunda Divisão Alemã": 146,
    "Terceira Divisão Inglesa": 108,
    "Quarta Divisão Inglesa": 109,
    "Quinta Divisão Inglesa": 117,
    "Segunda Divisão Francesa": 110,
    "Campeonato Grego": 135,
    "Segunda Divisão Italiana": 86,
    "Campeonato Escocês": 64,
    "Segunda Divisão Escocesa": 123,
    "Terceira Divisão Escocesa": 124,
    "Quarta Divisão Escocesa": 125,
    "Segunda Divisão Espanhola": 140,
    "Campeonato Turco": 71,
}

# O que o casamento automático não acha: nosso nome -> nome no FotMob.
APELIDOS = {
    # football-data.org
    "CA Mineiro": "Atlético-MG",
    "AC Goianiense": "Atlético-GO",
    "RCD Espanyol de Barcelona": "Espanyol",
    "FC Internazionale Milano": "Inter",
    "Stade Rennais FC 1901": "Rennes",
    "PAE Olympiakos SFP": "Olympiacos",
    "PAE AEK": "AEK Athens",
    # planilhas da football-data.co.uk
    "Oud-Heverlee Leuven": "OH Leuven",
    "Dag and Red": "Dagenham & Redbridge",
    "Hearts": "Heart of Midlothian",
    "Airdrie Utd": "Airdrieonians",
    "Celta B": "Celta Fortuna",
    "Buyuksehyr": "Başakşehir",
    # De proposito NAO: "CA Peñarol" (Uruguai) tem como candidato mais perto
    # "Atletico Penarol", que e outro time, da Argentina.
}

VALIDADE_DOS_TIMES = timedelta(days=7)


def times_da_liga(liga):
    """
    {nome no FotMob: id do time} de uma liga, das mesmas temporadas que o
    projeto usa (para cobrir quem subiu ou caiu). Cache de uma semana.
    """
    arquivo = Path(opcoes.CACHE_DO_FOTMOB) / "times" / f"{liga}.json"
    if arquivo.exists():
        idade = datetime.now() - datetime.fromtimestamp(arquivo.stat().st_mtime)
        if idade < VALIDADE_DOS_TIMES:
            return json.loads(arquivo.read_text(encoding="utf-8"))

    atual = fotmob.temporada(liga)
    anteriores = fotmob.temporadas_disponiveis(atual)[1:]
    temporadas = [atual] + [
        fotmob.temporada(liga, qual, encerrada=True)
        for qual in anteriores[:opcoes.TEMPORADAS_ANTERIORES]
    ]
    times: dict = {}
    for dados in temporadas:
        for bruta in ((dados.get("fixtures") or {}).get("allMatches")) or []:
            for lado in ("home", "away"):
                time = bruta.get(lado) or {}
                if time.get("name") and time.get("id"):
                    times.setdefault(time["name"], int(time["id"]))
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(times, ensure_ascii=False), encoding="utf-8")
    return times


def nossos_por_id(nomes_por_liga):
    """
    {id do time no FotMob: nosso nome}, de todas as nossas ligas que tem par
    no FotMob. E o que traduz os times de uma copa do FotMob (Europa
    League, Copa do Brasil...) para os nomes das nossas ligas - pelo id,
    que nao tem ambiguidade de nome.
    """
    saida: dict = {}
    for liga, nomes in nomes_por_liga.items():
        id_da_liga = LIGAS.get(liga)
        if not id_da_liga:
            continue
        pares, _ = casar_times(nomes, times_da_liga(id_da_liga))
        for nosso, (_, id_do_time) in pares.items():
            saida.setdefault(id_do_time, nosso)
    return saida


def casar_times(nossos, times_do_fotmob):
    """
    {nosso nome: (nome no FotMob, id)} e a lista do que não casou. Apelido
    manual primeiro; depois o casamento automático, dentro da liga.
    """
    indice = montar_indice(times_do_fotmob)
    pares, sobraram = {}, []
    for nome in nossos:
        alvo = APELIDOS.get(nome)
        achado = alvo if alvo in times_do_fotmob else casar(nome, indice)
        if achado:
            pares[nome] = (achado, times_do_fotmob[achado])
        else:
            sobraram.append(nome)
    return pares, sobraram


def ids_dos_jogos(jogos, liga):
    """
    {nosso fixture_id: id do jogo no FotMob} para jogos de uma liga nossa.
    Casa pela data (com um dia de folga, pelo fuso) e pelo par dos dois
    times. E o que liga um jogo da football-data.org a pagina dele no
    FotMob - cartoes, escanteios, arbitro.

    `jogos`: dicts com `fixture_id`, `date` (ISO), `home` e `away`.
    """
    id_da_liga = LIGAS.get(liga)
    if not id_da_liga or not jogos:
        return {}
    atual = fotmob.temporada(id_da_liga)
    anteriores = fotmob.temporadas_disponiveis(atual)[1:]
    temporadas = [atual] + [
        fotmob.temporada(id_da_liga, qual, encerrada=True)
        for qual in anteriores[:opcoes.TEMPORADAS_ANTERIORES]
    ]
    por_chave = {}
    for dados in temporadas:
        for bruta in ((dados.get("fixtures") or {}).get("allMatches")) or []:
            quando = ((bruta.get("status") or {}).get("utcTime") or "")[:10]
            casa = (bruta.get("home") or {}).get("name")
            fora = (bruta.get("away") or {}).get("name")
            if quando and casa and fora and bruta.get("id"):
                por_chave[(quando, casa, fora)] = int(bruta["id"])

    nossos = {j["home"] for j in jogos} | {j["away"] for j in jogos}
    pares, _ = casar_times(nossos, times_da_liga(id_da_liga))
    saida = {}
    for jogo in jogos:
        casa, fora = pares.get(jogo["home"]), pares.get(jogo["away"])
        if not casa or not fora:
            continue
        dia = datetime.fromisoformat(str(jogo["date"]).replace("Z", "+00:00")).date()
        for folga in (0, -1, 1):
            chave = ((dia + timedelta(days=folga)).isoformat(), casa[0], fora[0])
            if chave in por_chave:
                saida[jogo["fixture_id"]] = por_chave[chave]
                break
    return saida
