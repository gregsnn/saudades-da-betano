"""
As ligas que so o FotMob tem (Serie B e cia.): os jogos encerrados e os
marcados, no formato da football-data.org, com o antes de cada jogo (desfalques,
escalacao) e o arbitro escalado.
"""

import logging

from coleta.do_fotmob.historico import LIGAS_COM_DETALHES_DO_FOTMOB
from coleta.principais import linha_de_resultado
from fontes import fonte_football_data_org as api
from fontes import fonte_fotmob as fotmob
from fontes import pares_fotmob
from modelo import modelo_de_gols as previsao
from modelo import tabela_de_times
from nucleo import opcoes

log = logging.getLogger(__name__)


def anotar_antes_do_jogo(partida, id_fotmob):
    """
    O que a pagina do jogo no FotMob diz antes dele (fotmob.proximo_jogo),
    pendurado na partida: o arbitro (que o modelo de cartoes usa), o pais
    do estadio (campo neutro, nas selecoes), os desfalques e a escalacao
    (so mostrados na tela e guardados no banco; o modelo nao usa).
    """
    resumo = fotmob.proximo_jogo(id_fotmob, partida.get("utcDate"))
    if resumo.get("arbitro"):
        partida["referees"] = [{"type": "REFEREE", "name": resumo["arbitro"]}]
    partida["pais_do_estadio"] = resumo.get("pais_do_estadio")
    partida["desfalques"] = resumo.get("desfalques")
    partida["escalacao"] = resumo.get("escalacao")


def escalar_arbitros(partidas, dias=3, teto=30):
    """
    O arbitro, os desfalques e a escalacao dos jogos dos proximos dias,
    pela pagina de cada um no FotMob (anotar_antes_do_jogo). Uma
    requisicao por jogo, so para os proximos `dias` e no maximo `teto`.
    """
    consultados = 0
    for partida in partidas:
        if consultados >= teto or not api.esta_dentro_da_janela(partida, dias):
            continue
        try:
            anotar_antes_do_jogo(partida, partida["id"] - fotmob.BASE_ID)
        except fotmob.ErroDoFotmob:
            return
        consultados += 1


def _traduzir_times(partidas, nosso_por_id):
    """Troca o nome do FotMob pelo nosso, pelo id do time, onde houver par."""
    for partida in partidas:
        for lado in ("homeTeam", "awayTeam"):
            time = partida[lado]
            nosso = nosso_por_id.get(time["id"] - fotmob.BASE_ID)
            if nosso:
                time["name"] = time["shortName"] = nosso


def _tradutores(nomes_por_liga, copas):
    """
    Dois tradutores de nome (pelo id do time no FotMob):
      * copas: pelos nomes de todas as nossas ligas - cada time da Europa
        League precisa achar a linha da liga nacional dele;
      * ligas: so pelos nomes das competicoes continentais - e o que faz o
        Boca da liga argentina ser o mesmo "CA Boca Juniors" da
        Libertadores. Pelos nomes do Brasileirao, nao: um time que caiu
        teria o mesmo nome na Serie A e na B, e a forca de Serie A poderia
        entrar num jogo de Serie B.
    """
    para_copas: dict = {}
    para_ligas: dict = {}
    if not nomes_por_liga:
        return para_copas, para_ligas
    continentais = {
        liga: nomes for liga, nomes in nomes_por_liga.items()
        if liga in previsao.COMPETICOES_CONTINENTAIS
    }
    try:
        if copas:
            para_copas = pares_fotmob.nossos_por_id(nomes_por_liga)
        para_ligas = pares_fotmob.nossos_por_id(continentais)
    except fotmob.ErroDoFotmob as erro:
        log.warning(f"  [AVISO] sem tradução de nomes do FotMob: {erro}")
    return para_copas, para_ligas


def _temporadas(liga):
    """A temporada atual e as TEMPORADAS_ANTERIORES encerradas: [(dados, qual)]."""
    atual = fotmob.temporada(liga)
    temporadas = [(atual, (atual.get("details") or {}).get("selectedSeason"))]
    anteriores = fotmob.temporadas_disponiveis(atual)[1:]
    for qual in anteriores[:opcoes.TEMPORADAS_ANTERIORES]:
        temporadas.append((fotmob.temporada(liga, qual, encerrada=True), qual))
    return temporadas


def _juntar(dados, qual, codigo, nome, e_a_atual, tradutor, coletado):
    """
    As partidas de uma temporada no que foi coletado: os jogos a jogar (so
    da atual, dentro da janela, com o arbitro), e os encerrados como linhas
    por time e como resultados.
    """
    jogos_por_time, resultados, marcados = coletado
    todas = fotmob.partidas(dados, codigo, nome)
    _traduzir_times(todas, tradutor)
    encerradas = [p for p in todas if p["status"] == "FINISHED"]
    if e_a_atual:
        a_jogar = [
            p for p in todas
            if p["status"] == "TIMED"
            and api.esta_dentro_da_janela(p, opcoes.DIAS_A_FRENTE)
        ]
        escalar_arbitros(a_jogar)
        marcados.extend(a_jogar)
        # Cancelados e adiados vao junto: pipeline/coleta.py separa para o banco.
        marcados.extend(p for p in todas if api.fora_de_jogo_recente(p))
    if not encerradas:
        return
    pais = (dados.get("details") or {}).get("country") or ""
    ano = int(str(qual)[:4]) if qual else opcoes.TEMPORADA_ATUAL
    for linha in tabela_de_times.uma_linha_por_time(encerradas):
        linha.update({"league_id": codigo, "league": nome, "country": pais,
                      "season": ano})
        jogos_por_time.append(linha)
    resultados.extend(linha_de_resultado(p, nome, pais, ano) for p in encerradas)
    log.info(f"  {nome} {qual}: {len(encerradas)} jogos")


def coletar_do_fotmob(nomes_por_liga=None):
    """
    As ligas de config/ligas_fotmob.txt, que nenhuma das outras duas fontes cobre.

    Fonte nao oficial (ver fontes/fonte_fotmob): cada liga que falhar vira
    aviso e as outras seguem. As temporadas encerradas vem do cache depois
    da primeira vez.

    As copas (C no arquivo: Europa League, Copa do Brasil...) juntam times
    de ligas diferentes; os nomes deles viram os das nossas ligas
    (`nomes_por_liga`), para cada um achar a forca da liga nacional dele.
    """
    coletado: tuple[list, list, list] = ([], [], [])
    ligas = fotmob.ler_ligas_escolhidas()
    if not ligas:
        return coletado
    copas = fotmob.ids_de_copas()
    para_copas, para_ligas = _tradutores(nomes_por_liga, copas)

    log.info("")
    log.info("Ligas da terceira fonte (FotMob)")
    for liga, nome in ligas:
        try:
            temporadas = _temporadas(liga)
        except fotmob.ErroDoFotmob as erro:
            log.warning(f"  [AVISO] {nome}: {erro}")
            continue
        tradutor = para_copas if liga in copas else para_ligas
        for i, (dados, qual) in enumerate(temporadas):
            _juntar(dados, qual, fotmob.codigo(liga), nome, i == 0, tradutor, coletado)
    marcados = coletado[2]
    if marcados:
        log.info(f"  ({len(marcados)} jogos marcados nos próximos "
              f"{opcoes.DIAS_A_FRENTE} dias)")
    return coletado


def escalar_arbitros_da_football_data(marcados, dias=3, teto=30):
    """
    O arbitro dos proximos jogos das ligas da football-data.org com detalhe
    no FotMob (a football-data.org so informa o arbitro depois do jogo).
    Uma requisicao por jogo dos proximos `dias`.
    """
    for liga in LIGAS_COM_DETALHES_DO_FOTMOB:
        proximos = [
            p for p in marcados
            if (p.get("competition") or {}).get("name") == liga
            and api.esta_dentro_da_janela(p, dias)
        ][:teto]
        if not proximos:
            continue
        try:
            id_la = pares_fotmob.ids_dos_jogos([
                {"fixture_id": p["id"], "date": p["utcDate"],
                 "home": p["homeTeam"]["name"], "away": p["awayTeam"]["name"]}
                for p in proximos
            ], liga)
            for partida in proximos:
                if partida["id"] in id_la:
                    anotar_antes_do_jogo(partida, id_la[partida["id"]])
        except fotmob.ErroDoFotmob as erro:
            log.warning(f"  [AVISO] sem árbitro de {liga} desta vez: {erro}")
