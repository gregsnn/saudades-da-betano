"""
O ponto de entrada: roda tudo, na ordem certa, e conta o que aconteceu.

    .venv\\Scripts\\python.exe atualizar.py

Este arquivo nao calcula nada. Ele chama, na ordem, as pecas que calculam:

    coletar_tudo()          junta as fontes de jogos num formato so
    montar_os_times()       transforma placar em estatistica por time
    prever_os_jogos()       transforma estatistica em probabilidade
    dados_json.escrever()   os dados de cada aba do painel

Cada fase entrega o que a proxima precisa e nada mais. Se uma delas ficar
grande de novo, e sinal de que virou duas.

Produz:

    dados/*.json        os dados do painel, um arquivo por aba: o servidor
                        (servidor/app.py) entrega, a tela (web/) desenha

E guarda cada previsao em `historico.db`, que e o que permite, algumas
rodadas depois, responder se o modelo acerta - em vez de so afirmar que sim.
"""

import os
import sys
from datetime import UTC, date, datetime

import pandas as pd

from coleta.do_fotmob import (
    coletar_do_fotmob,
    coletar_selecoes_do_fotmob,
    completar_com_detalhes_do_fotmob,
    completar_escudos,
    detalhes_dos_encerrados,
    escalar_arbitros_da_football_data,
    gols_esperados_das_selecoes,
    linhas_de_mercado_do_fotmob,
    xg_do_fotmob,
)
from coleta.principais import coletar_da_api, coletar_das_planilhas_publicas
from fontes import fonte_football_data_org as api
from fontes import fonte_football_data_uk as planilhas_publicas
from fontes import fonte_fotmob as fotmob
from fontes import fonte_understat
from modelo import (
    ajustes_de_estilo,
    banco,
    bilhetes,
    bilhetes_automaticos,
    classificacao,
    escanteios_e_cartoes,
    recalibracao,
    regua,
    resultados_recentes,
    revisao,
    tabela_de_times,
)
from modelo import modelo_de_gols as previsao
from nucleo import nomes_de_times as nomes
from nucleo import opcoes
from saida import dados_json

# Sem isto o console do Windows (cp1252) imprime "S?rie" e pode quebrar.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


# --------------------------------------------------------------------------
# Coleta: tres fontes, um formato so (o detalhe de cada uma fica em coleta/)
# --------------------------------------------------------------------------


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

    # O xG do FotMob nas ligas que o Understat nao cobre (Brasileirao A e B,
    # Argentino, Colombiano, Eredivisie, Portugal, Championship, Belgica):
    # mesma mistura, mesmo peso - medido em ferramentas/backtest_xg_fotmob.py.
    try:
        partidas_do_fotmob = xg_do_fotmob(resultados)
    except Exception as erro:
        print()
        print(f"  (sem o xG do FotMob desta vez: {erro})")
        partidas_do_fotmob = []

    try:
        quadro, com_xg = tabela_de_times.misturar_xg_nos_jogos(
            quadro, list(partidas_da_understat) + partidas_do_fotmob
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
    Sem este aviso, uma liga inteira some do painel em silencio.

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


# Onde cada familia mora nas linhas das planilhas.
COLUNAS_DAS_CONTAGENS = escanteios_e_cartoes.COLUNAS


def contagens_dos_jogos(historico_das_planilhas):
    """
    fixture_id -> {"cartoes": (casa, fora), "escanteios": (casa, fora)} dos
    jogos com mercado de cartao ou escanteio esperando conferencia. O FotMob
    primeiro; o que faltar, das planilhas (as europeias), casado por liga,
    data e nomes.
    """
    pendentes = banco.jogos_com_extra_pendente(opcoes.BANCO)
    contagens = banco.contagens_do_fotmob(
        opcoes.BANCO, [p["fixture_id"] for p in pendentes]
    )
    achados = planilhas_publicas.casar_com_previsoes(pendentes, historico_das_planilhas)
    for fixture_id, linha in achados.items():
        linha = escanteios_e_cartoes.defesas_derivadas(linha)
        contagem = contagens.setdefault(fixture_id, {})
        for familia, (casa, fora) in COLUNAS_DAS_CONTAGENS.items():
            if familia in contagem:
                continue
            if linha.get(casa) is not None and linha.get(fora) is not None:
                contagem[familia] = (linha[casa], linha[fora])
    return contagens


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
            # As linhas de cartao e escanteio (do jogo e de cada time), para
            # o banco conferir e os bilhetes usarem.
            jogo.update(escanteios_e_cartoes.chances_dos_extras(achado))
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
    # Escanteios e cartoes ganham pouco da media do campeonato, mas o numero
    # esperado em si ja diz coisa que o placar nao diz. Antes de guardar os
    # mercados: as linhas de cartao vao para o banco e para os bilhetes.
    try:
        anexar_escanteios_e_cartoes(previsoes, historico_das_planilhas)
    except Exception as erro:
        print(f"  (sem escanteios/cartões desta vez: {erro})")
    banco.guardar_previsoes(opcoes.BANCO, previsoes)
    try:
        completar_escudos(previsoes)
    except Exception as erro:
        print(f"  (sem escudos extras desta vez: {erro})")
    # Todos os mercados, com qualquer chance - nao so o que vira entrada.
    banco.guardar_mercados(opcoes.BANCO, previsoes)
    # Desfalques e escalacao: o FotMob apaga depois do jogo.
    banco.guardar_antes_do_jogo(opcoes.BANCO, previsoes)

    # Jogos que ja terminaram e tinham previsao: e o que permite medir depois
    # se o modelo acerta, em vez de so afirmar que acerta.
    todos_os_resultados = list(resultados) + list(resultados_de_selecoes)
    completar_com_detalhes_do_fotmob(todos_os_resultados)
    conferidos = banco.conferir_previsoes(opcoes.BANCO, todos_os_resultados)
    mercados_conferidos = banco.conferir_mercados(opcoes.BANCO, todos_os_resultados)
    # Lances, estatisticas e escalacao de quem acabou: o modal da tela.
    banco.guardar_depois_do_jogo(opcoes.BANCO, detalhes_dos_encerrados(
        todos_os_resultados, banco.encerrados_sem_detalhe(opcoes.BANCO)
    ))
    # Os mercados de cartao e escanteio, com a contagem de cada jogo: do
    # FotMob (depois_do_jogo) e, nas europeias, das planilhas.
    try:
        banco.conferir_extras(
            opcoes.BANCO, contagens_dos_jogos(historico_das_planilhas)
        )
    except Exception as erro:
        print(f"  (sem conferir cartões e escanteios desta vez: {erro})")
    # Mercados conferidos ha mais de 60 dias viram somas (o banco para de
    # crescer); os dos jogos em bilhetes ficam.
    try:
        compactados = banco.compactar_mercados(
            opcoes.BANCO, bilhetes.jogos_em_bilhetes(opcoes.BANCO)
        )
        if compactados:
            print(f"  {compactados} mercados antigos compactados em somas")
    except Exception as erro:
        print(f"  (sem compactar mercados desta vez: {erro})")
    # Os bilhetes do dia, uma vez por dia depois das 6h (modelo.
    # bilhetes_automaticos). Falha aqui nao derruba a previsao.
    try:
        novos = bilhetes_automaticos.montar_se_for_a_hora(
            previsoes, opcoes.BANCO, datetime.now(UTC)
        )
        if novos:
            print("Bilhetes do dia:")
            print(bilhetes_automaticos.resumo_para_o_log(novos))
        # E o ao vivo, se houver jogo rolando agora (um por dia).
        ao_vivo = bilhetes_automaticos.montar_ao_vivo_se_der(
            fotmob.jogos_do_dia(
                datetime.now(UTC).date(), fotmob.ler_ligas_escolhidas(),
                fotmob.ler_competicoes_de_selecoes(),
            ),
            opcoes.BANCO, datetime.now(UTC),
        )
        if ao_vivo:
            print("Bilhete ao vivo:")
            print(bilhetes_automaticos.resumo_para_o_log([ao_vivo]))
    except Exception as erro:
        print(f"  (sem bilhetes automáticos desta vez: {erro})")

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
        "metricas": banco.acerto_do_modelo(
            opcoes.BANCO, referencia=banco.taxas_de_referencia(resultados)
        ),
        "acerto_das_entradas": banco.acerto_das_entradas(opcoes.BANCO),
        # As duas ultimas rodadas de cada campeonato: o contexto de quanto
        # tem saido de gol, que a aba dos proximos jogos nao mostra.
        "rodadas": resultados_recentes.montar(resultados, opcoes.BANCO),
        # O modelo errou ou deu azar: cada previsao conferida contra o que
        # ela mesma esperava, contando a variacao natural.
        "revisao": revisao.montar(conferidas, grupos={
            "Seleções (todas as competições)": {
                nome for _, nome in fotmob.ler_competicoes_de_selecoes()
            } | {"European Championship", "FIFA World Cup"},
        }),
        # O modelo contra o preco de fechamento, nos mesmos jogos.
        "regua": regua.medir(conferidas, historico_das_planilhas),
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
    if resultado["metricas"]:
        print("  Acerto acumulado (ganho: sobre chutar a taxa histórica)")
    for metrica in resultado["metricas"]:
        print(
            f"  {metrica['mercado']:<16} Brier {metrica['brier']:.3f} | "
            f"log loss {metrica['log_loss']:.3f} | "
            f"ganho {metrica['ganho']:+.1%} ({metrica['jogos']} jogos)"
        )
    print(f"  {len(resultado['previsoes'])} jogos previstos nesta execução.")
    print()
    print(f"Dados do painel em: {opcoes.PASTA_DADOS.resolve()}")
    print(f"Requisições usadas nesta execução: {api.ritmo.total}")


def _avisar_se_o_principal_e_o_github():
    """
    O pipeline principal roda no GitHub Actions. Rodado no PC, ele grava no
    banco local - que o baixar_do_github.bat substitui na busca seguinte. Nao
    e erro (serve para testar), mas precisa estar dito.
    """
    if os.getenv("GITHUB_ACTIONS"):
        return
    print(
        "[AVISO] Rodando no PC. O pipeline principal roda no GitHub, e o "
        "banco e os dados daqui não vão para o painel na nuvem."
    )
    print()


def main():
    _avisar_se_o_principal_e_o_github()
    api.exigir_chave()

    jogos_por_time, resultados, marcados, resultados_de_selecoes = coletar_tudo()
    times, quadro, partidas_da_understat = montar_os_times(
        jogos_por_time, resultados
    )

    # Ficha de cada arbitro, sempre contra a media do campeonato dele.
    arbitros = previsao.referee_stats(resultados)

    resultado = prever_os_jogos(
        times, quadro, resultados, marcados, arbitros, partidas_da_understat,
        resultados_de_selecoes,
    )

    dados_json.escrever(
        opcoes.PASTA_DADOS, resultado, opcoes.CHANCE_MINIMA_DA_ENTRADA
    )
    contar_o_que_aconteceu(resultado)


if __name__ == "__main__":
    main()
