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


def _resultados_da_forma(tabela, chave):
    return [jogo["resultado"] for jogo in tabela[chave]["forma"]]


def test_forma_vai_do_mais_antigo_para_o_mais_recente():
    resultados = [
        _jogo("Liga", date(2026, 9, 1), "A", "X", 2, 0),  # V
        _jogo("Liga", date(2026, 9, 8), "X", "A", 1, 1),  # E
        _jogo("Liga", date(2026, 9, 15), "A", "X", 0, 1),  # D
    ]
    tabela = classificacao.montar(resultados)
    assert _resultados_da_forma(tabela, ("Liga", "A")) == ["V", "E", "D"]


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
    assert _resultados_da_forma(tabela, ("Liga", "A")) == ["V", "D", "E", "V", "D"]


def test_forma_traz_adversario_placar_e_mando():
    resultados = [
        _jogo("Liga", date(2026, 9, 1), "A", "X", 3, 1),
        _jogo("Liga", date(2026, 9, 8), "X", "A", 0, 2),
    ]
    tabela = classificacao.montar(resultados)
    forma = tabela[("Liga", "A")]["forma"]

    assert forma[0]["adversario"] == "X"
    assert forma[0]["mando"] == "casa"
    assert (forma[0]["gols_time"], forma[0]["gols_adversario"]) == (3, 1)

    assert forma[1]["adversario"] == "X"
    assert forma[1]["mando"] == "fora"
    assert (forma[1]["gols_time"], forma[1]["gols_adversario"]) == (2, 0)


def test_forma_traz_a_colocacao_do_adversario():
    """
    E o ponto principal: "venceu" sozinho nao diz se foi contra o lider ou
    o lanterna - o hover precisa da colocacao de quem foi enfrentado.
    """
    resultados = [
        _jogo("Liga", date(2026, 9, 1), "Forte", "Fraco1", 5, 0),
        _jogo("Liga", date(2026, 9, 1), "Forte", "Fraco2", 5, 0),
        _jogo("Liga", date(2026, 9, 2), "Meio", "Fraco1", 1, 0),
        _jogo("Liga", date(2026, 9, 2), "Meio", "Fraco2", 1, 0),
        _jogo("Liga", date(2026, 9, 3), "A", "Forte", 1, 0),  # venceu o lider
    ]
    tabela = classificacao.montar(resultados)
    forma = tabela[("Liga", "A")]["forma"]
    assert forma[0]["adversario"] == "Forte"
    assert forma[0]["colocacao_adversario"] == 1


def test_forma_sem_colocacao_do_adversario_fica_none():
    """
    Adversario que so jogou na temporada passada (relegado, ou saiu da
    liga) nao tem posicao na temporada atual - a forma ainda traz o jogo
    contra ele (forma nao corta fronteira de temporada), mas sem inventar
    colocacao para quem nao tem.
    """
    resultados = [
        _jogo("Liga", date(2025, 5, 1), "A", "Relegado", 1, 0, temporada=2025),
        _jogo("Liga", date(2026, 9, 1), "A", "B", 2, 0, temporada=2026),
    ]
    tabela = classificacao.montar(resultados)
    forma = tabela[("Liga", "A")]["forma"]
    relegado = next(j for j in forma if j["adversario"] == "Relegado")
    assert relegado["colocacao_adversario"] is None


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


# --------------------------------------------------------------------------
# Sequencia atual (invicto / sem vencer) e saldo recente
# --------------------------------------------------------------------------


def test_sequencia_invicta_apos_vitoria():
    resultados = [
        _jogo("Liga", date(2026, 9, 1), "A", "X", 0, 1),  # D - rompe
        _jogo("Liga", date(2026, 9, 8), "A", "X", 1, 1),  # E
        _jogo("Liga", date(2026, 9, 15), "A", "X", 2, 0),  # V
    ]
    tabela = classificacao.montar(resultados)
    assert tabela[("Liga", "A")]["sequencia"] == {"tipo": "invicto", "contagem": 2}


def test_sequencia_sem_vencer_apos_derrota():
    resultados = [
        _jogo("Liga", date(2026, 9, 1), "A", "X", 2, 0),  # V - rompe
        _jogo("Liga", date(2026, 9, 8), "A", "X", 1, 1),  # E
        _jogo("Liga", date(2026, 9, 15), "A", "X", 0, 1),  # D
    ]
    tabela = classificacao.montar(resultados)
    assert tabela[("Liga", "A")]["sequencia"] == {"tipo": "sem_vencer", "contagem": 2}


def test_sequencia_passa_do_teto_da_forma():
    """6 vitorias seguidas - "forma" mostra so as ultimas 5, mas a
    sequencia tem que contar as 6."""
    resultados = [
        _jogo("Liga", date(2026, 9, i), "A", "X", 1, 0) for i in range(1, 7)
    ]
    tabela = classificacao.montar(resultados)
    assert len(tabela[("Liga", "A")]["forma"]) == 5
    assert tabela[("Liga", "A")]["sequencia"] == {"tipo": "invicto", "contagem": 6}


def test_saldo_recente_soma_so_a_janela_mostrada():
    resultados = [
        _jogo("Liga", date(2026, 9, 1), "A", "X", 3, 0),  # +3
        _jogo("Liga", date(2026, 9, 8), "A", "X", 1, 2),  # -1
    ]
    tabela = classificacao.montar(resultados)
    assert tabela[("Liga", "A")]["saldo_recente"] == 2
