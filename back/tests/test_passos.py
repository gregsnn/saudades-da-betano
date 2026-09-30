"""
Cada mercado como passo de bilhete (modelo/passos.py). Os casos vieram dos
testes da tela (painel/src/util/passos.test.ts).
"""

from modelo.passos import com_nomes, passos


def _com_nomes(lista, casa, fora):
    return [(com_nomes(p["linha"], casa, fora), p["mercado"]) for p in lista]


def test_parte_a_chave_composta_em_linha_e_mercado():
    lista = passos("under_4_5+draw_or_away+escanteios_under_10_5+cartoes_under_6_5")
    assert _com_nomes(lista, "Atlético", "Real Madrid") == [
        ("Menos de 4.5", "Total de gols"),
        ("Real Madrid ou empate", "Chance dupla"),
        ("Menos de 10.5", "Escanteios"),
        ("Menos de 6.5", "Cartões amarelos"),
    ]


def test_linha_de_um_time_leva_o_nome_e_a_contagem_sabe_de_quem_e():
    [p] = passos("escanteios_casa_over_4_5")
    assert com_nomes(p["linha"], "Criciúma", "Avaí") == "Criciúma: mais de 4.5"
    assert (p["familia"], p["quem"], p["conta"]) == ("escanteios", "casa", "escanteios")
    # "Mais de 4.5" bate no 5o escanteio; "menos de 6.5" cai no 7o cartao.
    assert (p["alvo"], p["mais"]) == (5, True)
    [menos] = passos("cartoes_under_6_5")
    assert (menos["alvo"], menos["mais"]) == (7, False)


def test_defesas_sao_de_um_goleiro_e_o_total_antigo_diz_que_e_dos_dois():
    [time] = passos("defesas_casa_over_2_5")
    assert (com_nomes(time["linha"], "Criciúma", "Avaí"), time["mercado"]) == (
        "Goleiro do Criciúma: mais de 2.5", "Defesas do goleiro")
    [total] = passos("defesas_over_7_5")
    assert (total["linha"], total["mercado"]) == (
        "Mais de 7.5", "Defesas dos dois goleiros")


def test_mercado_desconhecido_fica_com_a_chave():
    [p] = passos("mercado_novo")
    assert (p["linha"], p["mercado"]) == ("mercado_novo", "")
