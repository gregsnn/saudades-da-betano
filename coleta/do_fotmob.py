"""
Tudo o que vem do FotMob (fonte nao oficial; ver fontes/fonte_fotmob.py).

    coletar_do_fotmob()                ligas e copas de config/ligas_fotmob.txt
    coletar_selecoes_do_fotmob()       jogos de selecao (S no arquivo)
    gols_esperados_das_selecoes()      os lambdas deles, pelo Elo
    escalar_arbitros_da_football_data  arbitro e desfalques dos proximos jogos
                                       da Serie A
    completar_com_detalhes_do_fotmob   placar do intervalo para conferir
    linhas_de_mercado_do_fotmob        cartoes e escanteios, como planilha
    completar_escudos                  escudo de quem veio sem

Cada funcao trata a falha do FotMob sozinha: vira aviso, e o pipeline segue.
"""

from datetime import date, datetime, timedelta

from coleta.principais import _linha_de_resultado
from fontes import fonte_eloratings as eloratings
from fontes import fonte_flashscore as flashscore
from fontes import fonte_football_data_org as api
from fontes import fonte_fotmob as fotmob
from fontes import pares_fotmob
from modelo import banco, selecoes, tabela_de_times
from modelo import modelo_de_gols as previsao
from nucleo import opcoes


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


def coletar_do_fotmob(nomes_por_liga=None):
    """
    As ligas de config/ligas_fotmob.txt, que nenhuma das outras duas fontes cobre.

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
    Colombia em Baltimore). Vem junto o arbitro, os desfalques e a
    escalacao (anotar_antes_do_jogo). Uma requisicao por jogo, so nos
    proximos `dias`.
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


def coletar_selecoes_do_fotmob():
    """
    Os jogos de selecao das competicoes com S em config/ligas_fotmob.txt: os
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
        # Em voz alta: calado, os jogos de selecao somem do painel sem que
        # ninguem saiba por que (aconteceu na primeira execucao no GitHub).
        print(
            f"  [AVISO] modelo das seleções não ajustou: {len(historico)} jogos "
            f"no histórico do eloratings, {len(elo)} no ranking, "
            f"{len(nomes)} nomes"
        )
        return {}
    amistosos = {fotmob.codigo(fotmob.AMISTOSOS_DE_SELECOES, de_selecoes=True)}
    saida = selecoes.gols_esperados_dos_jogos(
        jogos, modelo, elo, selecoes.codigos_por_nome(nomes, elo), amistosos
    )
    if len(saida) < len(jogos):
        print(
            f"  [AVISO] Elo em {len(saida)} de {len(jogos)} jogos de seleção "
            f"(os outros: nome sem par no eloratings)"
        )
    return saida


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


# Jogos por execucao completados pelo Flashscore (a reserva dos numeros,
# fontes/fonte_flashscore.py): o Uruguaio tem ~900 em tres temporadas, e
# cada um custa uma requisicao.
FLASHSCORE_POR_EXECUCAO = 150


def completar_com_flashscore(resultado, resumo, id_fotmob):
    """
    O resumo do FotMob sem numeros (o Uruguaio vem so com lances): posse,
    chutes, escanteios e cartoes do Flashscore, gravados no mesmo resumo.
    Devolve True se foi a rede. Tentado uma vez por jogo: sem par la, fica
    marcado e nao tenta de novo.
    """
    liga = resultado["league"]
    if (liga not in flashscore.RESERVA or "flashscore" in resumo
            or (resumo.get("escanteios") or [None])[0] is not None):
        return False
    inicio = datetime.fromisoformat(str(resultado["date"]).replace("Z", "+00:00"))
    ano = None if inicio.year == date.today().year else inicio.year
    jogos = flashscore.jogos_da_temporada(liga, ano)
    par = flashscore.par_do_jogo(
        jogos, resultado["date"], resultado["home"], resultado["away"],
        [resultado["home_goals"], resultado["away_goals"]],
    )
    resumo["flashscore"] = par["id"] if par else None
    if par:
        numeros = flashscore.numeros_do_jogo(par["id"])
        for chave in ("escanteios", "chutes_no_gol", "defesas", "xg"):
            if numeros.get(chave):
                resumo[chave] = numeros[chave]
        resumo["estatisticas"] = {**numeros, **(resumo.get("estatisticas") or {})}
    fotmob.guardar_resumo(id_fotmob, resumo)
    return True


# O historico de uma liga nova do FotMob, sem ferramentas/baixar_detalhes_
# fotmob.py rodado para ela: tantos jogos antigos por execucao, do mais novo
# para o mais velho. Com o pipeline de 2 em 2 horas sao ~4.800 por dia (as
# dez ligas das copas, 27/09/2026, tem ~5.700 a baixar): uns 7 minutos a
# mais por execucao enquanto falta, nada depois que o cache enche.
HISTORICO_POR_EXECUCAO = 400
# Jogos sem numero nenhum (escanteio, chute, cartao) que bastam para dizer
# que o FotMob nao tem os numeros daquela liga.
SEM_NUMEROS_BASTA = 8


def _contar_numeros(linha, vistos, com_numero):
    """Conta, por liga, os jogos vistos e os que tem algum numero."""
    liga = linha["liga"]
    vistos[liga] = vistos.get(liga, 0) + 1
    amarelos = (linha.get("amarelos_casa") or 0) + (linha.get("amarelos_fora") or 0)
    if (linha.get("escanteios_casa") is not None
            or linha.get("chutes_gol_casa") is not None or amarelos > 0):
        com_numero[liga] = com_numero.get(liga, 0) + 1


def linhas_de_mercado_do_fotmob(resultados, buscar_ate=60, dias_recentes=30,
                                historico_ate=HISTORICO_POR_EXECUCAO):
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

    linhas, buscados, antigos, pela_reserva = [], 0, [], 0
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
                buscar_ate = historico_ate = 0
        if resumo and pela_reserva < FLASHSCORE_POR_EXECUCAO:
            try:
                pela_reserva += completar_com_flashscore(resultado, resumo, id_fotmob)
            except flashscore.ErroDoFlashscore as erro:
                print(f"  [AVISO] Flashscore fora desta vez: {erro}")
                pela_reserva = FLASHSCORE_POR_EXECUCAO
        if resumo:
            linhas.append(fotmob.linha_de_mercado(resultado, resumo))
        elif not recente:
            antigos.append((resultado, id_fotmob))

    # O historico que falta, aos poucos: os mais novos primeiro. Liga em que
    # o FotMob nao tem numero nenhum (so o placar: Eslovenia, Georgia...)
    # sai da fila depois de SEM_NUMEROS_BASTA jogos vazios - baixar o resto
    # seria pagar requisicao por nada.
    antigos.sort(key=lambda par: str(par[0]["date"]), reverse=True)
    vistos, com_numero = {}, {}
    for linha in linhas:
        _contar_numeros(linha, vistos, com_numero)
    completados = pulados = 0
    for resultado, id_fotmob in antigos:
        liga = resultado["league"]
        if vistos.get(liga, 0) >= SEM_NUMEROS_BASTA and not com_numero.get(liga):
            pulados += 1
            continue
        if completados >= historico_ate:
            break
        try:
            resumo = fotmob.detalhes(id_fotmob)
        except fotmob.ErroDoFotmob as erro:
            print(f"  [AVISO] histórico do FotMob fora desta vez: {erro}")
            break
        completados += 1
        linha = fotmob.linha_de_mercado(resultado, resumo)
        _contar_numeros(linha, vistos, com_numero)
        linhas.append(linha)
    if antigos:
        print(f"  histórico do FotMob: {completados} jogos completados, "
              f"{len(antigos) - completados - pulados} ainda faltam"
              + (f" ({pulados} de ligas sem números, pulados)" if pulados else ""))
    if pela_reserva:
        print(f"  números de {pela_reserva} jogos pela reserva (Flashscore)")
    return linhas


def detalhes_dos_encerrados(resultados, fixture_ids, buscar_ate=40):
    """
    fixture_id -> {lances, estatisticas, escalacao} dos jogos encerrados
    pedidos, para rever o jogo depois (banco.guardar_depois_do_jogo e o
    modal da tela). So os que tem pagina no FotMob: as ligas e selecoes de
    la e a Serie A, pelo par. Resumo antigo, sem lances, e buscado de novo,
    ate `buscar_ate` por execucao.
    """
    pedidos = set(fixture_ids)
    id_la = {}
    for liga in LIGAS_COM_DETALHES_DO_FOTMOB:
        daqui = [r for r in resultados
                 if r["league"] == liga and r["fixture_id"] in pedidos]
        if not daqui:
            continue
        try:
            id_la.update(pares_fotmob.ids_dos_jogos(daqui, liga))
        except fotmob.ErroDoFotmob as erro:
            print(f"  [AVISO] sem par no FotMob para {liga} desta vez: {erro}")

    saida, buscados = {}, 0
    for fixture_id in pedidos:
        if fixture_id >= fotmob.BASE_ID:
            id_fotmob = fixture_id - fotmob.BASE_ID
        elif fixture_id in id_la:
            id_fotmob = id_la[fixture_id]
        else:
            continue
        resumo = fotmob.detalhes_em_cache(id_fotmob)
        # Sem lances (resumo antigo) ou com lance sem nome ("<TBD>", que o
        # FotMob as vezes preenche depois): busca de novo.
        incompleto = (resumo is None or "lances" not in resumo
                      or resumo.get("versao", 1) < fotmob.VERSAO_DO_RESUMO
                      or any(not lance["jogador"] for lance in resumo["lances"]))
        if incompleto and buscados < buscar_ate:
            try:
                resumo = fotmob.detalhes(id_fotmob, refazer=True)
                buscados += 1
            except fotmob.ErroDoFotmob as erro:
                print(f"  [AVISO] detalhes do FotMob fora desta vez: {erro}")
                buscar_ate = 0
        if resumo and "lances" in resumo:
            saida[fixture_id] = {
                "lances": resumo["lances"],
                # A versao vai junto: o banco sabe quem buscar de novo.
                "estatisticas": {**(resumo.get("estatisticas") or {}),
                                 "versao": resumo.get("versao", 1)},
                "escalacao": resumo.get("escalacao"),
            }
    return saida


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
                    anotar_antes_do_jogo(partida, id_la[partida["id"]])
        except fotmob.ErroDoFotmob as erro:
            print(f"  [AVISO] sem árbitro de {liga} desta vez: {erro}")


# Ligas em que o xG do FotMob entra na forca do time (tabela_de_times.
# misturar_xg_nos_jogos), com o mesmo peso do Understat. Medido em
# ferramentas/backtest_xg_fotmob.py (26/09/2026): 5.887 jogos destas oito
# ligas, +0,63% de log loss [IC 95% +0,45%, +0,81%], nas duas metades do
# periodo e em sete das oito ligas. As ligas do Understat (Premier, La Liga,
# Serie A, Bundesliga, Ligue 1) seguem com o xG de la, ja medido.
LIGAS_COM_XG_DO_FOTMOB = frozenset({
    "Campeonato Brasileiro Série A", "Brasileirão Série B",
    "Campeonato Argentino", "Campeonato Colombiano",
    "Eredivisie", "Primeira Liga", "Championship", "Campeonato Belga",
})


def xg_do_fotmob(resultados, buscar_ate=40, dias_recentes=30):
    """
    O xG de cada jogo encerrado das LIGAS_COM_XG_DO_FOTMOB, no formato das
    partidas do Understat - e o que misturar_xg_nos_jogos consome. Os nomes
    ja sao os nossos (os de `resultados`), entao o casamento e direto.

    Separado de linhas_de_mercado_do_fotmob de proposito: aquela alimenta
    cartoes e escanteios, que nas ligas europeias ja vem das planilhas -
    passar estas ligas por la contaria esses jogos duas vezes.

    O historico vem do cache (baixar_detalhes_fotmob --xg); jogo recente sem
    detalhe e buscado aqui, ate `buscar_ate` por execucao.
    """
    das_ligas = [r for r in resultados if r["league"] in LIGAS_COM_XG_DO_FOTMOB]
    id_la = {}
    for liga in {r["league"] for r in das_ligas if r["fixture_id"] < fotmob.BASE_ID}:
        try:
            id_la.update(pares_fotmob.ids_dos_jogos(
                [r for r in das_ligas if r["league"] == liga], liga
            ))
        except fotmob.ErroDoFotmob as erro:
            print(f"  [AVISO] sem par no FotMob para o xG de {liga}: {erro}")

    partidas, buscados = [], 0
    for r in das_ligas:
        if r["fixture_id"] >= fotmob.BASE_ID:
            id_fotmob = r["fixture_id"] - fotmob.BASE_ID
        elif r["fixture_id"] in id_la:
            id_fotmob = id_la[r["fixture_id"]]
        else:
            continue
        quando = datetime.fromisoformat(str(r["date"]).replace("Z", "+00:00")).date()
        resumo = fotmob.detalhes_em_cache(id_fotmob)
        recente = (date.today() - quando).days <= dias_recentes
        # Resumo de antes do xG entrar nele (sem a chave "xg"): jogo recente
        # e buscado de novo; historico fica para o baixar_detalhes_fotmob.
        if (resumo is None or "xg" not in resumo) and recente and buscados < buscar_ate:
            try:
                resumo = fotmob.detalhes(id_fotmob, refazer=resumo is not None)
                buscados += 1
            except fotmob.ErroDoFotmob as erro:
                print(f"  [AVISO] detalhes do FotMob fora desta vez: {erro}")
                buscar_ate = 0
        xg = (resumo or {}).get("xg")
        if xg:
            partidas.append({
                "liga": r["league"], "data": quando, "casa": r["home"],
                "fora": r["away"], "xg_casa": xg[0], "xg_fora": xg[1],
            })
    return partidas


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
    saida, por_liga = [], {}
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
            print(f"  (sem par ao vivo para {liga}: {erro})")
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
    """Lances e estatisticas de agora de uma partida de partidas_ao_vivo."""
    return fotmob.ao_vivo(partida["id_fotmob"])
