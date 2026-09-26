"""
O ponto de entrada: roda tudo, na ordem certa, e conta o que aconteceu.

    .venv\\Scripts\\python.exe atualizar.py

Este arquivo nao calcula nada. Ele chama, na ordem, as pecas que calculam:

    coletar_tudo()        junta as duas fontes de jogos num formato so
    montar_os_times()     transforma placar em estatistica por time
    prever_os_jogos()     transforma estatistica em probabilidade
    planilha.escrever()   a planilha
    painel_html.render()  a pagina

Cada fase entrega o que a proxima precisa e nada mais. Se uma delas ficar
grande de novo, e sinal de que virou duas.

Produz dois arquivos:

    futebol_gols.xlsx   estatistica por time, varias abas, para olhar devagar
    jogos.html          os proximos jogos com a probabilidade de cada coisa

E guarda cada previsao em `historico.db`, que e o que permite, algumas
rodadas depois, responder se o modelo acerta - em vez de so afirmar que sim.
"""

import sys
from datetime import date, datetime

import pandas as pd

from fontes import fonte_eloratings as eloratings
from fontes import fonte_football_data_org as api
from fontes import fonte_football_data_uk as planilhas_publicas
from fontes import fonte_fotmob as fotmob
from fontes import fonte_understat, pares_fotmob, reserva_fotmob
from modelo import (
    ajustes_de_estilo,
    banco,
    classificacao,
    escanteios_e_cartoes,
    recalibracao,
    resultados_recentes,
    revisao,
    selecoes,
    tabela_de_times,
)
from modelo import modelo_de_gols as previsao
from nucleo import nomes_de_times as nomes
from nucleo import opcoes
from saida import painel_html, planilha

# Sem isto o console do Windows (cp1252) imprime "S?rie" e pode quebrar.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


# --------------------------------------------------------------------------
# Coleta: duas fontes, um formato so
# --------------------------------------------------------------------------


def _linha_de_resultado(partida, liga, pais, temporada):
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
    }


def _temporada_com_reserva(codigo, temporada, pode_ficar_em_cache):
    """
    A temporada pela football-data.org; se ela falhar, pelo FotMob, com os
    nomes de time de la (fontes/reserva_fotmob.py). So se a reserva tambem
    falhar o erro original segue - e ai vale o tratamento de sempre.
    """
    try:
        resposta, do_disco = api.buscar_temporada(
            codigo, temporada, pode_ficar_em_cache
        )
    except Exception as erro:
        if codigo not in reserva_fotmob.CODIGOS:
            raise
        try:
            resposta = reserva_fotmob.temporada(codigo, temporada)
        except fotmob.ErroDoFotmob:
            raise erro from None
        print(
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
    jogos_por_time, resultados, marcados = [], [], []

    for codigo, temporada_inicial in api.ler_competicoes_escolhidas():
        print()
        print(previsao.nome_da_liga(codigo)[1])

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

                if not encerradas:
                    print(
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
                    _linha_de_resultado(p, liga, pais, temporada)
                    for p in encerradas
                )

                origem = "do disco" if do_disco else "baixados"
                extra = (
                    f" (+{len(a_jogar)} ainda por jogar)" if a_jogar else ""
                )
                print(
                    f"  temporada {temporada}: {len(encerradas)} jogos "
                    f"{origem}{extra}"
                )

            except api.ErroQueInterrompeTudo as erro:
                raise SystemExit(f"\nExecução interrompida - {erro}") from erro
            except Exception as erro:
                print(f"  [AVISO] {codigo} {temporada}: {erro}")

    return jogos_por_time, resultados, marcados


def coletar_das_planilhas_publicas():
    """
    As catorze divisoes que a football-data.org nao cobre.

    Vem ja traduzidas para o mesmo formato, entao daqui para baixo nada sabe
    a diferenca. Nao custa requisicao da cota: e outro servidor, com
    arquivos estaticos que ficam em cache no disco.
    """
    marcados_por_codigo = {}
    for partida in planilhas_publicas.proximos_novos():
        codigo = partida["competition"]["code"]
        marcados_por_codigo.setdefault(codigo, []).append(partida)

    jogos_por_time, resultados, marcados = [], [], []
    print()
    print("Divisões da segunda fonte")
    houve_jogo_marcado = False

    for codigo, (liga, pais) in planilhas_publicas.NOVAS_LIGAS.items():
        encerradas = planilhas_publicas.temporadas_novas(codigo)
        if not encerradas:
            continue

        a_jogar = [
            p for p in marcados_por_codigo.get(codigo, [])
            if api.esta_dentro_da_janela(p, opcoes.DIAS_A_FRENTE)
        ]
        houve_jogo_marcado = houve_jogo_marcado or bool(a_jogar)
        marcados.extend(a_jogar)

        for linha in tabela_de_times.uma_linha_por_time(encerradas):
            linha.update({
                "league_id": codigo, "league": liga,
                "country": pais, "season": opcoes.TEMPORADA_ATUAL,
            })
            jogos_por_time.append(linha)

        resultados.extend(
            _linha_de_resultado(p, liga, pais, opcoes.TEMPORADA_ATUAL)
            for p in encerradas
        )

        extra = f" (+{len(a_jogar)} ainda por jogar)" if a_jogar else ""
        print(f"  {liga}: {len(encerradas)} jogos{extra}")

    if jogos_por_time and not houve_jogo_marcado:
        # Silencio aqui parece defeito, e nao e. O arquivo de proximos jogos
        # desta fonte so enche perto da rodada; em parada de selecao ele fica
        # com a rodada que passou, e nenhuma destas divisoes tem jogo marcado.
        print(
            "  (nenhuma delas tem jogo marcado agora: o arquivo de próximos "
            "jogos desta fonte só enche perto da rodada."
        )
        print(
            "   O histórico delas já está valendo para escanteios e cartões.)"
        )

    return jogos_por_time, resultados, marcados


def escalar_arbitros(partidas, dias=3, teto=30):
    """
    O arbitro dos jogos dos proximos dias, pela pagina de cada um no
    FotMob - e o que o modelo de cartoes usa (escanteios_e_cartoes). Uma
    requisicao por jogo, so para os proximos `dias` e no maximo `teto`.
    """
    consultados = 0
    for partida in partidas:
        if consultados >= teto or not api.esta_dentro_da_janela(partida, dias):
            continue
        try:
            nome = fotmob.arbitro_escalado(partida["id"] - fotmob.BASE_ID)
        except fotmob.ErroDoFotmob:
            return
        consultados += 1
        if nome:
            partida["referees"] = [{"type": "REFEREE", "name": nome}]


def _traduzir_times(partidas, nosso_por_id):
    """Troca o nome do FotMob pelo nosso, pelo id do time, onde houver par."""
    for partida in partidas:
        for lado in ("homeTeam", "awayTeam"):
            time = partida[lado]
            nosso = nosso_por_id.get(time["id"] - fotmob.BASE_ID)
            if nosso:
                time["name"] = time["shortName"] = nosso


def coletar_do_fotmob(nomes_por_liga=None):
    """
    As ligas de ligas_fotmob.txt, que nenhuma das outras duas fontes cobre.

    Fonte nao oficial (ver fontes/fonte_fotmob.py): cada liga que falhar
    vira aviso e as outras seguem. As temporadas encerradas vem do cache
    depois da primeira vez.

    As copas (C no arquivo: Europa League, Copa do Brasil...) juntam times
    de ligas diferentes; os nomes deles viram os das nossas ligas
    (`nomes_por_liga`), para cada um achar a forca da liga nacional dele.
    """
    jogos_por_time, resultados, marcados = [], [], []
    ligas = fotmob.ler_ligas_escolhidas()
    if not ligas:
        return jogos_por_time, resultados, marcados
    # Dois tradutores de nome (pelo id do time no FotMob):
    #   * copas: pelos nomes de todas as nossas ligas - cada time da Europa
    #     League precisa achar a linha da liga nacional dele;
    #   * ligas: so pelos nomes das competicoes continentais - e o que faz o
    #     Boca da liga argentina ser o mesmo "CA Boca Juniors" da
    #     Libertadores. Pelos nomes do Brasileirao, nao: um time que caiu
    #     teria o mesmo nome na Serie A e na B, e a forca de Serie A poderia
    #     entrar num jogo de Serie B.
    copas = fotmob.ids_de_copas()
    para_copas, para_ligas = {}, {}
    if nomes_por_liga:
        continentais = {
            liga: nomes for liga, nomes in nomes_por_liga.items()
            if liga in previsao.COMPETICOES_CONTINENTAIS
        }
        try:
            if copas:
                para_copas = pares_fotmob.nossos_por_id(nomes_por_liga)
            para_ligas = pares_fotmob.nossos_por_id(continentais)
        except fotmob.ErroDoFotmob as erro:
            print(f"  [AVISO] sem tradução de nomes do FotMob: {erro}")

    print()
    print("Ligas da terceira fonte (FotMob)")
    for liga, nome in ligas:
        codigo = fotmob.codigo(liga)
        try:
            atual = fotmob.temporada(liga)
            temporadas = [(atual, (atual.get("details") or {}).get("selectedSeason"))]
            anteriores = fotmob.temporadas_disponiveis(atual)[1:]
            for qual in anteriores[:opcoes.TEMPORADAS_ANTERIORES]:
                temporadas.append(
                    (fotmob.temporada(liga, qual, encerrada=True), qual)
                )
        except fotmob.ErroDoFotmob as erro:
            print(f"  [AVISO] {nome}: {erro}")
            continue

        for dados, qual in temporadas:
            todas = fotmob.partidas(dados, codigo, nome)
            _traduzir_times(todas, para_copas if liga in copas else para_ligas)
            encerradas = [p for p in todas if p["status"] == "FINISHED"]
            if dados is atual:
                a_jogar = [
                    p for p in todas
                    if p["status"] == "TIMED"
                    and api.esta_dentro_da_janela(p, opcoes.DIAS_A_FRENTE)
                ]
                escalar_arbitros(a_jogar)
                marcados.extend(a_jogar)
            if not encerradas:
                continue
            pais = (dados.get("details") or {}).get("country") or ""
            ano = int(str(qual)[:4]) if qual else opcoes.TEMPORADA_ATUAL
            for linha in tabela_de_times.uma_linha_por_time(encerradas):
                linha.update({
                    "league_id": codigo, "league": nome,
                    "country": pais, "season": ano,
                })
                jogos_por_time.append(linha)
            resultados.extend(
                _linha_de_resultado(p, nome, pais, ano) for p in encerradas
            )
            print(f"  {nome} {qual}: {len(encerradas)} jogos")
    a_jogar = sum(1 for p in marcados)
    if a_jogar:
        print(f"  ({a_jogar} jogos marcados nos próximos {opcoes.DIAS_A_FRENTE} dias)")
    return jogos_por_time, resultados, marcados


def _onde_vai_ser(partidas, dias=3, teto=60):
    """
    O pais do estadio dos jogos de selecao dos proximos dias, pela pagina
    de cada um no FotMob: e o que diz se o jogo e em campo neutro (Mexico x
    Colombia em Baltimore). Uma requisicao por jogo, so nos proximos `dias`.
    """
    consultados = 0
    for partida in partidas:
        if consultados >= teto or not api.esta_dentro_da_janela(partida, dias):
            continue
        try:
            partida["pais_do_estadio"] = fotmob.pais_do_estadio(
                partida["id"] - fotmob.BASE_ID
            )
        except fotmob.ErroDoFotmob:
            return
        consultados += 1


def coletar_selecoes_do_fotmob():
    """
    Os jogos de selecao das competicoes com S em ligas_fotmob.txt: os
    marcados (para prever) e os encerrados da temporada (so para conferir).

    Nao viram tabela de time: a forca de uma selecao vem do Elo
    (modelo.selecoes), nao de gols contra adversarios de confederacoes que
    quase nunca se cruzam.
    """
    marcados, encerrados = [], []
    competicoes = fotmob.ler_competicoes_de_selecoes()
    if not competicoes:
        return marcados, encerrados
    print()
    print("Jogos de seleção (FotMob; gols esperados pelo Elo)")
    for liga, nome in competicoes:
        try:
            dados = fotmob.temporada(liga)
        except fotmob.ErroDoFotmob as erro:
            print(f"  [AVISO] {nome}: {erro}")
            continue
        todas = fotmob.partidas(dados, fotmob.codigo(liga, de_selecoes=True), nome)
        a_jogar = [
            p for p in todas
            if p["status"] == "TIMED"
            and api.esta_dentro_da_janela(p, opcoes.DIAS_A_FRENTE)
        ]
        _onde_vai_ser(a_jogar)
        marcados.extend(a_jogar)
        encerrados.extend(
            _linha_de_resultado(p, nome, "", opcoes.TEMPORADA_ATUAL)
            for p in todas if p["status"] == "FINISHED"
        )
        print(f"  {nome}: {len(a_jogar)} jogos marcados")
    return marcados, encerrados


def gols_esperados_das_selecoes(marcados):
    """
    Os gols esperados dos jogos de selecao marcados, pelo Elo. Vazio se nao
    houver jogo de selecao, ou se o eloratings estiver fora do ar - ai esses
    jogos so ficam de fora do painel desta vez.
    """
    # Os das competicoes com S no FotMob, e Copa e Eurocopa da
    # football-data.org: selecao e selecao, venha de onde vier.
    jogos = [
        p for p in marcados
        if (p.get("competition") or {}).get("code", "").startswith("FMS")
        or (p.get("competition") or {}).get("code")
        in selecoes.TORNEIOS_EM_CAMPO_NEUTRO
    ]
    if not jogos:
        return {}
    try:
        historico = eloratings.resultados(desde=2010)
        elo = eloratings.elo_atual()
        nomes = eloratings.nomes_das_selecoes()
    except eloratings.ErroDoEloratings as erro:
        print(f"  [AVISO] sem Elo das seleções desta vez: {erro}")
        return {}
    modelo = selecoes.ModeloDeSelecoes()
    if not modelo.ajustar(historico):
        return {}
    amistosos = {fotmob.codigo(fotmob.AMISTOSOS_DE_SELECOES, de_selecoes=True)}
    return selecoes.gols_esperados_dos_jogos(
        jogos, modelo, elo, selecoes.codigos_por_nome(nomes, elo), amistosos
    )


def completar_com_detalhes_do_fotmob(resultados):
    """
    O placar do intervalo (e o arbitro) dos jogos do FotMob que ainda tem
    mercado esperando conferencia. A lista da temporada so traz o placar
    final; sem o intervalo, os mercados de 1o e 2o tempo nao se conferem.
    Uma requisicao por jogo, e so para os que precisam.
    """
    pendentes = banco.fixtures_com_mercados_pendentes(opcoes.BANCO, fotmob.BASE_ID)
    completados = 0
    for linha in resultados:
        if (linha["fixture_id"] not in pendentes
                or linha.get("home_goals_ht") is not None):
            continue
        try:
            resumo = fotmob.detalhes(linha["fixture_id"] - fotmob.BASE_ID)
        except fotmob.ErroDoFotmob as erro:
            print(f"  [AVISO] detalhes do FotMob fora desta vez: {erro}")
            break
        if resumo.get("intervalo"):
            linha["home_goals_ht"], linha["away_goals_ht"] = resumo["intervalo"]
            completados += 1
        if resumo.get("arbitro") and not linha.get("referee"):
            linha["referee"] = resumo["arbitro"]
    if completados:
        print(f"  placar do intervalo de {completados} jogos do FotMob")


# Ligas da football-data.org cujos cartoes, escanteios e arbitro vem do
# FotMob, pelo par de cada jogo: as europeias ja tem isso nas planilhas; o
# Brasileirao nao tem em lugar nenhum de graca.
LIGAS_COM_DETALHES_DO_FOTMOB = ("Campeonato Brasileiro Série A",)


def linhas_de_mercado_do_fotmob(resultados, buscar_ate=60, dias_recentes=30):
    """
    Cartoes, escanteios e arbitro dos jogos de clube do FotMob, no formato
    das planilhas - para o modelo de escanteios e cartoes cobrir a Serie B.

    O historico vem do cache (ferramentas/baixar_detalhes_fotmob.py enche de
    uma vez); os jogos novos sao buscados aqui, ate `buscar_ate` por
    execucao - uma requisicao cada, e a rodada tem uns dez.
    """
    # Jogo da football-data.org de liga com detalhe no FotMob: o id dele la.
    id_la = {}
    for liga in LIGAS_COM_DETALHES_DO_FOTMOB:
        try:
            id_la.update(pares_fotmob.ids_dos_jogos(
                [r for r in resultados if r["league"] == liga], liga
            ))
        except fotmob.ErroDoFotmob as erro:
            print(f"  [AVISO] sem par no FotMob para {liga} desta vez: {erro}")

    linhas, buscados = [], 0
    for resultado in resultados:
        if resultado["fixture_id"] >= fotmob.BASE_ID:
            id_fotmob = resultado["fixture_id"] - fotmob.BASE_ID
        elif resultado["fixture_id"] in id_la:
            id_fotmob = id_la[resultado["fixture_id"]]
        else:
            continue
        resumo = fotmob.detalhes_em_cache(id_fotmob)
        # Pela rede, so jogo recente (a rodada nova). O historico vem de uma
        # vez por ferramentas/baixar_detalhes_fotmob.py - senao cada liga
        # nova gastaria 60 requisicoes por execucao por semanas.
        recente = (
            date.today() - datetime.fromisoformat(
                str(resultado["date"]).replace("Z", "+00:00")
            ).date()
        ).days <= dias_recentes
        if resumo is None and recente and buscados < buscar_ate:
            try:
                resumo = fotmob.detalhes(id_fotmob)
                buscados += 1
            except fotmob.ErroDoFotmob as erro:
                print(f"  [AVISO] detalhes do FotMob fora desta vez: {erro}")
                buscar_ate = 0
        if resumo:
            linhas.append(fotmob.linha_de_mercado(resultado, resumo))
    return linhas


def completar_escudos(previsoes):
    """
    O escudo de quem ainda nao tem: os times das divisoes das planilhas (que
    nao trazem escudo nenhum) e qualquer outro que tenha vindo sem. Sai do
    FotMob, pelo par de cada time (fontes.pares_fotmob) - uma requisicao por
    liga por semana, e so das ligas com escudo faltando.
    """
    faltando = {}
    for p in previsoes:
        for lado in ("home", "away"):
            if not p.get(f"{lado}_crest"):
                faltando.setdefault(p["league"], set()).add(p[lado])
    completados = 0
    for liga, sem_escudo in faltando.items():
        id_da_liga = pares_fotmob.LIGAS.get(liga)
        if not id_da_liga:
            continue
        try:
            pares, _ = pares_fotmob.casar_times(
                sem_escudo, pares_fotmob.times_da_liga(id_da_liga)
            )
        except fotmob.ErroDoFotmob as erro:
            print(f"  [AVISO] escudos de {liga} fora desta vez: {erro}")
            continue
        for p in previsoes:
            if p["league"] != liga:
                continue
            for lado in ("home", "away"):
                par = pares.get(p[lado])
                if par and not p.get(f"{lado}_crest"):
                    p[f"{lado}_crest"] = fotmob.escudo(par[1])
                    completados += 1
    if completados:
        print(f"  escudos completados pelo FotMob: {completados}")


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
                    nome = fotmob.arbitro_escalado(id_la[partida["id"]])
                    if nome:
                        partida["referees"] = [{"type": "REFEREE", "name": nome}]
        except fotmob.ErroDoFotmob as erro:
            print(f"  [AVISO] sem árbitro de {liga} desta vez: {erro}")


def coletar_tudo():
    """As tres fontes juntas, prontas para virar tabela."""
    jogos, resultados, marcados = coletar_da_api()

    try:
        outros_jogos, outros_resultados, outros_marcados = (
            coletar_das_planilhas_publicas()
        )
        jogos += outros_jogos
        resultados += outros_resultados
        marcados += outros_marcados
    except Exception as erro:
        print()
        print(f"  [AVISO] divisões da segunda fonte fora desta execução: {erro}")

    # Os nomes de cada liga ate aqui: e para eles que os times das copas do
    # FotMob sao traduzidos.
    nomes_por_liga = {}
    for linha in jogos:
        nomes_por_liga.setdefault(linha["league"], set()).add(linha["team"])
    try:
        outros_jogos, outros_resultados, outros_marcados = coletar_do_fotmob(
            nomes_por_liga
        )
        jogos += outros_jogos
        resultados += outros_resultados
        marcados += outros_marcados
    except Exception as erro:
        print()
        print(f"  [AVISO] ligas do FotMob fora desta execução: {erro}")

    try:
        escalar_arbitros_da_football_data(marcados)
    except Exception as erro:
        print(f"  [AVISO] árbitros da football-data.org fora desta vez: {erro}")

    # Selecoes: marcados entram na previsao; encerrados, so na conferencia -
    # fora das medias de liga, que calibram os clubes.
    resultados_de_selecoes = []
    try:
        marcados_de_selecoes, resultados_de_selecoes = coletar_selecoes_do_fotmob()
        marcados += marcados_de_selecoes
    except Exception as erro:
        print()
        print(f"  [AVISO] jogos de seleção fora desta execução: {erro}")

    if not jogos:
        raise SystemExit(
            "Nenhum dado coletado. Verifique os códigos das competições e a "
            "temporada em leagues.txt."
        )
    return jogos, resultados, marcados, resultados_de_selecoes


# --------------------------------------------------------------------------
# Dos jogos para os times
# --------------------------------------------------------------------------


def _peso_por_idade(idade_em_dias):
    """Decaimento exponencial: um ano atras vale metade de hoje."""
    return 0.5 ** (max(idade_em_dias, 0) / opcoes.MEIA_VIDA_EM_DIAS)


def montar_os_times(jogos_por_time, resultados):
    """
    A tabela de times, com o xG ja misturado onde ha.

    Devolve tambem o quadro de jogos e as partidas da Understat ja buscadas
    - `prever_os_jogos` repassa as partidas para `ajustes_de_estilo` (deep
    completions), que senao buscaria e casaria nome de novo por conta
    propria, com a mesma fonte e o mesmo resultado.
    """
    quadro = pd.DataFrame(jogos_por_time)
    quadro["date"] = pd.to_datetime(quadro["date"], utc=True, format="mixed")

    idade = (
        pd.Timestamp.now(tz="UTC") - quadro["date"]
    ).dt.total_seconds() / 86400
    quadro["w"] = 0.5 ** (
        idade.clip(lower=0) / opcoes.MEIA_VIDA_EM_DIAS
    )

    for resultado in resultados:
        dias = (
            pd.Timestamp.now(tz="UTC") - pd.Timestamp(resultado["date"])
        ).total_seconds() / 86400
        resultado["weight"] = _peso_por_idade(dias)

    # O xG entra antes da tabela: e ele que alimenta a forca de cada time nas
    # seis ligas cobertas. Fonte fora do ar nao pode derrubar o resto - sem
    # xG o modelo volta a ser o de gols, que e o que sempre foi.
    try:
        partidas_da_understat = fonte_understat.carregar()
    except Exception as erro:
        print()
        print(f"  (sem xG nem ajuste de profundidade desta vez: {erro})")
        partidas_da_understat = []

    try:
        quadro, com_xg = tabela_de_times.misturar_xg_nos_jogos(
            quadro, partidas_da_understat
        )
        if com_xg:
            print()
            print(f"  xG em {com_xg} de {len(quadro)} partidas coletadas")
    except Exception as erro:
        print()
        print(f"  (sem xG desta vez: {erro})")
        quadro["gf_modelo"] = quadro["gf"].astype(float)
        quadro["ga_modelo"] = quadro["ga"].astype(float)

    todos = tabela_de_times.montar(quadro)
    times = todos[todos["games"] >= opcoes.JOGOS_MINIMOS].copy()
    _avisar_sobre_times_de_fora(todos, times)

    if times.empty:
        raise SystemExit(
            f"Nenhum time atingiu {opcoes.JOGOS_MINIMOS} jogos. Reduza "
            "MIN_GAMES no .env ou espere a temporada avançar."
        )

    times = tabela_de_times.acrescentar_forcas(times, quadro)
    times = tabela_de_times.acrescentar_notas(times)
    return times, quadro, partidas_da_understat


def _avisar_sobre_times_de_fora(todos, mantidos):
    """
    Sem este aviso, uma liga inteira some da planilha em silencio.

    Acontece no comeco da temporada, quando ninguem jogou o bastante ainda -
    e a pessoa procura um bug que nao existe.
    """
    de_fora = todos[todos["games"] < opcoes.JOGOS_MINIMOS]
    if de_fora.empty:
        return

    print()
    for liga, subconjunto in de_fora.groupby("league"):
        restaram = (
            int((mantidos["league"] == liga).sum())
            if not mantidos.empty else 0
        )
        destino = (
            "liga inteira fora do relatório" if restaram == 0
            else f"{restaram} times mantidos"
        )
        print(
            f"  [AVISO] {liga}: {len(subconjunto)} times com menos de "
            f"{opcoes.JOGOS_MINIMOS} jogos - {destino}"
        )
    print(
        f"  Para incluir esses times, reduza MIN_GAMES "
        f"(hoje {opcoes.JOGOS_MINIMOS}) no arquivo .env."
    )


# --------------------------------------------------------------------------
# Juncao das fontes na hora de prever
# --------------------------------------------------------------------------


def anexar_classificacao(previsoes, resultados):
    """
    Poe colocacao e forma recente de cada time no jogo.

    Os dois lados de um jogo podem vir de ligas diferentes (Champions
    League, por exemplo) - por isso usa `liga_da_casa`/`liga_do_visitante`
    (a liga onde o TIME joga de verdade), nao `league` (a competicao do
    jogo em si). Mesma fonte que o resto do projeto, nomes ja batem: sem
    traducao nenhuma, ao contrario de escanteios e cartoes.
    """
    tabela = classificacao.montar(resultados)
    if not tabela:
        return previsoes

    com_dado = 0
    for jogo in previsoes:
        casa = tabela.get((jogo.get("liga_da_casa"), jogo["home"]))
        fora = tabela.get((jogo.get("liga_do_visitante"), jogo["away"]))
        if casa:
            jogo["home_colocacao"] = casa["posicao"]
            jogo["home_forma"] = casa["forma"]
            jogo["home_sequencia"] = casa["sequencia"]
            jogo["home_saldo_recente"] = casa["saldo_recente"]
            com_dado += 1
        if fora:
            jogo["away_colocacao"] = fora["posicao"]
            jogo["away_forma"] = fora["forma"]
            jogo["away_sequencia"] = fora["sequencia"]
            jogo["away_saldo_recente"] = fora["saldo_recente"]

    if com_dado:
        print(f"  colocação e forma em {com_dado} de {len(previsoes)} jogos")
    return previsoes


def anexar_escanteios_e_cartoes(previsoes, historico_das_planilhas):
    """
    Poe escanteios e cartoes esperados em cada jogo que tiver historico.

    Os nomes dos times vem de duas fontes diferentes, entao passam pelo
    modulo `nomes` antes de casar. Jogo de campeonato que a fonte nao cobre
    fica sem esses numeros, e e assim que deve ser.
    """
    historicos = {
        estatistica: escanteios_e_cartoes.construir(
            historico_das_planilhas, estatistica
        )
        for estatistica in escanteios_e_cartoes.COLUNAS
    }

    # Traduz o nome do nosso lado para o nome da outra fonte, por campeonato.
    times_por_liga = {}
    for (liga, equipe) in historicos["escanteios"].times:
        times_por_liga.setdefault(liga, set()).add(equipe)

    # O casamento vai sempre da outra fonte para a nossa, porque a tabela
    # manual de `nomes` e chaveada pelos nomes de la ("Sp Lisbon"). Depois
    # invertemos, que e o sentido que este codigo precisa consultar.
    traducao = {}
    ligas_previstas = {p["league"] for p in previsoes} & set(times_por_liga)
    for liga in ligas_previstas:
        nossos = {
            p[lado] for p in previsoes if p["league"] == liga
            for lado in ("home", "away")
        }
        mapa = nomes.mapear(times_por_liga[liga], nossos)[0]
        traducao[liga] = {nosso: deles for deles, nosso in mapa.items()}

    com_numero = 0
    for jogo in previsoes:
        mapa = traducao.get(jogo["league"])
        if not mapa:
            continue
        casa, fora = mapa.get(jogo["home"]), mapa.get(jogo["away"])
        if not casa or not fora:
            continue
        # O arbitro, quando a fonte ja publicou quem apita (planilhas e
        # FotMob publicam antes do jogo; a football-data.org, so depois).
        achado = escanteios_e_cartoes.prever_jogo(
            historicos, jogo["league"], casa, fora, jogo.get("referee")
        )
        if achado:
            jogo["extras"] = achado
            com_numero += 1

    if com_numero:
        print(
            f"  escanteios e cartões estimados em {com_numero} de "
            f"{len(previsoes)} jogos"
        )
    return previsoes


def anexar_odds_do_mercado(previsoes, entradas):
    """
    Poe o preco de fechamento em cada entrada que tiver mercado publicado.

    Serve para duas coisas: mostrar se a odd paga o risco e, sobretudo,
    ficar guardada no banco - sem preco da para medir acerto, mas nao lucro.
    A fonte e gratuita e cobre poucos mercados, entao a maioria das entradas
    segue sem odd, e isso e esperado.
    """
    try:
        linhas = planilhas_publicas.proximos()
        por_jogo = planilhas_publicas.casar_com_previsoes(previsoes, linhas)
        planilhas_publicas.anexar_odds(entradas, por_jogo)
        com_preco = sum(1 for e in entradas if e.get("odd_mercado"))
        if com_preco:
            print(
                f"  odds do mercado em {com_preco} de {len(entradas)} "
                f"entradas ({len(por_jogo)} jogos)"
            )
    except Exception as erro:
        # Fonte externa fora do ar nao pode derrubar o painel inteiro: o
        # preco e um extra, a probabilidade e o produto.
        print(f"  (sem odds do mercado desta vez: {erro})")
        for entrada in entradas:
            entrada.setdefault("odd_mercado", None)
            entrada.setdefault("valor", None)
    return entradas


# --------------------------------------------------------------------------
# Previsao
# --------------------------------------------------------------------------


def construir_ajustes_de_estilo(times, historico_das_planilhas, partidas_da_understat):
    """
    Chute a gol e profundidade de construcao, prontos para o lambda.

    Os dois reaproveitam coleta que ja aconteceu em outro lugar do pipeline -
    chute a gol vem do mesmo `historico_das_planilhas` de odds e escanteios,
    profundidade vem das mesmas partidas que `montar_os_times` ja buscou
    para o xG. Nenhuma chamada de rede nova.
    """
    nossos_times_por_liga = {
        liga: set(grupo["team"]) for liga, grupo in times.groupby("league")
    }

    ajustes = [
        ajustes_de_estilo.construir_chutes(
            nossos_times_por_liga, historico_das_planilhas
        )
    ]

    try:
        ajustes.append(
            ajustes_de_estilo.construir_deep(
                nossos_times_por_liga, partidas_da_understat
            )
        )
    except Exception as erro:
        print(f"  (sem ajuste de profundidade desta vez: {erro})")

    return ajustes


def prever_os_jogos(times, quadro, resultados, marcados, arbitros,
                     partidas_da_understat, resultados_de_selecoes=()):
    """
    De estatistica para probabilidade, e da probabilidade para a tela.

    `quadro` (uma linha por time por jogo) alimenta a forca por maxima
    verossimilhanca, que corrige por forca do adversario onde a amostra da
    liga sustentar - ver nucleo.forca_mle. Devolve tudo que o painel
    precisa desenhar, ja com o banco atualizado.
    """
    proximos = sorted(marcados, key=lambda p: p["utcDate"])

    # A media real da liga: e contra ela que a probabilidade do jogo informa.
    medias = previsao.league_baselines(resultados)
    for liga, valores in previsao.combined_baselines(resultados).items():
        medias.setdefault(liga, {}).update(valores)

    # Buscada uma vez so: alimenta o ajuste de chutes a gol (antes da
    # previsao) e escanteios/cartoes (depois). Falhar aqui nao pode derrubar
    # o pipeline - os dois extras sao bonus, a previsao de gol e o produto.
    try:
        historico_das_planilhas = planilhas_publicas.carregar()
    except Exception as erro:
        print(f"  (sem chutes a gol nem escanteios/cartões desta vez: {erro})")
        historico_das_planilhas = []
    # A Serie B (e o que mais vier do FotMob) entra no mesmo historico de
    # escanteios e cartoes, no mesmo formato.
    try:
        historico_das_planilhas = (
            list(historico_das_planilhas) + linhas_de_mercado_do_fotmob(resultados)
        )
    except Exception as erro:
        print(f"  (sem escanteios/cartões do FotMob desta vez: {erro})")

    ajustes = construir_ajustes_de_estilo(
        times, historico_das_planilhas, partidas_da_understat
    )

    # A calibracao que esta valendo: a do backtest, mais o que a
    # recalibracao automatica ja ajustou (modelo.recalibracao).
    ajuste_de_calibracao = recalibracao.ler_ajuste(opcoes.ARQUIVO_CALIBRACAO)

    previsoes, ignorados = previsao.build_predictions(
        times, proximos, medias, arbitros,
        ajustes_de_estilo=ajustes, games=quadro,
        ajuste_de_calibracao=ajuste_de_calibracao,
        lambdas_externos=gols_esperados_das_selecoes(proximos),
    )
    banco.guardar_previsoes(opcoes.BANCO, previsoes)
    try:
        completar_escudos(previsoes)
    except Exception as erro:
        print(f"  (sem escudos extras desta vez: {erro})")
    # Todos os mercados, com qualquer chance - nao so o que vira entrada.
    banco.guardar_mercados(opcoes.BANCO, previsoes)

    # Jogos que ja terminaram e tinham previsao: e o que permite medir depois
    # se o modelo acerta, em vez de so afirmar que acerta.
    todos_os_resultados = list(resultados) + list(resultados_de_selecoes)
    completar_com_detalhes_do_fotmob(todos_os_resultados)
    conferidos = banco.conferir_previsoes(opcoes.BANCO, todos_os_resultados)
    mercados_conferidos = banco.conferir_mercados(opcoes.BANCO, todos_os_resultados)

    # Com as conferencias em dia, a calibracao da versao atual e remedida.
    # Se algum mercado pedir, o ajuste novo vale a partir da proxima
    # execucao - as previsoes desta ja sairam com o ajuste antigo.
    conferidas = banco.previsoes_conferidas(opcoes.BANCO)
    medicao = recalibracao.medir(
        conferidas,
        recalibracao.versao(previsao.MODEL_VERSION, ajuste_de_calibracao),
    )
    novo_ajuste = recalibracao.aplicar_medicao(
        medicao, ajuste_de_calibracao, previsao.CALIBRACAO
    )
    if novo_ajuste:
        recalibracao.gravar_ajuste(opcoes.ARQUIVO_CALIBRACAO, novo_ajuste)

    entradas = previsao.entries(previsoes)

    # Colocacao e forma recente: contexto, nao calculo - vem do mesmo
    # `resultados` que o resto do pipeline ja tem, sem requisicao nova.
    try:
        anexar_classificacao(previsoes, resultados)
    except Exception as erro:
        print(f"  (sem colocação/forma desta vez: {erro})")

    # Escanteios e cartoes ganham pouco da media do campeonato, mas o numero
    # esperado em si ja diz coisa que o placar nao diz.
    try:
        anexar_escanteios_e_cartoes(previsoes, historico_das_planilhas)
    except Exception as erro:
        print(f"  (sem escanteios/cartões desta vez: {erro})")

    anexar_odds_do_mercado(previsoes, entradas)

    # Guarda cada entrada mostrada e confere as antigas contra o placar. E o
    # que permite, daqui a algumas rodadas, responder se as entradas que o
    # painel destaca realmente batem.
    banco.guardar_entradas(opcoes.BANCO, entradas)

    return {
        "previsoes": previsoes,
        "entradas": entradas,
        "ignorados": ignorados,
        "conferidos": conferidos,
        "mercados_conferidos": mercados_conferidos,
        # Seleções também: fora das médias de liga, mas dentro da conferência.
        "entradas_conferidas": banco.conferir_entradas(
            opcoes.BANCO, todos_os_resultados
        ),
        # Todos os mercados de todas as previsoes, em todas as faixas.
        "acerto_dos_mercados": banco.acerto_dos_mercados(opcoes.BANCO),
        "calibracao": banco.calibracao_medida(opcoes.BANCO),
        "metricas": banco.acerto_do_modelo(opcoes.BANCO),
        "acerto_das_entradas": banco.acerto_das_entradas(opcoes.BANCO),
        "lucro_das_entradas": banco.lucro_das_entradas(opcoes.BANCO),
        # As duas ultimas rodadas de cada campeonato: o contexto de quanto
        # tem saido de gol, que a aba dos proximos jogos nao mostra.
        "rodadas": resultados_recentes.montar(resultados, opcoes.BANCO),
        # O modelo errou ou deu azar: cada previsao conferida contra o que
        # ela mesma esperava, contando a variacao natural.
        "revisao": revisao.montar(conferidas),
        "recalibracao": {
            "medicao": medicao,
            "ajuste": ajuste_de_calibracao,
            "novo": novo_ajuste,
        },
    }


# --------------------------------------------------------------------------
# O relatorio final
# --------------------------------------------------------------------------


def contar_o_que_aconteceu(resultado):
    """O resumo no terminal. E o unico lugar onde o projeto fala sozinho."""
    print()
    print(
        f"{len(resultado['previsoes'])} jogos previstos para os próximos "
        f"{opcoes.DIAS_A_FRENTE} dias."
    )

    ignorados = resultado["ignorados"]
    if ignorados:
        verbo = "ficou" if len(ignorados) == 1 else "ficaram"
        print(
            f"  {len(ignorados)} {verbo} de fora: campeonato sem histórico "
            "coletado."
        )
    if resultado["entradas_conferidas"]:
        total = resultado["acerto_das_entradas"]["total"]
        print(
            f"  {resultado['entradas_conferidas']} entradas conferidas contra "
            f"o placar (total já medido: {total})."
        )
    if resultado["conferidos"]:
        print(
            f"  {resultado['conferidos']} previsões antigas foram conferidas "
            "com o resultado real."
        )
    # O balanco da rodada: o que foi conferido e se ficou dentro do que o
    # modelo esperava. Vai para o log do .bat - da para ler sem abrir o
    # painel.
    if resultado["conferidos"] or resultado["mercados_conferidos"]:
        print(
            f"  Conferidos agora: {resultado['conferidos']} jogos, "
            f"{resultado['mercados_conferidos']} mercados."
        )
    linhas = revisao.balanco(
        resultado["revisao"], resultado["acerto_dos_mercados"], date.today()
    )
    if linhas:
        print()
        print("Balanço da rodada (a aba Revisão tem o detalhe)")
        for linha in linhas:
            print(linha)
        print()

    novo = resultado["recalibracao"]["novo"]
    if novo:
        print(
            "  Recalibrado (vale a partir da próxima execução): "
            + ", ".join(novo["mercados"])
        )
    for metrica in resultado["metricas"]:
        print(
            f"  {metrica['mercado']:<16} Brier {metrica['brier']:.3f} | "
            f"log loss {metrica['log_loss']:.3f} | "
            f"ganho {metrica['ganho']:+.1%} ({metrica['jogos']} jogos)"
        )
    print(
        f"  {len(resultado['entradas'])} opções de aposta com "
        f"{opcoes.CHANCE_MINIMA_DA_ENTRADA:.0%} de chance ou mais."
    )
    print()
    print(f"Painel pronto: {opcoes.PAGINA.resolve()}")
    print(f"Banco exportado em: {opcoes.PASTA_EXPORTACOES.resolve()}")
    print(f"Requisições usadas nesta execução: {api.ritmo.total}")


def main():
    api.exigir_chave()

    jogos_por_time, resultados, marcados, resultados_de_selecoes = coletar_tudo()
    times, quadro, partidas_da_understat = montar_os_times(
        jogos_por_time, resultados
    )

    # Ficha de cada arbitro, sempre contra a media do campeonato dele. Sai
    # aqui porque a planilha e a previsao usam a mesma.
    arbitros = previsao.referee_stats(resultados)

    planilha.escrever(
        times, resultados, arbitros,
        quantas_ligas=times["league"].nunique(),
        requisicoes=api.ritmo.total,
    )

    resultado = prever_os_jogos(
        times, quadro, resultados, marcados, arbitros, partidas_da_understat,
        resultados_de_selecoes,
    )

    # CSV de fora do SQLite, sobrescrito a cada execucao. Sem isto a
    # exportacao vira um pedido manual que ninguem lembra de repetir - e
    # ja aconteceu aqui: o ultimo CSV ficou um dia inteiro atrasado do banco.
    banco.exportar_csv(opcoes.BANCO, opcoes.PASTA_EXPORTACOES)

    painel_html.render(
        opcoes.PAGINA,
        resultado["previsoes"],
        resultado["entradas"],
        resultado["calibracao"],
        resultado["ignorados"],
        resultado["metricas"],
        opcoes.CHANCE_MINIMA_DA_ENTRADA,
        resultado["acerto_das_entradas"],
        resultado["lucro_das_entradas"],
        resultado["rodadas"],
        resultado["revisao"],
        resultado["recalibracao"],
        resultado["acerto_dos_mercados"],
    )
    contar_o_que_aconteceu(resultado)


if __name__ == "__main__":
    main()
