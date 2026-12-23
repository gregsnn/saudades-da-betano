"""
Quem é quem na BSD: as nossas ligas e os nossos times, do lado de lá.

A football-data.org e as planilhas da football-data.co.uk chamam os times
do jeito delas ("CA Mineiro", "Sp Lisbon"); a BSD, do dela
("Atlético Mineiro", "Sporting CP"). Para pegar da BSD o que as outras duas
não dão - escudo, cartões, árbitro antes do jogo, e servir de reserva
quando a football-data.org cair - cada time nosso precisa do par dele lá.

O casamento é por liga: dentro de uma liga, os nomes candidatos são
poucos (20 times), e o casamento automático de nomes (nucleo.nomes_de_times)
acerta quase todos. O que ele não acha vai em APELIDOS, escrito à mão.

Os times de cada liga da BSD ficam em cache por uma semana: elenco de
liga não muda no meio da temporada, e cada liga custaria uma requisição.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

from fontes import fonte_bsd as bsd
from nucleo import opcoes
from nucleo.nomes_de_times import casar, montar_indice

# Nosso nome de liga (o `league` que o projeto usa) -> id da liga na BSD.
LIGAS = {
    # football-data.org
    "Premier League": 1,
    "Championship": 12,
    "Primera Division": 3,
    "Serie A": 4,
    "Bundesliga": 5,
    "Ligue 1": 6,
    "Eredivisie": 10,
    "Primeira Liga": 2,
    "Campeonato Brasileiro Série A": 9,
    "UEFA Champions League": 7,
    "Copa Libertadores": 32,
    # planilhas da football-data.co.uk
    "Campeonato Belga": 14,
    "Segunda Divisão Alemã": 94,
    "Terceira Divisão Inglesa": 86,
    "Quarta Divisão Inglesa": 87,
    "Quinta Divisão Inglesa": 91,
    "Segunda Divisão Francesa": 89,
    "Campeonato Grego": 24,
    "Segunda Divisão Italiana": 100,
    "Campeonato Escocês": 13,
    "Segunda Divisão Espanhola": 38,
    "Campeonato Turco": 11,
}

# O que o casamento automático não acha: nosso nome -> nome na BSD.
APELIDOS = {
    # football-data.org
    "CA Mineiro": "Atlético Mineiro",
    "CA Paranaense": "Athletico",
    "AC Goianiense": "Atlético Goianiense",
    # Sem isto o automatico escolhe o "Sporting Braga".
    "Sporting Clube de Portugal": "Sporting CP",
    "RCD Espanyol de Barcelona": "Espanyol",
    "FC Internazionale Milano": "Inter",
    "Stade Rennais FC 1901": "Stade Rennais",
    # planilhas da football-data.co.uk
    "Asteras Tripolis": "Asteras Aktor",
    "Volos NFC": "NPS Volos",
    "Dag and Red": "Dagenham & Redbridge",
    "Hearts": "Heart of Midlothian",
    "Celta B": "Celta Fortuna",
    "Buyuksehyr": "Başakşehir FK",
    # De proposito NAO: "CA Peñarol" (Uruguai) tem como candidato mais perto
    # "Atletico Penarol", que e outro time, da Argentina.
}

VALIDADE_DOS_TIMES = timedelta(days=7)


def times_da_liga(liga):
    """
    {nome na BSD: id do time} de uma liga, das mesmas temporadas que o
    projeto usa (para cobrir quem subiu ou caiu). Cache de uma semana.
    """
    arquivo = Path(opcoes.CACHE_DA_BSD) / "times" / f"{liga}.json"
    if arquivo.exists():
        idade = datetime.now() - datetime.fromtimestamp(arquivo.stat().st_mtime)
        if idade < VALIDADE_DOS_TIMES:
            return json.loads(arquivo.read_text(encoding="utf-8"))

    atual = bsd.temporada(liga)
    anteriores = bsd.temporadas_disponiveis(atual)[1:]
    temporadas = [atual] + [
        bsd.temporada(liga, qual, encerrada=True)
        for qual in anteriores[:opcoes.TEMPORADAS_ANTERIORES]
    ]
    times: dict = {}
    for dados in temporadas:
        for bruta in dados["jogos"]:
            for lado in ("home_team", "away_team"):
                if bruta.get(lado) and bruta.get(f"{lado}_id"):
                    times.setdefault(bruta[lado], int(bruta[f"{lado}_id"]))
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(times, ensure_ascii=False), encoding="utf-8")
    return times


def nossos_por_id(nomes_por_liga):
    """
    {id do time na BSD: nosso nome}, de todas as nossas ligas que tem par
    na BSD. E o que traduz os times de uma copa da BSD (Europa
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


def casar_times(nossos, times_da_bsd):
    """
    {nosso nome: (nome na BSD, id)} e a lista do que não casou. Apelido
    manual primeiro; depois o casamento automático, dentro da liga.
    """
    indice = montar_indice(times_da_bsd)
    pares, sobraram = {}, []
    for nome in nossos:
        alvo = APELIDOS.get(nome)
        achado = alvo if alvo in times_da_bsd else casar(nome, indice)
        if achado:
            pares[nome] = (achado, times_da_bsd[achado])
        else:
            sobraram.append(nome)
    return pares, sobraram


def ids_dos_jogos(jogos, liga):
    """
    {nosso fixture_id: id do jogo na BSD} para jogos de uma liga nossa.
    Casa pela data (com um dia de folga, pelo fuso) e pelo par dos dois
    times. E o que liga um jogo da football-data.org a pagina dele no
    BSD - cartoes, escanteios, arbitro.

    `jogos`: dicts com `fixture_id`, `date` (ISO), `home` e `away`.
    """
    id_da_liga = LIGAS.get(liga)
    if not id_da_liga or not jogos:
        return {}
    atual = bsd.temporada(id_da_liga)
    anteriores = bsd.temporadas_disponiveis(atual)[1:]
    temporadas = [atual] + [
        bsd.temporada(id_da_liga, qual, encerrada=True)
        for qual in anteriores[:opcoes.TEMPORADAS_ANTERIORES]
    ]
    por_chave = {}
    for dados in temporadas:
        for bruta in dados["jogos"]:
            quando = (bruta.get("event_date") or "")[:10]
            por_chave[(quando, bruta["home_team"], bruta["away_team"])] = bruta["id"]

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
