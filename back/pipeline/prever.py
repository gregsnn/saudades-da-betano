"""
De estatistica para probabilidade, e da probabilidade para a tela: prever,
guardar, conferir o que terminou, montar os bilhetes e recalibrar.
"""

import logging
from datetime import UTC, datetime

import banco
from casos import bilhetes as bilhetes_guardados
from casos import bilhetes_automaticos as casos_automaticos
from casos import identidade as identidade_do_jogo
from casos import recalibracao as ajuste_guardado
from casos import resultados_recentes
from coleta.da_bsd import (
    completar_com_detalhes_da_bsd,
    completar_escudos,
    detalhe_ao_vivo,
    detalhes_dos_encerrados,
    gols_esperados_das_selecoes,
    linhas_de_mercado_da_bsd,
    odds_dos_jogos,
    partidas_ao_vivo,
)
from coleta.do_flashscore import observacoes_de_reserva as placares_do_flashscore
from fontes import fonte_bsd as bsd
from fontes import fonte_football_data_org as fonte_da_api
from fontes import fonte_football_data_uk as planilhas_publicas
from fontes.fonte_bsd import temporadas as temporadas_da_bsd
from modelo import (
    bilhetes_automaticos,
    recalibracao,
    regua,
    revisao,
)
from modelo import modelo_de_gols as previsao
from nucleo import opcoes
from nucleo.foco import em_foco
from pipeline.extras import (
    anexar_classificacao,
    anexar_escanteios_e_cartoes,
    construir_ajustes_de_estilo,
    contagens_dos_jogos,
)

log = logging.getLogger(__name__)


def _medias_das_ligas(resultados):
    """A media real de cada liga: e contra ela que a chance do jogo informa."""
    medias = previsao.league_baselines(resultados)
    for liga, valores in previsao.combined_baselines(resultados).items():
        medias.setdefault(liga, {}).update(valores)
    return medias


def _historico_de_estatisticas(resultados):
    """
    Chutes, escanteios e cartoes jogo a jogo: das planilhas europeias e do
    BSD (Brasileirao e copas), no mesmo formato. Buscado uma vez so:
    alimenta o ajuste de chutes a gol (antes da previsao) e escanteios e
    cartoes (depois). Falhar aqui nao derruba o pipeline - os extras sao
    bonus, a previsao de gol e o produto.
    """
    try:
        historico = planilhas_publicas.carregar()
    except Exception as erro:
        log.warning(f"  (sem chutes a gol nem escanteios/cartões desta vez: {erro})")
        historico = []
    try:
        historico = list(historico) + linhas_de_mercado_da_bsd(resultados)
    except Exception as erro:
        log.warning(f"  (sem escanteios/cartões da BSD desta vez: {erro})")
    return historico


def _completar_e_guardar(previsoes, historico_das_planilhas):
    """
    Escanteios e cartoes e os escudos entram antes de gravar (as linhas de
    cartao vao para o banco e para os bilhetes; o escudo fica na previsao,
    e os bilhetes o mostram mesmo depois que o jogo sai dos proximos). Depois
    o banco: a previsao, todos os mercados (com qualquer chance) e o antes do
    jogo (desfalques e escalacao, como se sabia antes).
    """
    try:
        anexar_escanteios_e_cartoes(previsoes, historico_das_planilhas)
    except Exception as erro:
        log.warning(f"  (sem escanteios/cartões desta vez: {erro})")
    try:
        completar_escudos(previsoes)
    except Exception as erro:
        log.warning(f"  (sem escudos extras desta vez: {erro})")
    banco.guardar_previsoes(opcoes.BANCO, previsoes)
    banco.guardar_mercados(opcoes.BANCO, previsoes)
    banco.guardar_antes_do_jogo(opcoes.BANCO, previsoes)


def _media_das_odds(proximos):
    """
    {fixture_id: a media das odds das casas}: a previsao principal de quem tem
    (modelo/mercado.py). Guarda a leitura e le do banco: sem a BSD agora, vale a
    ultima. Falhar aqui deixa todo mundo no calculo do app.
    """
    jogos = [{"fixture_id": m["id"], "utc_date": m["utcDate"],
              "league": (m.get("competition") or {}).get("name") or "",
              "home": m["homeTeam"]["name"], "away": m["awayTeam"]["name"]}
             for m in proximos]
    try:
        lidos = banco.guardar_odds(opcoes.BANCO, jogos, *odds_dos_jogos(jogos))
        log.info(f"  média das odds: {lidos} jogos lidos agora")
    except Exception as erro:
        log.warning(f"  (sem odds novas desta vez, valem as guardadas: {erro})")
    try:
        return banco.odds_dos_proximos(opcoes.BANCO)
    except Exception as erro:
        log.warning(f"  (sem a média das odds desta vez: {erro})")
        return {}


def _por_jogo(resultados):
    """
    Os resultados olhando o jogo e nao o id da fonte (casos/identidade.py): a
    previsao aberta ganha o placar de quem tem precedencia, venha de onde
    vier, e o Flashscore entra por ultimo, so onde ninguem mais tem. Falhar
    aqui nao derruba a conferencia: segue como antes, pelo id.
    """
    try:
        return identidade_do_jogo.unificar(
            opcoes.BANCO, resultados, reserva=placares_do_flashscore)[0]
    except Exception as erro:
        log.warning(f"  (sem juntar o mesmo jogo das fontes desta vez: {erro})")
        return resultados


def _conferir_o_que_terminou(todos_os_resultados, historico_das_planilhas):
    """
    Os jogos que ja terminaram e tinham previsao: e o que permite medir se o
    modelo acerta, em vez de so afirmar. Previsao, mercados, o depois do
    jogo (lances, estatisticas, escalacao - o modal da tela) e os mercados
    de cartao e escanteio (BSD e, nas europeias, as planilhas). Devolve
    (previsoes conferidas, mercados conferidos).
    """
    todos_os_resultados = _por_jogo(todos_os_resultados)
    completar_com_detalhes_da_bsd(todos_os_resultados)
    conferidos = banco.conferir_previsoes(opcoes.BANCO, todos_os_resultados)
    mercados_conferidos = banco.conferir_mercados(opcoes.BANCO, todos_os_resultados)
    # Desde 11/10/2026 inclui as ligas das planilhas (chutes, defesas e cartoes
    # dos jogos que a planilha parada nao trouxe): falhar aqui nao derruba a
    # conferencia do resto.
    try:
        banco.guardar_depois_do_jogo(opcoes.BANCO, detalhes_dos_encerrados(
            todos_os_resultados,
            banco.encerrados_sem_detalhe(opcoes.BANCO, bsd.VERSAO_DO_RESUMO),
        ))
    except Exception as erro:
        log.warning(f"  (sem o depois do jogo desta vez: {erro})")
    try:
        banco.conferir_extras(
            opcoes.BANCO, contagens_dos_jogos(historico_das_planilhas)
        )
    except Exception as erro:
        log.warning(f"  (sem conferir cartões e escanteios desta vez: {erro})")
    return conferidos, mercados_conferidos


def _remover_previsoes_orfas():
    """
    O jogo que a fonte deixou de listar (banco.orfas) sai do banco: ficava
    para sempre como "sem placar". Falhar aqui nao derruba nada. Com alguma
    fonte servida de copia antiga nao se apaga nada: o jogo pode so estar sem
    noticia.
    """
    if fonte_da_api.copias_antigas or temporadas_da_bsd.copias_antigas:
        return
    try:
        for orfa in banco.remover_previsoes_orfas(opcoes.BANCO):
            log.info(f"  previsão órfã removida: {orfa['league']}, {orfa['home']} x "
                     f"{orfa['away']} ({str(orfa['utc_date'])[:10]}, "
                     f"id {orfa['fixture_id']})")
    except Exception as erro:
        log.warning(f"  (sem remover previsões órfãs desta vez: {erro})")


def _compactar_o_banco():
    """
    Mercados conferidos ha mais de 60 dias viram somas (o banco para de
    crescer; os dos jogos em bilhetes ficam), e o espaco vazio volta ao
    arquivo.
    """
    try:
        compactados = banco.compactar_mercados(
            opcoes.BANCO, bilhetes_guardados.jogos_em_bilhetes(opcoes.BANCO)
        )
        if compactados:
            log.info(f"  {compactados} mercados antigos compactados em somas")
        if banco.enxugar_arquivo(opcoes.BANCO):
            log.info("  banco enxugado (espaço vazio devolvido ao arquivo)")
    except Exception as erro:
        log.warning(f"  (sem compactar mercados desta vez: {erro})")


def _montar_os_bilhetes(previsoes):
    """
    Os bilhetes do dia, uma vez por dia depois das 6h, e os ao vivo dos
    jogos rolando agora (modelo.bilhetes_automaticos). Falha aqui nao
    derruba a previsao.
    """
    try:
        novos = casos_automaticos.montar_se_for_a_hora(
            previsoes, opcoes.BANCO, datetime.now(UTC)
        )
        if novos:
            log.info("Bilhetes do dia:")
            log.info(bilhetes_automaticos.resumo_para_o_log(novos))
    except Exception as erro:
        log.warning(f"  (sem os bilhetes do dia desta vez: {erro})")
    # Separado: ate 01/10/2026 um erro nos do dia levava junto os ao vivo.
    try:
        agora = datetime.now(UTC)
        ao_vivos = casos_automaticos.montar_ao_vivo_se_der(
            partidas_ao_vivo(agora, opcoes.BANCO), opcoes.BANCO, agora,
            detalhar=detalhe_ao_vivo,
        )
        if ao_vivos:
            log.info("Bilhetes ao vivo:")
            log.info(bilhetes_automaticos.resumo_para_o_log(ao_vivos))
    except Exception as erro:
        log.warning(f"  (sem bilhetes ao vivo desta vez: {erro})")


def _recalibrar(ajuste_de_calibracao):
    """
    Com as conferencias em dia, a calibracao da versao atual e remedida. Se
    algum mercado pedir, o ajuste novo vale a partir da proxima execucao -
    as previsoes desta ja sairam com o ajuste antigo. Devolve (previsoes
    conferidas, medicao, ajuste novo ou None).
    """
    conferidas = banco.previsoes_conferidas(opcoes.BANCO)
    medicao = recalibracao.medir(
        conferidas,
        recalibracao.versao(previsao.MODEL_VERSION, ajuste_de_calibracao),
    )
    novo_ajuste = recalibracao.aplicar_medicao(
        medicao, ajuste_de_calibracao, previsao.CALIBRACAO,
        datetime.now(opcoes.BRASILIA).date(),
    )
    if novo_ajuste:
        ajuste_guardado.gravar_ajuste(opcoes.ARQUIVO_CALIBRACAO, novo_ajuste)
    return conferidas, medicao, novo_ajuste


def prever_os_jogos(times, quadro, resultados, marcados, arbitros,
                    partidas_da_understat, resultados_so_para_conferir=()):
    """
    De estatistica para probabilidade, e da probabilidade para a tela.

    `quadro` (uma linha por time por jogo) alimenta a forca por maxima
    verossimilhanca, que corrige por forca do adversario onde a amostra da
    liga sustentar - ver nucleo.forca_mle. Devolve tudo que o painel
    precisa desenhar, ja com o banco atualizado.
    """
    proximos = sorted(marcados, key=lambda p: p["utcDate"])
    historico_das_planilhas = _historico_de_estatisticas(resultados)
    # A calibracao que esta valendo: a do backtest, mais o que a
    # recalibracao automatica ja ajustou (modelo.recalibracao).
    ajuste_de_calibracao = ajuste_guardado.ler_ajuste(opcoes.ARQUIVO_CALIBRACAO)

    previsoes, ignorados = previsao.montar_previsoes(
        times, proximos, _medias_das_ligas(resultados), arbitros,
        ajustes_de_estilo=construir_ajustes_de_estilo(
            times, historico_das_planilhas, partidas_da_understat),
        games=quadro,
        ajuste_de_calibracao=ajuste_de_calibracao,
        lambdas_externos=gols_esperados_das_selecoes(proximos),
        odds=_media_das_odds(proximos),
    )
    _completar_e_guardar(previsoes, historico_das_planilhas)
    conferidos, mercados_conferidos = _conferir_o_que_terminou(
        list(resultados) + list(resultados_so_para_conferir), historico_das_planilhas)
    _remover_previsoes_orfas()
    _compactar_o_banco()
    _montar_os_bilhetes(previsoes)
    conferidas, medicao, novo_ajuste = _recalibrar(ajuste_de_calibracao)

    # Colocacao e forma recente: contexto, nao calculo - vem do mesmo
    # `resultados` que o resto do pipeline ja tem, sem requisicao nova.
    try:
        anexar_classificacao(previsoes, resultados)
    except Exception as erro:
        log.warning(f"  (sem colocação/forma desta vez: {erro})")

    referencia = banco.taxas_de_referencia(resultados)
    return {
        "previsoes": previsoes,
        "ignorados": ignorados,
        "conferidos": conferidos,
        "mercados_conferidos": mercados_conferidos,
        # Todos os mercados de todas as previsoes, em todas as faixas.
        "acerto_dos_mercados": banco.acerto_dos_mercados(opcoes.BANCO),
        "calibracao": banco.calibracao_medida(opcoes.BANCO),
        "metricas": banco.acerto_do_modelo(opcoes.BANCO, referencia=referencia),
        # As duas previsoes nunca na mesma conta: a das odds e a do app.
        "metricas_por_origem": {
            "odds": banco.acerto_do_modelo(opcoes.BANCO, True, referencia),
            "app": banco.acerto_do_modelo(opcoes.BANCO, False, referencia),
        },
        # As duas ultimas rodadas de cada campeonato: o contexto de quanto
        # tem saido de gol, que a aba dos proximos jogos nao mostra.
        "rodadas": resultados_recentes.montar(
            [r for r in resultados if em_foco(r["league"])], opcoes.BANCO),
        # O modelo errou ou deu azar: cada previsao conferida contra o que
        # ela mesma esperava, contando a variacao natural.
        "revisao": revisao.montar(conferidas, grupos={
            "Seleções (todas as competições)": {
                nome for _, nome in bsd.ler_competicoes_de_selecoes()
            } | {"European Championship", "FIFA World Cup"},
        }),
        # O modelo contra o preco de fechamento, nos mesmos jogos.
        "regua": regua.medir(conferidas, planilhas_publicas.fechamento_das_conferidas(
            conferidas, historico_das_planilhas)),
        "recalibracao": {
            "medicao": medicao,
            "ajuste": ajuste_de_calibracao,
            "novo": novo_ajuste,
        },
    }
