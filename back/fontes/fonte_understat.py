"""
Gols esperados (xG) e profundidade de construcao, da Understat.

O gol e o resultado de uma chance mais a sorte de converte-la. O xG e a
chance sem a sorte: cada finalizacao vale a fracao de vezes que um chute
daquela posicao, naquele tipo de jogada, vira gol. Um time que criou 2,1 de
xG e fez 0 gols jogou bem e perdeu; o placar guarda so a segunda metade
dessa frase.

Deep completions (`deep`) e outra coisa: passes concluidos perto do gol
adversario, contagem bruta, sem julgar qualidade de chute nenhuma. E de
onde a chance nasce, nao a chance em si - e por isso carrega sinal que nem
gol nem xG tem sozinhos (medido em `ajustes_de_estilo`).

Se isso melhora ou nao a previsao e pergunta empirica, e esta respondida em
`backtest_xg` e em `ajustes_de_estilo` - nao aqui.

A fonte serve o mesmo JSON que alimenta o site, uma chamada por liga e
temporada, e sao seis ligas. A coleta inteira cabe em duas dezenas de
requisicoes, entao e educado guardar em disco e nao voltar la sem motivo -
EXCETO na temporada em andamento, que ganha jogo novo toda rodada. Cache
eterno nela e o mesmo bug que a football-data.co.uk tinha: xG e deep
completions iam congelar na primeira vez que o cache fosse escrito e nunca
mais atualizar, mesmo rodando todo dia.
"""

import json
import logging
import time
from datetime import datetime

import requests

from fontes.contratos import PartidaComXg, validos
from nucleo import opcoes

log = logging.getLogger(__name__)

# Nome na Understat -> nome do campeonato como o resto do projeto o chama.
LIGAS = {
    "EPL": "Premier League",
    "La_liga": "Primera Division",
    "Bundesliga": "Bundesliga",
    "Serie_A": "Serie A",
    "Ligue_1": "Ligue 1",
    "RFPL": "Premier Liga",
}

URL = "https://understat.com/getLeagueData/{liga}/{ano}"
CACHE = opcoes.CACHE_DO_XG
PAUSA = 1.5

# Mesma validade das outras fontes: um pouco menos que o intervalo entre
# execucoes (opcoes.VALIDADE_DO_CACHE).
IDADE_MAXIMA_TEMPORADA_ATUAL = opcoes.VALIDADE_DO_CACHE

CABECALHO = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"
    ),
    "X-Requested-With": "XMLHttpRequest",
}


def _velho(arquivo, idade_maxima):
    modificado = datetime.fromtimestamp(arquivo.stat().st_mtime)
    return datetime.now() - modificado > idade_maxima


def baixar(liga, ano):
    """
    O JSON de uma liga numa temporada, do disco se ja estiver la.

    A temporada atual revalida se o cache tiver passado da idade maxima; as
    demais, uma vez encerradas, nao mudam mais e ficam em cache para sempre.
    """
    CACHE.mkdir(parents=True, exist_ok=True)
    arquivo = CACHE / f"{liga}_{ano}.json"
    revalidar = ano == opcoes.TEMPORADA_ATUAL
    if arquivo.exists() and not (
        revalidar and _velho(arquivo, IDADE_MAXIMA_TEMPORADA_ATUAL)
    ):
        return json.loads(arquivo.read_text(encoding="utf-8"))

    try:
        resposta = requests.get(
            URL.format(liga=liga, ano=ano),
            headers={**CABECALHO, "Referer": f"https://understat.com/league/{liga}/{ano}"},
            timeout=30,
        )
        resposta.raise_for_status()
        dados = resposta.json()
    except (requests.RequestException, ValueError) as erro:
        # A copia vencida ainda vale mais que ficar sem xG nenhum.
        if not arquivo.exists():
            raise
        log.warning(f"  [AVISO] Understat, {liga} {ano}: "
                    f"usando a ultima copia ({erro})")
        return json.loads(arquivo.read_text(encoding="utf-8"))
    arquivo.write_text(json.dumps(dados), encoding="utf-8")
    time.sleep(PAUSA)
    return dados


def _partidas_do_json(dados, liga):
    """
    Monta as partidas a partir da lista de jogos, com o npxG por cima.

    A fonte traz as duas coisas em lugares diferentes. A lista `dates` tem
    todos os jogos, cada um com os dois times - e a unica que nao confunde
    duas partidas que comecaram no mesmo minuto, o que numa rodada inglesa
    de sabado as tres da tarde sao cinco jogos de uma vez. Mas o xG de la
    inclui penalti.

    O historico por time tem o npxG, que e o que queremos, indexado por time
    e horario. Entao: a lista manda em quem jogou contra quem, e o historico
    entra so para trocar o xG com penalti pelo xG sem.
    """
    sem_penalti = {}
    profundidade = {}
    for id_time, ficha in dados["teams"].items():
        for jogo in ficha["history"]:
            sem_penalti[(str(id_time), jogo["date"])] = (
                jogo["npxG"], jogo["npxGA"]
            )
            # deep = passes concluidos perto do gol adversario nesta partida;
            # deep_allowed e o mesmo, mas concedido - por simetria, o
            # deep_allowed do mandante e o deep do visitante na mesma
            # partida, o mesmo truque que evita guardar os dois lados do xG.
            profundidade[(str(id_time), jogo["date"])] = (
                jogo.get("deep"), jogo.get("deep_allowed")
            )

    partidas = []
    for jogo in dados["dates"]:
        if not jogo.get("isResult"):
            continue
        quando = jogo["datetime"]
        proprio = sem_penalti.get((jogo["h"]["id"], quando))
        deep = profundidade.get((jogo["h"]["id"], quando))
        partidas.append({
            "liga": LIGAS[liga],
            "data": datetime.strptime(quando, "%Y-%m-%d %H:%M:%S").date(),
            "casa": jogo["h"]["title"],
            "fora": jogo["a"]["title"],
            "gols_casa": int(jogo["goals"]["h"]),
            "gols_fora": int(jogo["goals"]["a"]),
            # npxG quando ha; senao o xG com penalti, que e o que existe.
            # Penalti vale ~0,76 de xG e depende pouco do jogo criado, entao
            # inflaria a qualidade de quem so ganhou uma falta na area.
            "xg_casa": proprio[0] if proprio else float(jogo["xG"]["h"]),
            "xg_fora": proprio[1] if proprio else float(jogo["xG"]["a"]),
            "com_penalti": proprio is None,
            # Profundidade de construcao de jogada. Sem fallback com penalti
            # porque nao ha equivalente "com/sem" aqui - falta, fica None, e
            # quem consome (ajustes_de_estilo) ja pula partida incompleta.
            "deep_casa": deep[0] if deep else None,
            "deep_fora": deep[1] if deep else None,
            # O palpite do proprio Understat para o resultado. Nao entra em
            # conta nenhuma: serve de termo de comparacao, como a linha das
            # casas serve em planilhas_publicas.py.
            "deles": {
                "casa": float(jogo["forecast"]["w"]),
                "empate": float(jogo["forecast"]["d"]),
                "fora": float(jogo["forecast"]["l"]),
            } if jogo.get("forecast") else None,
        })
    return partidas


def carregar(anos=(2022, 2023, 2024, 2025, 2026), ligas=None):
    """Todas as partidas com xG que conseguirmos, de todas as ligas."""
    partidas = []
    for liga in ligas or LIGAS:
        for ano in anos:
            try:
                partidas += _partidas_do_json(baixar(liga, ano), liga)
            except requests.HTTPError:
                # Temporada que ainda nao existe, ou liga que parou.
                continue
    return validos(sorted(partidas, key=lambda p: p["data"]), PartidaComXg, "Understat")
