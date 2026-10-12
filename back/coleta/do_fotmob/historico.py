"""
O historico jogo a jogo: o intervalo, os escanteios, cartoes, chutes e
defesas de cada jogo (FotMob, e o Flashscore para o que o FotMob nao tem), aos
poucos por execucao, e o depois de cada jogo encerrado.
"""

import logging
from datetime import date, datetime

import banco
from fontes import fonte_flashscore as flashscore
from fontes import fonte_fotmob as fotmob
from fontes import identidade_do_jogo as identidade
from fontes import pares_fotmob
from nucleo import opcoes

log = logging.getLogger(__name__)


def completar_com_detalhes_do_fotmob(resultados):
    """
    O placar do intervalo (e o arbitro) dos jogos do FotMob que ainda tem
    mercado esperando conferencia. A lista da temporada so traz o placar
    final; sem o intervalo, os mercados de 1o e 2o tempo nao se conferem.
    Uma requisicao por jogo, e so para os que precisam.
    """
    pendentes = banco.fixtures_com_mercados_pendentes(opcoes.BANCO)
    completados = 0
    for linha in resultados:
        # O jogo no FotMob: o proprio id, ou o da fonte que deu o placar a uma
        # previsao de outra (casos/identidade.py).
        # O id do Flashscore e texto: nao e jogo do FotMob.
        origem = str(linha.get("id_de_origem") or linha["fixture_id"])
        if (not origem.isdigit() or int(origem) < fotmob.BASE_ID
                or linha["fixture_id"] not in pendentes
                or linha.get("home_goals_ht") is not None):
            continue
        try:
            resumo = fotmob.detalhes(int(origem) - fotmob.BASE_ID)
        except fotmob.ErroDoFotmob as erro:
            log.warning(f"  [AVISO] detalhes do FotMob fora desta vez: {erro}")
            break
        if resumo.get("intervalo"):
            linha["home_goals_ht"], linha["away_goals_ht"] = resumo["intervalo"]
            completados += 1
        if resumo.get("arbitro") and not linha.get("referee"):
            linha["referee"] = resumo["arbitro"]
    if completados:
        log.info(f"  placar do intervalo de {completados} jogos do FotMob")


# Ligas da football-data.org cujos cartoes, escanteios e arbitro vem do
# FotMob, pelo par de cada jogo: as europeias ja tem isso nas planilhas; o
# Brasileirao nao tem em lugar nenhum de graca.
LIGAS_COM_DETALHES_DO_FOTMOB = ("Campeonato Brasileiro Série A",)

# As ligas cujos numeros do jogo (chutes, escanteios, cartoes, defesas,
# faltas) vem das planilhas da football-data.co.uk. Elas pararam de atualizar
# a temporada 2026/27 em 20/09/2026 e 62 bilhetes de 9 e 10/10 ficaram abertos
# esperando numero. Daqui o FotMob so confere os mercados (depois_do_jogo ->
# contagens_do_fotmob): NAO entram em linhas_de_mercado_do_fotmob, senao a
# media de cartoes e escanteios contaria o jogo duas vezes quando a planilha
# voltar.
LIGAS_DAS_PLANILHAS_COM_DETALHES = tuple(
    liga for liga in pares_fotmob.LIGAS
    if liga not in LIGAS_COM_DETALHES_DO_FOTMOB
)


# Jogos por execucao completados pelo Flashscore (a reserva dos numeros,
# fontes/fonte_flashscore.py): o Uruguaio tem ~900 em tres temporadas, e
# cada um custa uma requisicao.
FLASHSCORE_POR_EXECUCAO = 150
# Logo depois do apito, o Flashscore ainda nao tem o jogo (ou os numeros)
# na pagina de resultados: ate este tanto de dias, cada execucao tenta de
# novo. Depois, uma tentativa basta - o historico antigo sem par la nao
# muda. Ate 28/09/2026 era uma tentativa so: o jogo que acabava minutos
# antes da execucao ficava sem numeros para sempre, e os bilhetes de
# chute e escanteio dele, sem conferir.
DIAS_TENTANDO_O_FLASHSCORE = 3
# A versao da leitura do Flashscore: quem foi tentado com uma leitura mais
# velha (sem par por causa dela) tenta mais uma vez. 2: os jogos embutidos
# na pagina de resultados (29/09/2026 - antes, o Uruguaio parava em maio).
LEITURA_DO_FLASHSCORE = 2


def completar_com_flashscore(resultado, resumo, id_fotmob):
    """
    O resumo do FotMob sem numeros (o Uruguaio vem so com lances): posse,
    chutes, escanteios e cartoes do Flashscore, gravados no mesmo resumo.
    Devolve True se foi a rede. Sem par la (ou com o par sem numeros),
    tenta de novo nas execucoes seguintes enquanto o jogo e recente.
    """
    liga = resultado["league"]
    if (liga not in flashscore.RESERVA or resumo.get("flashscore")
            or (resumo.get("escanteios") or [None])[0] is not None):
        return False
    inicio = datetime.fromisoformat(str(resultado["date"]).replace("Z", "+00:00"))
    recente = (date.today() - inicio.date()).days <= DIAS_TENTANDO_O_FLASHSCORE
    tentado_com_esta = resumo.get("flashscore_leitura") == LEITURA_DO_FLASHSCORE
    if "flashscore" in resumo and not recente and tentado_com_esta:
        return False
    jogos = flashscore.jogos_da_temporada(
        liga, flashscore.temporada_do_jogo(liga, inicio))
    par = flashscore.par_do_jogo(
        jogos, resultado["date"], resultado["home"], resultado["away"],
        [resultado["home_goals"], resultado["away_goals"]],
    )
    numeros = flashscore.numeros_do_jogo(par["id"]) if par else {}
    # So fica marcado como feito quando veio numero; senao, "tentado".
    resumo["flashscore"] = par["id"] if par and numeros else None
    resumo["flashscore_leitura"] = LEITURA_DO_FLASHSCORE
    for chave in ("escanteios", "chutes_no_gol", "defesas", "xg"):
        if numeros.get(chave):
            resumo[chave] = numeros[chave]
    if numeros:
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


def _ids_no_fotmob(resultados):
    """fixture_id -> id do jogo no FotMob, dos jogos que o FotMob tem."""
    ids = {r["fixture_id"]: r["fixture_id"] - fotmob.BASE_ID
           for r in resultados if r["fixture_id"] >= fotmob.BASE_ID}
    # Jogo da football-data.org de liga com detalhe no FotMob: o id dele la.
    for liga in LIGAS_COM_DETALHES_DO_FOTMOB:
        try:
            ids.update(pares_fotmob.ids_dos_jogos(
                [r for r in resultados if r["league"] == liga], liga
            ))
        except fotmob.ErroDoFotmob as erro:
            log.warning(f"  [AVISO] sem par no FotMob para {liga} desta vez: {erro}")
    return ids


def _recente(resultado, dias):
    data = datetime.fromisoformat(str(resultado["date"]).replace("Z", "+00:00")).date()
    return (date.today() - data).days <= dias


def _do_cache_e_recentes(resultados, ids, buscar_ate, dias_recentes):
    """
    A primeira passada: o que ja esta no cache, e os jogos recentes (a rodada
    nova) pela rede, ate `buscar_ate`. O historico vem de uma vez por
    ferramentas/baixar_detalhes_fotmob.py - senao cada liga nova gastaria 60
    requisicoes por execucao por semanas. Devolve (linhas, os antigos que
    faltam, quantos pela reserva, se o FotMob caiu).
    """
    linhas, antigos, buscados, pela_reserva, caiu = [], [], 0, 0, False
    for resultado in resultados:
        id_fotmob = ids.get(resultado["fixture_id"])
        if id_fotmob is None:
            continue
        resumo = fotmob.detalhes_em_cache(id_fotmob)
        recente = _recente(resultado, dias_recentes)
        if resumo is None and recente and buscados < buscar_ate and not caiu:
            try:
                resumo = fotmob.detalhes(id_fotmob)
                buscados += 1
            except fotmob.ErroDoFotmob as erro:
                log.warning(f"  [AVISO] detalhes do FotMob fora desta vez: {erro}")
                caiu = True
        if resumo and pela_reserva < FLASHSCORE_POR_EXECUCAO:
            try:
                pela_reserva += completar_com_flashscore(resultado, resumo, id_fotmob)
            except flashscore.ErroDoFlashscore as erro:
                log.warning(f"  [AVISO] Flashscore fora desta vez: {erro}")
                pela_reserva = FLASHSCORE_POR_EXECUCAO
        if resumo:
            linhas.append(fotmob.linha_de_mercado(resultado, resumo))
        elif not recente:
            antigos.append((resultado, id_fotmob))
    return linhas, antigos, pela_reserva, caiu


def _completar_o_historico(antigos, linhas, historico_ate):
    """
    O historico que falta, aos poucos: os mais novos primeiro. Liga em que o
    FotMob nao tem numero nenhum (so o placar) sai da fila depois de
    SEM_NUMEROS_BASTA jogos vazios - baixar o resto seria pagar requisicao
    por nada. A excecao sao as ligas com reserva no Flashscore (Eslovenia,
    Georgia... desde 30/09/2026): o resumo do FotMob vem assim mesmo, e os
    numeros entram pelo Flashscore nas execucoes seguintes
    (completar_com_flashscore). Acrescenta em `linhas`; devolve
    (completados, pulados).
    """
    antigos.sort(key=lambda par: str(par[0]["date"]), reverse=True)
    vistos: dict = {}
    com_numero: dict = {}
    for linha in linhas:
        _contar_numeros(linha, vistos, com_numero)
    completados = pulados = 0
    for resultado, id_fotmob in antigos:
        liga = resultado["league"]
        if (vistos.get(liga, 0) >= SEM_NUMEROS_BASTA and not com_numero.get(liga)
                and liga not in flashscore.RESERVA):
            pulados += 1
            continue
        if completados >= historico_ate:
            break
        try:
            resumo = fotmob.detalhes(id_fotmob)
        except fotmob.ErroDoFotmob as erro:
            log.warning(f"  [AVISO] histórico do FotMob fora desta vez: {erro}")
            break
        completados += 1
        linha = fotmob.linha_de_mercado(resultado, resumo)
        _contar_numeros(linha, vistos, com_numero)
        linhas.append(linha)
    return completados, pulados


def linhas_de_mercado_do_fotmob(resultados, buscar_ate=60, dias_recentes=30,
                                historico_ate=HISTORICO_POR_EXECUCAO):
    """
    Cartoes, escanteios e arbitro dos jogos de clube do FotMob, no formato
    das planilhas - para o modelo de escanteios e cartoes cobrir a Serie B.

    O historico vem do cache (ferramentas/baixar_detalhes_fotmob.py enche de
    uma vez); os jogos novos sao buscados aqui, ate `buscar_ate` por
    execucao - uma requisicao cada, e a rodada tem uns dez.
    """
    linhas, antigos, pela_reserva, caiu = _do_cache_e_recentes(
        resultados, _ids_no_fotmob(resultados), buscar_ate, dias_recentes)
    # Com o FotMob fora, nem tenta o historico nesta execucao.
    completados, pulados = _completar_o_historico(
        antigos, linhas, 0 if caiu else historico_ate)
    if antigos:
        log.info(f"  histórico do FotMob: {completados} jogos completados, "
              f"{len(antigos) - completados - pulados} ainda faltam"
              + (f" ({pulados} de ligas sem números, pulados)" if pulados else ""))
    if pela_reserva:
        log.info(f"  números de {pela_reserva} jogos pela reserva (Flashscore)")
    return linhas


def _estatisticas_curtas(resumo):
    """A pagina guardada cedo, sem os numeros que o FotMob publica depois."""
    numeros = resumo.get("estatisticas") or {}
    return len([n for n in numeros if n != "por_tempo"]) < opcoes.ESTATISTICAS_COMPLETAS


def detalhes_dos_encerrados(resultados, fixture_ids, buscar_ate=150):
    """
    fixture_id -> {lances, estatisticas, escalacao} dos jogos encerrados
    pedidos, para rever o jogo depois (banco.guardar_depois_do_jogo e o
    modal da tela). So os que tem pagina no FotMob: as ligas e selecoes de
    la e a Serie A, pelo par. Resumo antigo, sem lances, e buscado de novo,
    ate `buscar_ate` por execucao. Pagina com poucas estatisticas (baixada
    cedo) tambem: quem pede so manda os jogos dos ultimos dias.
    """
    pedidos = set(fixture_ids)
    id_la = {}
    for liga in LIGAS_COM_DETALHES_DO_FOTMOB + LIGAS_DAS_PLANILHAS_COM_DETALHES:
        daqui = [r for r in resultados
                 if r["league"] == liga and r["fixture_id"] in pedidos]
        if not daqui:
            continue
        try:
            id_la.update(pares_fotmob.ids_dos_jogos(daqui, liga))
        except fotmob.ErroDoFotmob as erro:
            log.warning(f"  [AVISO] sem par no FotMob para {liga} desta vez: {erro}")
    # O que o par por time nao achou: o irmao do jogo no FotMob, pela
    # identidade do jogo (banco/identidade.py), onde as fontes ja o ligaram.
    sem_par = [f for f in pedidos if f < fotmob.BASE_ID and f not in id_la]
    for fixture_id, irmao in banco.ids_do_mesmo_jogo(
            opcoes.BANCO, sem_par, identidade.FOTMOB).items():
        id_la[fixture_id] = int(irmao) - fotmob.BASE_ID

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
                      or any(not lance["jogador"] for lance in resumo["lances"])
                      or _estatisticas_curtas(resumo))
        if incompleto and buscados < buscar_ate:
            try:
                resumo = fotmob.detalhes(id_fotmob, refazer=True)
                buscados += 1
            except fotmob.ErroDoFotmob as erro:
                log.warning(f"  [AVISO] detalhes do FotMob fora desta vez: {erro}")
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
