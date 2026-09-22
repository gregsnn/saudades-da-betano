"""
Casar o nome do time entre duas fontes.

Sem teste nenhum ate agora, apesar de ser o tipo de codigo que mais quebra
em silencio neste projeto: um nome que nao casa nao da erro, so faz o jogo
sumir da tela sem aviso (sem escanteios, sem cartoes, sem xG, sem odd) - e
ninguem percebe ate reparar que faltou.
"""

from nucleo import nomes_de_times as nomes


def test_limpar_tira_acento_caixa_e_pontuacao():
    assert nomes.limpar("São Paulo") == "sao paulo"
    assert nomes.limpar("N'Gladbach") == "ngladbach"
    assert nomes.limpar("St. Etienne") == "st etienne"


def test_limpar_tira_sufixo_que_so_um_lado_usa():
    # "FC" so aparece do lado da football-data.org; sem tirar, "Schalke 04"
    # (fonte co.uk) nunca bateria com "FC Schalke 04" (fonte org).
    assert nomes.limpar("Manchester United FC") == "manchester united"
    assert nomes.limpar("RC Celta de Vigo") == "celta vigo"


def test_limpar_de_nome_vazio_nao_quebra():
    assert nomes.limpar(None) == ""
    assert nomes.limpar("") == ""
    assert nomes.limpar("FC") == ""  # sobra so o sufixo


def test_casar_por_nome_limpo_identico():
    indice = nomes.montar_indice(["Liverpool FC", "Arsenal FC"])
    assert nomes.casar("Liverpool", indice) == "Liverpool FC"


def test_casar_por_contencao():
    # "dortmund" esta contido em "borussia dortmund" - e o caso mais comum
    # de nome curto de um lado, nome oficial completo do outro.
    indice = nomes.montar_indice(["Borussia Dortmund"])
    assert nomes.casar("Dortmund", indice) == "Borussia Dortmund"


def test_casar_contencao_ambigua_cai_para_a_proxima_camada():
    """
    "Madrid" esta contido nos dois nomes - a camada de contencao sozinha
    nao decide, e por isso nao decide nada ainda: ela so responde quando
    ha UM contido, e aqui ha dois. O caso nao vira None, cai para a
    semelhanca de texto, que desempata pelo mais parecido de verdade
    ("Real Madrid" e mais perto de "Madrid" do que "Atletico Madrid").
    """
    indice = nomes.montar_indice(["Real Madrid CF", "Atletico Madrid"])
    assert nomes.casar("Madrid", indice) == "Real Madrid CF"


def test_casar_ambiguo_em_toda_camada_fica_sem_resposta():
    # "AA" contido nos dois, todas as palavras presentes nos dois, e a
    # semelhanca de texto empatada nos dois (mesmo tamanho, mesma
    # estrutura) - nenhuma camada decide, e a resposta certa e None, nao
    # um palpite.
    indice = nomes.montar_indice(["AA BB", "AA CC"])
    assert nomes.casar("AA", indice) is None


def test_casar_por_todas_as_palavras_presentes():
    indice = nomes.montar_indice(["Sporting Clube de Portugal"])
    assert nomes.casar("Sporting Portugal", indice) == "Sporting Clube de Portugal"


def test_casar_por_semelhanca_de_texto():
    # Erro de digitacao pequeno, sem contencao nem palavras em comum o
    # bastante - so a semelhanca de texto resolve.
    indice = nomes.montar_indice(["Tottenham Hotspur"])
    assert nomes.casar("Totenham Hotspur", indice) == "Tottenham Hotspur"


def test_casar_semelhanca_com_corte_baixo_fica_de_fora():
    indice = nomes.montar_indice(["Manchester City"])
    assert nomes.casar("Leeds United", indice) is None


def test_casar_usa_a_tabela_manual_primeiro():
    # "Man City" nao contem nem e contido em "Manchester City FC" pelas
    # regras automaticas na forma como o texto e limpo - por isso esta na
    # tabela manual, e a tabela tem que vencer antes de tentar as outras.
    indice = nomes.montar_indice(["Manchester City FC"])
    assert nomes.casar("Man City", indice) == "Manchester City FC"


def test_casar_time_que_nao_existe_na_outra_fonte():
    """
    Nao casar e a resposta certa quando o time simplesmente nao esta la -
    rebaixado, ou temporada que nao foi coletada dos dois lados. Nao e erro
    de nome, e ausencia real.
    """
    indice = nomes.montar_indice(["Palmeiras", "Corinthians"])
    assert nomes.casar("Nautico", indice) is None


def test_mapear_separa_o_que_casou_do_que_ficou_orfao():
    mapa, orfaos = nomes.mapear(
        ["Man City", "Liverpool", "Time Que Nao Existe"],
        ["Manchester City FC", "Liverpool FC", "Arsenal FC"],
    )
    assert mapa == {"Man City": "Manchester City FC", "Liverpool": "Liverpool FC"}
    assert orfaos == ["Time Que Nao Existe"]


def test_mapear_lista_vazia_nao_quebra():
    mapa, orfaos = nomes.mapear([], ["Arsenal FC"])
    assert mapa == {}
    assert orfaos == []


def test_casamento_e_por_competicao_um_indice_de_cada_vez():
    """
    A funcao em si nao filtra por competicao - quem chama e que monta um
    indice por liga antes de casar (fica em quem tem o contexto da liga,
    nao aqui). O teste que importa e que dois indices diferentes para o
    mesmo nome de origem podem dar respostas diferentes, sem vazamento
    entre eles.
    """
    indice_a = nomes.montar_indice(["Real Madrid CF"])
    indice_b = nomes.montar_indice(["Racing Madrid"])
    assert nomes.casar("Madrid", indice_a) == "Real Madrid CF"
    assert nomes.casar("Madrid", indice_b) == "Racing Madrid"
