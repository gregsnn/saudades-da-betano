"""
O que se junta a previsao na hora: a colocacao e a forma recente, os
escanteios e cartoes esperados, e os ajustes de estilo (chute a gol, deep
completions).
"""

import logging

import banco
from fontes import fonte_football_data_uk as planilhas_publicas
from fontes import identidade_do_jogo as identidade
from modelo import (
    ajustes_de_estilo,
    classificacao,
    escanteios_e_cartoes,
)
from nucleo import nomes_de_times as nomes
from nucleo import opcoes

log = logging.getLogger(__name__)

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
        log.info(f"  colocação e forma em {com_dado} de {len(previsoes)} jogos")
    return previsoes


# Onde cada familia mora nas linhas das planilhas.
COLUNAS_DAS_CONTAGENS = escanteios_e_cartoes.COLUNAS


def contagens_dos_jogos(historico_das_planilhas):
    """
    fixture_id -> {"cartoes": (casa, fora), "escanteios": (casa, fora)} dos
    jogos com mercado de cartao ou escanteio esperando conferencia. Quem vale
    em cada numero e a precedencia das estatisticas (fontes.
    identidade_do_jogo): o FotMob (que ja traz o que o Flashscore completou),
    e o que faltar, das planilhas (as europeias), casado por liga, data e
    nomes.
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
            da_planilha = ((linha[casa], linha[fora])
                           if linha.get(casa) is not None
                           and linha.get(fora) is not None else None)
            escolhida = identidade.por_precedencia({
                identidade.FOTMOB: contagem.get(familia),
                identidade.PLANILHA: da_planilha,
            })
            if escolhida:
                contagem[familia] = escolhida[1]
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
    times_por_liga: dict = {}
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
        log.info(
            f"  escanteios e cartões estimados em {com_numero} de "
            f"{len(previsoes)} jogos"
        )
    return previsoes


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
        log.warning(f"  (sem ajuste de profundidade desta vez: {erro})")

    return ajustes
