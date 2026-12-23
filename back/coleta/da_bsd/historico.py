"""
O historico jogo a jogo: o intervalo, os escanteios, cartoes, chutes e
defesas de cada jogo (BSD, e o Flashscore para o que a BSD nao tem), aos
poucos por execucao, e o depois de cada jogo encerrado.
"""

import logging
from datetime import date, datetime

import banco
from fontes import fonte_bsd as bsd
from fontes import fonte_flashscore as flashscore
from fontes import identidade_do_jogo as identidade
from fontes import pares_bsd
from nucleo import opcoes

log = logging.getLogger(__name__)


def completar_com_detalhes_da_bsd(resultados):
    """
    O placar do intervalo (e o arbitro) dos jogos da BSD que ainda tem
    mercado esperando conferencia e vieram sem ele na lista da temporada: sem
    o intervalo, os mercados de 1o e 2o tempo nao se conferem.
    """
    pendentes = banco.fixtures_com_mercados_pendentes(opcoes.BANCO)
    completados = 0
    for linha in resultados:
        # O jogo na BSD: o proprio id, ou o da fonte que deu o placar a uma
        # previsao de outra (casos/identidade.py).
        # O id do Flashscore e texto: nao e jogo da BSD.
        origem = str(linha.get("id_de_origem") or linha["fixture_id"])
        if (not origem.isdigit() or int(origem) < bsd.BASE_ID
                or linha["fixture_id"] not in pendentes
                or linha.get("home_goals_ht") is not None):
            continue
        try:
            resumo = bsd.detalhes(int(origem) - bsd.BASE_ID)
        except bsd.ErroDaBsd as erro:
            log.warning(f"  [AVISO] detalhes da BSD fora desta vez: {erro}")
            break
        if resumo.get("intervalo"):
            linha["home_goals_ht"], linha["away_goals_ht"] = resumo["intervalo"]
            completados += 1
        if resumo.get("arbitro") and not linha.get("referee"):
            linha["referee"] = resumo["arbitro"]
    if completados:
        log.info(f"  placar do intervalo de {completados} jogos da BSD")


# Ligas da football-data.org cujos cartoes, escanteios e arbitro vem do
# BSD, pelo par de cada jogo: as europeias ja tem isso nas planilhas; o
# Brasileirao nao tem em lugar nenhum de graca.
LIGAS_COM_DETALHES_DA_BSD = ("Campeonato Brasileiro Série A",)

# As ligas cujos numeros do jogo (chutes, escanteios, cartoes, defesas,
# faltas) vem das planilhas da football-data.co.uk. Elas pararam de atualizar
# a temporada 2026/27 em 20/09/2026 e 62 bilhetes de 9 e 10/10 ficaram abertos
# esperando numero. Daqui a BSD so confere os mercados (depois_do_jogo ->
# contagens_da_bsd): NAO entram em linhas_de_mercado_da_bsd, senao a
# media de cartoes e escanteios contaria o jogo duas vezes quando a planilha
# voltar.
LIGAS_DAS_PLANILHAS_COM_DETALHES = tuple(
    liga for liga in pares_bsd.LIGAS
    if liga not in LIGAS_COM_DETALHES_DA_BSD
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


def completar_com_flashscore(resultado, resumo, id_bsd):
    """
    O resumo da BSD sem numeros: posse,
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
    bsd.guardar_resumo(id_bsd, resumo)
    return True


# O historico de uma liga nova: tantos jogos antigos por execucao, do mais novo
# para o mais velho, um pedido cada. Com o pipeline de 2 em 2 horas sao 3.000
# por dia, menos da metade da cota da BSD; nada depois que o cache enche.
HISTORICO_POR_EXECUCAO = 250
# O historico so anda enquanto sobrar isto da cota do dia: o resto e da rodada
# nova e do ao vivo.
COTA_GUARDADA = 3000
# Jogos sem numero nenhum (escanteio, chute, cartao) que bastam para dizer
# que a BSD nao tem os numeros daquela liga.
SEM_NUMEROS_BASTA = 8


def _contar_numeros(linha, vistos, com_numero):
    """Conta, por liga, os jogos vistos e os que tem algum numero."""
    liga = linha["liga"]
    vistos[liga] = vistos.get(liga, 0) + 1
    amarelos = (linha.get("amarelos_casa") or 0) + (linha.get("amarelos_fora") or 0)
    if (linha.get("escanteios_casa") is not None
            or linha.get("chutes_gol_casa") is not None or amarelos > 0):
        com_numero[liga] = com_numero.get(liga, 0) + 1


def _ids_na_bsd(resultados):
    """fixture_id -> id do jogo na BSD, dos jogos que a BSD tem."""
    ids = {r["fixture_id"]: r["fixture_id"] - bsd.BASE_ID
           for r in resultados if r["fixture_id"] >= bsd.BASE_ID}
    # Jogo da football-data.org de liga com detalhe na BSD: o id dele la.
    for liga in LIGAS_COM_DETALHES_DA_BSD:
        try:
            ids.update(pares_bsd.ids_dos_jogos(
                [r for r in resultados if r["league"] == liga], liga
            ))
        except bsd.ErroDaBsd as erro:
            log.warning(f"  [AVISO] sem par na BSD para {liga} desta vez: {erro}")
    return ids


def _recente(resultado, dias):
    data = datetime.fromisoformat(str(resultado["date"]).replace("Z", "+00:00")).date()
    return (date.today() - data).days <= dias


def _do_cache_e_recentes(resultados, ids, buscar_ate, dias_recentes):
    """
    A primeira passada: o que ja esta no cache, e os jogos recentes (a rodada
    nova) pela rede, ate `buscar_ate`. Devolve (linhas, os antigos que
    faltam, quantos pela reserva, se a BSD caiu).
    """
    linhas, antigos, buscados, pela_reserva, caiu = [], [], 0, 0, False
    for resultado in resultados:
        id_bsd = ids.get(resultado["fixture_id"])
        if id_bsd is None:
            continue
        resumo = bsd.detalhes_em_cache(id_bsd)
        recente = _recente(resultado, dias_recentes)
        if resumo is None and recente and buscados < buscar_ate and not caiu:
            try:
                resumo = bsd.numeros(id_bsd)
                buscados += 1
            except bsd.ErroDaBsd as erro:
                log.warning(f"  [AVISO] detalhes da BSD fora desta vez: {erro}")
                caiu = True
        if resumo and pela_reserva < FLASHSCORE_POR_EXECUCAO:
            try:
                pela_reserva += completar_com_flashscore(resultado, resumo, id_bsd)
            except flashscore.ErroDoFlashscore as erro:
                log.warning(f"  [AVISO] Flashscore fora desta vez: {erro}")
                pela_reserva = FLASHSCORE_POR_EXECUCAO
        if resumo:
            linhas.append(bsd.linha_de_mercado(resultado, resumo))
        elif not recente:
            antigos.append((resultado, id_bsd))
    return linhas, antigos, pela_reserva, caiu


def _completar_o_historico(antigos, linhas, historico_ate):
    """
    O historico que falta, aos poucos: os mais novos primeiro. Liga em que o
    BSD nao tem numero nenhum (so o placar) sai da fila depois de
    SEM_NUMEROS_BASTA jogos vazios - baixar o resto seria pagar requisicao
    por nada. A excecao sao as ligas com reserva no Flashscore (Eslovenia,
    Georgia... desde 30/09/2026): o resumo da BSD vem assim mesmo, e os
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
    for resultado, id_bsd in antigos:
        liga = resultado["league"]
        if (vistos.get(liga, 0) >= SEM_NUMEROS_BASTA and not com_numero.get(liga)
                and liga not in flashscore.RESERVA):
            pulados += 1
            continue
        if completados >= historico_ate or not bsd.cabem(COTA_GUARDADA):
            break
        try:
            resumo = bsd.numeros(id_bsd)
        except bsd.ErroDaBsd as erro:
            log.warning(f"  [AVISO] histórico da BSD fora desta vez: {erro}")
            break
        completados += 1
        linha = bsd.linha_de_mercado(resultado, resumo)
        _contar_numeros(linha, vistos, com_numero)
        linhas.append(linha)
    return completados, pulados


def linhas_de_mercado_da_bsd(resultados, buscar_ate=60, dias_recentes=30,
                                historico_ate=HISTORICO_POR_EXECUCAO):
    """
    Cartoes, escanteios e arbitro dos jogos de clube da BSD, no formato
    das planilhas - para o modelo de escanteios e cartoes cobrir as
    copas e o Brasileirao.

    O historico vem do cache (ferramentas/baixar_detalhes_bsd.py enche de
    uma vez); os jogos novos sao buscados aqui, ate `buscar_ate` por
    execucao - uma requisicao cada, e a rodada tem uns dez.
    """
    linhas, antigos, pela_reserva, caiu = _do_cache_e_recentes(
        resultados, _ids_na_bsd(resultados), buscar_ate, dias_recentes)
    # Com a BSD fora, nem tenta o historico nesta execucao.
    completados, pulados = _completar_o_historico(
        antigos, linhas, 0 if caiu else historico_ate)
    if antigos:
        log.info(f"  histórico da BSD: {completados} jogos completados, "
              f"{len(antigos) - completados - pulados} ainda faltam"
              + (f" ({pulados} de ligas sem números, pulados)" if pulados else ""))
    if pela_reserva:
        log.info(f"  números de {pela_reserva} jogos pela reserva (Flashscore)")
    return linhas


def _estatisticas_curtas(resumo):
    """A pagina guardada cedo, sem os numeros que a BSD publica depois."""
    numeros = resumo.get("estatisticas") or {}
    return len([n for n in numeros if n != "por_tempo"]) < opcoes.ESTATISTICAS_COMPLETAS


def detalhes_dos_encerrados(resultados, fixture_ids, buscar_ate=150):
    """
    fixture_id -> {lances, estatisticas, escalacao} dos jogos encerrados
    pedidos, para rever o jogo depois (banco.guardar_depois_do_jogo e o
    modal da tela). So os que tem pagina na BSD: as ligas e selecoes de
    la e a Serie A, pelo par. Resumo antigo, sem lances, e buscado de novo,
    ate `buscar_ate` por execucao. Pagina com poucas estatisticas (baixada
    cedo) tambem: quem pede so manda os jogos dos ultimos dias.
    """
    pedidos = set(fixture_ids)
    id_la = {}
    for liga in LIGAS_COM_DETALHES_DA_BSD + LIGAS_DAS_PLANILHAS_COM_DETALHES:
        daqui = [r for r in resultados
                 if r["league"] == liga and r["fixture_id"] in pedidos]
        if not daqui:
            continue
        try:
            id_la.update(pares_bsd.ids_dos_jogos(daqui, liga))
        except bsd.ErroDaBsd as erro:
            log.warning(f"  [AVISO] sem par na BSD para {liga} desta vez: {erro}")
    # O que o par por time nao achou: o irmao do jogo na BSD, pela
    # identidade do jogo (banco/identidade.py), onde as fontes ja o ligaram.
    sem_par = [f for f in pedidos if f < bsd.BASE_ID and f not in id_la]
    for fixture_id, irmao in banco.ids_do_mesmo_jogo(
            opcoes.BANCO, sem_par, identidade.BSD).items():
        id_la[fixture_id] = int(irmao) - bsd.BASE_ID

    saida, buscados = {}, 0
    for fixture_id in pedidos:
        if fixture_id >= bsd.BASE_ID:
            id_bsd = fixture_id - bsd.BASE_ID
        elif fixture_id in id_la:
            id_bsd = id_la[fixture_id]
        else:
            continue
        resumo = bsd.detalhes_em_cache(id_bsd)
        # Sem lances (guardado so com os numeros) ou com lance sem nome (que a
        # BSD as vezes preenche depois): busca de novo.
        incompleto = (resumo is None or "lances" not in resumo
                      or resumo.get("versao", 1) < bsd.VERSAO_DO_RESUMO
                      or any(not lance["jogador"] for lance in resumo["lances"])
                      or _estatisticas_curtas(resumo))
        if incompleto and buscados < buscar_ate:
            try:
                resumo = bsd.detalhes(id_bsd, refazer=True)
                buscados += 1
            except bsd.ErroDaBsd as erro:
                log.warning(f"  [AVISO] detalhes da BSD fora desta vez: {erro}")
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
