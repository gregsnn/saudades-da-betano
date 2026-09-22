"""
Colocacao na tabela e forma recente.

O que mais importa testar: a colocacao usa so a temporada mais recente
(senao um time que caiu de divisao carregaria pontos de outra competicao
inteira), e a forma nao corta na fronteira de temporada (um time com 2
jogos na temporada nova tem que mostrar os 3 do fim da passada tambem).
"""
from datetime import date

from modelo import classificacao


def _jogo(liga, dia, casa, fora, gc, gf, temporada=2026):
    return {
        "league": liga, "season": temporada,
        "date": dia.isoformat() if isinstance(dia, date) else dia,
        "home": casa, "away": fora,
        "home_goals": gc, "away_goals": gf,
    }


def test_sem_resultado_devolve_vazio():
    assert classificacao.montar([]) == {}


def test_jogo_sem_placar_nao_conta():
    tabela = classificacao.montar([
        _jogo("Liga", date(2026, 9, 1), "A", "B", None, None)
    ])
    assert tabela == {}


def test_vitoria_da_tres_pontos_e_derrota_da_zero():
    resultados = [_jogo("Liga", date(2026, 9, 1), "A", "B", 2, 0)]
    tabela = classificacao.montar(resultados)
    assert tabela[("Liga", "A")]["pontos"] == 3
    assert tabela[("Liga", "A")]["vitorias"] == 1
    assert tabela[("Liga", "B")]["pontos"] == 0
    assert tabela[("Liga", "B")]["derrotas"] == 1


def test_empate_da_um_ponto_para_cada_lado():
    resultados = [_jogo("Liga", date(2026, 9, 1), "A", "B", 1, 1)]
    tabela = classificacao.montar(resultados)
    assert tabela[("Liga", "A")]["pontos"] == 1
    assert tabela[("Liga", "B")]["pontos"] == 1
    assert tabela[("Liga", "A")]["empates"] == 1


def test_colocacao_ordena_por_pontos():
    resultados = [
        _jogo("Liga", date(2026, 9, 1), "A", "B", 3, 0),  # A: 3 pts
        _jogo("Liga", date(2026, 9, 2), "C", "D", 1, 1),  # C, D: 1 pt cada
    ]
    tabela = classificacao.montar(resultados)
    assert tabela[("Liga", "A")]["posicao"] == 1
    assert tabela[("Liga", "B")]["posicao"] == 4


def test_empate_de_pontos_desempata_por_saldo_de_gols():
    resultados = [
        _jogo("Liga", date(2026, 9, 1), "A", "B", 5, 0),  # A: saldo +5
        _jogo("Liga", date(2026, 9, 2), "C", "D", 1, 0),  # C: saldo +1
    ]
    tabela = classificacao.montar(resultados)
    # A e C tem 3 pontos cada - A vence no saldo.
    assert tabela[("Liga", "A")]["posicao"] == 1
    assert tabela[("Liga", "C")]["posicao"] == 2


def test_colocacao_usa_so_a_temporada_mais_recente():
    """
    B jogou muito na temporada passada (teria pontos altos se contasse) mas
    quase nada na atual - a colocacao tem que refletir so a atual.
    """
    resultados = [
        _jogo("Liga", date(2025, 5, 1), "B", "C", 5, 0, temporada=2025),
        _jogo("Liga", date(2025, 5, 2), "B", "D", 5, 0, temporada=2025),
        _jogo("Liga", date(2026, 9, 1), "A", "B", 1, 0, temporada=2026),
    ]
    tabela = classificacao.montar(resultados)
    # Na temporada 2026, B so tem esse jogo - 0 pontos, 1 jogo.
    assert tabela[("Liga", "B")]["pontos"] == 0
    assert tabela[("Liga", "B")]["jogos"] == 1


def test_forma_vai_do_mais_antigo_para_o_mais_recente():
    resultados = [
        _jogo("Liga", date(2026, 9, 1), "A", "X", 2, 0),  # V
        _jogo("Liga", date(2026, 9, 8), "X", "A", 1, 1),  # E
        _jogo("Liga", date(2026, 9, 15), "A", "X", 0, 1),  # D
    ]
    tabela = classificacao.montar(resultados)
    assert tabela[("Liga", "A")]["forma"] == ["V", "E", "D"]


def test_forma_nao_corta_na_fronteira_de_temporada():
    """5 jogos do time A, os dois primeiros na temporada passada - a forma
    tem que trazer os 5, nao so os da temporada atual."""
    resultados = [
        _jogo("Liga", date(2025, 5, 1), "A", "X", 1, 0, temporada=2025),
        _jogo("Liga", date(2025, 5, 8), "A", "X", 0, 1, temporada=2025),
        _jogo("Liga", date(2026, 8, 1), "A", "X", 1, 1, temporada=2026),
        _jogo("Liga", date(2026, 8, 8), "A", "X", 2, 0, temporada=2026),
        _jogo("Liga", date(2026, 8, 15), "A", "X", 0, 2, temporada=2026),
    ]
    tabela = classificacao.montar(resultados)
    assert tabela[("Liga", "A")]["forma"] == ["V", "D", "E", "V", "D"]


def test_forma_so_traz_os_ultimos_cinco():
    resultados = [
        _jogo("Liga", date(2026, 9, i), "A", "X", 1, 0) for i in range(1, 8)
    ]
    tabela = classificacao.montar(resultados)
    assert len(tabela[("Liga", "A")]["forma"]) == 5


def test_ligas_diferentes_nao_se_misturam():
    resultados = [
        _jogo("Liga A", date(2026, 9, 1), "Time", "X", 5, 0),
        _jogo("Liga B", date(2026, 9, 1), "Time", "Y", 0, 5),
    ]
    tabela = classificacao.montar(resultados)
    assert tabela[("Liga A", "Time")]["pontos"] == 3
    assert tabela[("Liga B", "Time")]["pontos"] == 0
