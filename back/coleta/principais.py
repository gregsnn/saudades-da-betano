"""
As duas fontes principais de jogos, no formato que o resto do projeto usa.

A football-data.org (as treze competicoes da API, com reserva no FotMob se
ela falhar) e as planilhas da football-data.co.uk (as divisoes que a API nao
cobre).
"""

import logging

from fontes import fonte_football_data_org as api
from fontes import fonte_football_data_uk as planilhas_publicas
from fontes import fonte_fotmob as fotmob
from fontes import reserva_fotmob
from modelo import modelo_de_gols as previsao
from modelo import tabela_de_times
from nucleo import nomes_de_times, opcoes

log = logging.getLogger(__name__)


def linha_de_resultado(partida, liga, pais, temporada):
    """Um jogo encerrado, no formato que o resto do projeto consome."""
    intervalo = partida["score"].get("halfTime") or {}
    return {
        "league": liga,
        "country": pais,
        "season": temporada,
        "date": partida["utcDate"],
        "home": partida["homeTeam"]["name"],
        "away": partida["awayTeam"]["name"],
        "home_goals": partida["score"]["fullTime"]["home"],
        "away_goals": partida["score"]["fullTime"]["away"],
        "home_goals_ht": intervalo.get("home"),
        "away_goals_ht": intervalo.get("away"),
        "fixture_id": partida["id"],
        "referee": tabela_de_times.arbitro_do_jogo(partida),
        # A football-data.org informa o numero da rodada; a outra fonte nao,
        # e la o agrupamento e por data. A aba de resultados usa os dois.
        "matchday": partida.get("matchday"),
        # A fase (Apertura, Clausura, oitavas...): o mesmo numero de rodada
        # se repete em fases diferentes da mesma temporada.
        "stage": partida.get("stage"),
    }


def _temporada_com_reserva(codigo, temporada, pode_ficar_em_cache):
    """
    A temporada pela football-data.org; se ela falhar, pelo FotMob, com os
    nomes de time de la (fontes/reserva_fotmob.py); se os dois falharem, pela
    ultima copia guardada aqui. So sem copia nenhuma o erro original segue.
    Chave invalida nao tem reserva: e para aparecer e ser consertada.
    """
    try:
        resposta, do_disco = api.buscar_temporada(
            codigo, temporada, pode_ficar_em_cache
        )
    except (api.ErroQueInterrompeTudo, api.ErroDeUmaCompeticao):
        raise
    except Exception as erro:
        if codigo not in reserva_fotmob.CODIGOS:
            raise
        try:
            resposta = reserva_fotmob.temporada(codigo, temporada)
        except fotmob.ErroDoFotmob:
            guardada = (None if pode_ficar_em_cache
                        else api.temporada_guardada(codigo, temporada))
            if guardada is None:
                raise erro from None
            log.warning(f"  [AVISO] {codigo} {temporada}: sem resposta ({erro}); "
                        "usando a ultima copia guardada")
            return guardada, True
        log.warning(
            f"  [RESERVA] football-data.org falhou em {codigo} {temporada} "
            f"({erro}); temporada veio do FotMob"
        )
        return resposta, False
    if not pode_ficar_em_cache:
        reserva_fotmob.lembrar_nomes(codigo, resposta)
    return resposta, do_disco


def coletar_da_api():
    """
    As treze competicoes da football-data.org.

    O calendario vem junto com o historico de cada temporada, entao o que ja
    aconteceu vira base e o que ainda vai acontecer vira previsao - sem
    gastar uma segunda requisicao para isso.
    """
    jogos_por_time: list = []
    resultados: list = []
    marcados: list = []

    for codigo, temporada_inicial in api.ler_competicoes_escolhidas():
        log.info("")
        log.info(previsao.nome_da_liga(codigo)[1])

        for passado in range(opcoes.TEMPORADAS_ANTERIORES + 1):
            temporada = temporada_inicial - passado
            # A temporada corrente ainda recebe jogos; as antigas, nao, e
            # por isso so elas podem ficar em cache no disco.
            pode_ficar_em_cache = passado > 0

            try:
                resposta, do_disco = _temporada_com_reserva(
                    codigo, temporada, pode_ficar_em_cache
                )
                todas = resposta.get("matches", [])
                encerradas = [
                    p for p in todas if p.get("status") == "FINISHED"
                ]
                a_jogar = [
                    p for p in todas
                    if api.esta_dentro_da_janela(p, opcoes.DIAS_A_FRENTE)
                ]
                marcados.extend(a_jogar)
                # Cancelados e adiados: pipeline/coleta.py separa para o banco.
                marcados.extend(p for p in todas if api.fora_de_jogo_recente(p))

                if not encerradas:
                    log.info(
                        f"  temporada {temporada}: nenhum jogo encerrado ainda."
                    )
                    continue

                # A competicao vem no topo da resposta; o pais vem em cada
                # partida. Nao existe competition.area no formato v4.
                competicao = (
                    resposta.get("competition")
                    or encerradas[0].get("competition")
                    or {}
                )
                liga = competicao.get("name") or codigo
                pais = (encerradas[0].get("area") or {}).get("name") or ""

                for linha in tabela_de_times.uma_linha_por_time(encerradas):
                    linha.update({
                        "league_id": codigo, "league": liga,
                        "country": pais, "season": temporada,
                    })
                    jogos_por_time.append(linha)

                resultados.extend(
                    linha_de_resultado(p, liga, pais, temporada)
                    for p in encerradas
                )

                origem = "do disco" if do_disco else "baixados"
                extra = (
                    f" (+{len(a_jogar)} ainda por jogar)" if a_jogar else ""
                )
                log.info(
                    f"  temporada {temporada}: {len(encerradas)} jogos "
                    f"{origem}{extra}"
                )

            except api.ErroQueInterrompeTudo as erro:
                raise SystemExit(f"\nExecução interrompida - {erro}") from erro
            except Exception as erro:
                log.warning(f"  [AVISO] {codigo} {temporada}: {erro}")

    return jogos_por_time, resultados, marcados


def coletar_das_planilhas_publicas():
    """
    As catorze divisoes que a football-data.org nao cobre.

    Vem ja traduzidas para o mesmo formato, entao daqui para baixo nada sabe
    a diferenca. Nao custa requisicao da cota: e outro servidor, com
    arquivos estaticos que ficam em cache no disco.
    """
    marcados_por_codigo: dict = {}
    for partida in planilhas_publicas.proximos_novos():
        codigo = partida["competition"]["code"]
        marcados_por_codigo.setdefault(codigo, []).append(partida)

    jogos_por_time: list = []
    resultados: list = []
    marcados: list = []
    log.info("")
    log.info("Divisões da segunda fonte")

    for codigo, (liga, pais) in planilhas_publicas.NOVAS_LIGAS.items():
        encerradas = planilhas_publicas.temporadas_novas(codigo)
        if not encerradas:
            continue

        a_jogar = [
            p for p in marcados_por_codigo.get(codigo, [])
            if api.esta_dentro_da_janela(p, opcoes.DIAS_A_FRENTE)
        ]
        marcados.extend(a_jogar)

        for linha in tabela_de_times.uma_linha_por_time(encerradas):
            linha.update({
                "league_id": codigo, "league": liga,
                "country": pais, "season": opcoes.TEMPORADA_ATUAL,
            })
            jogos_por_time.append(linha)

        resultados.extend(
            linha_de_resultado(p, liga, pais, opcoes.TEMPORADA_ATUAL)
            for p in encerradas
        )

        extra = f" (+{len(a_jogar)} ainda por jogar)" if a_jogar else ""
        log.info(f"  {liga}: {len(encerradas)} jogos{extra}")

    return jogos_por_time, resultados, marcados


def traduzir_times_da_champions(jogos, resultados, marcados):
    """
    Os times da Champions (football-data.org) sem linha de liga nacional
    ganham o nome que tem na liga deles nas planilhas: "Club Brugge KV" la,
    "Club Brugge" no Campeonato Belga; "Galatasaray SK" e "Galatasaray".
    Sem isso eles jogavam a Champions so com a campanha na propria copa, sem
    a forca da liga e sem o fator entre ligas.

    So entre ligas europeias, e um nome de liga para um time da copa so. As
    ligas do FotMob nao precisam: elas ja vem com o nome continental
    (coleta.do_fotmob). Devolve o mapa, para o log.
    """
    mapa = _nomes_da_liga_dos_times_da_copa(jogos)
    if mapa:
        _renomear_nas_copas(mapa, jogos, resultados, marcados)
    return mapa


def _nomes_da_liga_dos_times_da_copa(jogos):
    """{nome na copa: nome na liga nacional} dos times da Champions sem liga."""
    copa = "UEFA Champions League"
    nacionais: dict = {}
    for linha in jogos:
        if linha["league"] not in previsao.COMPETICOES_CONTINENTAIS:
            nacionais.setdefault(linha["team"], linha["league"])
    da_copa = {linha["team"] for linha in jogos if linha["league"] == copa}
    sem_liga = sorted(t for t in da_copa if t not in nacionais)
    candidatos = [
        nome for nome, liga in nacionais.items()
        if liga not in previsao.LIGAS_SUL_AMERICANAS and nome not in da_copa
    ]
    # So palavra inteira: as palavras de um nome todas dentro do outro
    # ("brugge" em "brugge kv"). O casador geral aceita pedaco de palavra, e
    # entre centenas de nomes de liga isso fez "SK Sturm Graz" virar "AZ".
    palavras = {nome: set(nomes_de_times.limpar(nome).split()) for nome in candidatos}
    mapa = {}
    # O que nenhuma regra resolve: a tabela manual (nome da planilha ->
    # nome da football-data.org), "St. Gilloise" e "Royale Union
    # Saint-Gilloise".
    manual = {para: de for de, para in nomes_de_times.MANUAL.items()
              if de in palavras}
    for time in sem_liga:
        if time in manual:
            mapa[time] = manual[time]
            continue
        dele = set(nomes_de_times.limpar(time).split())
        achados = [nome for nome, delas in palavras.items()
                   if dele and delas and (dele <= delas or delas <= dele)]
        if len(achados) == 1:
            mapa[time] = achados[0]
    # Dois da copa no mesmo nome de liga: nenhum dos dois, na duvida.
    destinos = list(mapa.values())
    return {k: v for k, v in mapa.items() if destinos.count(v) == 1}


def _renomear_nas_copas(mapa, jogos, resultados, marcados):
    """
    Em todas as copas: o FotMob pode ter traduzido o time da Europa League
    para o nome que ele tinha na Champions ("Celtic FC"), e ele precisa
    seguir o nome novo, senao fica sem liga la.
    """
    copas = previsao.COMPETICOES_CONTINENTAIS
    for linha in jogos:
        if linha["league"] in copas and linha["team"] in mapa:
            linha["team"] = mapa[linha["team"]]
    for linha in resultados:
        if linha["league"] in copas:
            linha["home"] = mapa.get(linha["home"], linha["home"])
            linha["away"] = mapa.get(linha["away"], linha["away"])
    for partida in marcados:
        if (partida.get("competition") or {}).get("name") in copas:
            for lado in ("homeTeam", "awayTeam"):
                nome = partida[lado]["name"]
                if nome in mapa:
                    partida[lado] = {**partida[lado], "name": mapa[nome]}
