"""
Os jogos rolando agora, para os bilhetes ao vivo, e o detalhe de cada um.
"""

import logging
from datetime import timedelta

import banco
from fontes import fonte_flashscore as flashscore
from fontes import fonte_fotmob as fotmob
from fontes import pares_fotmob

log = logging.getLogger(__name__)


def partidas_ao_vivo(agora, db_path):
    """
    As partidas de agora, para os bilhetes ao vivo: cada uma com o id da
    nossa previsao (`id`) e o do FotMob (`id_fotmob`, para o detalhe). As
    ligas do FotMob vem direto. As da football-data.org e das planilhas
    (Premier League, Brasileirao, Champions...) - que ate 27/09/2026 nao
    ganhavam bilhete ao vivo nenhum - pelo par de cada jogo de hoje no FotMob
    (pares_fotmob): uma pagina de temporada por liga com jogo agora.
    """
    nossas = fotmob.ler_ligas_escolhidas()
    ja = {id_la for id_la, _ in nossas}
    de_outras = [(id_la, nome) for nome, id_la in pares_fotmob.LIGAS.items()
                 if id_la not in ja]
    partidas = fotmob.jogos_de_agora(
        agora, nossas + de_outras, fotmob.ler_competicoes_de_selecoes()
    )
    nomes_de_outras = {nome for _, nome in de_outras}
    saida: list = []
    por_liga: dict = {}
    for partida in partidas:
        partida = {**partida, "id_fotmob": partida["id"] - fotmob.BASE_ID}
        liga = (partida.get("competition") or {}).get("name")
        if liga in nomes_de_outras:
            por_liga.setdefault(liga, []).append(partida)
        else:
            saida.append(partida)
    if not por_liga:
        return _sem_repetidas(saida)
    nossos = banco.previsoes_entre(
        db_path, (agora - timedelta(hours=4)).isoformat(),
        (agora + timedelta(hours=1)).isoformat(), por_liga,
    )
    for liga, lista in por_liga.items():
        linhas = [{"fixture_id": f, "date": v["data"], "home": v["casa"],
                   "away": v["fora"]} for f, v in nossos.items() if v["liga"] == liga]
        try:
            par = pares_fotmob.ids_dos_jogos(linhas, liga)
        except fotmob.ErroDoFotmob as erro:
            log.warning(f"  (sem par ao vivo para {liga}: {erro})")
            continue
        nosso_do_fotmob = {id_la: nosso for nosso, id_la in par.items()}
        for partida in lista:
            nosso = nosso_do_fotmob.get(partida["id_fotmob"])
            if nosso is not None:
                saida.append({**partida, "id": nosso})
    return _sem_repetidas(saida)


def _sem_repetidas(partidas):
    """
    Cada partida uma vez so, pelo id: a mesma liga pode vir de duas listas
    (a nossa e a de selecoes, ou do par da football-data), e o jogo
    repetido virava entrada repetida no bilhete ao vivo (28/09/2026).
    """
    return list({p["id"]: p for p in partidas}.values())


def detalhe_ao_vivo(partida):
    """
    Lances e estatisticas de agora de uma partida de partidas_ao_vivo. Nas
    ligas em que o FotMob nao tem numero (Uruguai, Serie C...), os do
    Flashscore (desde 30/09/2026); com ele fora, segue so com o do FotMob.
    """
    detalhe = fotmob.ao_vivo(partida["id_fotmob"])
    try:
        return flashscore.completar_ao_vivo(
            detalhe, (partida.get("competition") or {}).get("name"),
            partida["utcDate"], partida["homeTeam"]["name"],
            partida["awayTeam"]["name"])
    except flashscore.ErroDoFlashscore as erro:
        log.warning(f"  (sem numeros ao vivo do Flashscore: {erro})")
        return detalhe
