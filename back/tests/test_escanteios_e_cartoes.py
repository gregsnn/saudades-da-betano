"""
Escanteios e cartoes.

O que se testa aqui e o comportamento que o modelo precisa ter para nao
mentir na tela: encolher forte quando a amostra e curta, sumir quando falta
historico, e separar de verdade um jogo calmo de um jogo quente.
"""
from datetime import date, timedelta

import pytest

from modelo import escanteios_e_cartoes as modelo

COLUNAS = ("escanteios_casa", "escanteios_fora")


def _turno(times, casa, fora, inicio=date(2026, 1, 1), liga="Liga",
           especiais=None, rodadas=1):
    """
    Todos contra todos, ida e volta, com cada time jogando dentro e fora.

    Repetir o mesmo confronto - que foi o atalho errado da primeira versao
    deste arquivo - faz o ataque de um time e a defesa do outro medirem
    exatamente os mesmos jogos, e a conta dobra o mesmo sinal. Um turno de
    verdade separa as duas coisas, como no campeonato real.

    `especiais` sobrescreve quantos o time produz quando e ele que joga:
    {"A": 12} faz o A produzir 12 em toda partida sua.
    """
    especiais = especiais or {}
    linhas, dia = [], inicio
    for _ in range(rodadas):
        for mandante in times:
            for visitante in times:
                if mandante == visitante:
                    continue
                linhas.append({
                    "liga": liga, "data": dia,
                    "casa": mandante, "fora": visitante,
                    COLUNAS[0]: especiais.get(mandante, casa),
                    COLUNAS[1]: especiais.get(visitante, fora),
                })
                dia += timedelta(days=1)
    return linhas


def _jogos(n, casa, fora, times=("A", "B", "C", "D", "E"),
           inicio=date(2026, 1, 1), liga="Liga", especiais=None):
    """Turnos suficientes para passar dos n jogos pedidos."""
    por_turno = len(times) * (len(times) - 1)
    rodadas = max(1, -(-n // por_turno))
    return _turno(times, casa, fora, inicio, liga, especiais, rodadas)


def _historico(linhas):
    return modelo.construir(linhas, "escanteios")


def test_sem_historico_nao_devolve_palpite():
    h = _historico(_jogos(10, 6, 4))
    assert h.prever("Liga", "A", "B") is None   # liga com menos de 40 jogos


def test_time_desconhecido_nao_entra():
    h = _historico(_jogos(60, 6, 4))
    assert h.prever("Liga", "A", "Time Que Nunca Jogou") is None


def test_time_com_poucos_jogos_nao_entra():
    """Dez jogos e o minimo; abaixo disso a "forca" seria ruido."""
    linhas = _jogos(60, 6, 4)
    linhas += [{
        "liga": "Liga", "data": date(2026, 6, 1),
        "casa": "Novato", "fora": "A", COLUNAS[0]: 6, COLUNAS[1]: 4,
    }]
    h = _historico(linhas)
    assert h.prever("Liga", "Novato", "A") is None


def test_campeonato_de_outra_fonte_nao_entra():
    h = _historico(_jogos(60, 6, 4))
    assert h.prever("Outra Liga", "A", "B") is None


def test_previsao_fica_perto_da_media_quando_todos_sao_iguais():
    """Campeonato sem nenhum time diferente: a previsao e a propria media."""
    h = _historico(_jogos(120, 6, 4))
    casa, fora = h.prever("Liga", "A", "B")
    assert casa == pytest.approx(6, abs=0.3)
    assert fora == pytest.approx(4, abs=0.3)


def test_encolhimento_puxa_o_time_extremo_para_a_media():
    """
    Um time muito acima da media nao pode levar a previsao junto com ele.

    Esta e a diferenca medida entre escanteios e gols: aqui o encolhimento
    precisa ser muito maior, senao o modelo perde para a media simples do
    campeonato. Com 8 jogos de amostra contra um encolhimento de 30, pouco
    mais de um quinto do exagero observado sobrevive.
    """
    # "A" produz 12 em toda partida; o resto do campeonato produz 5.
    h = _historico(_jogos(60, 5, 5, especiais={"A": 12}))
    casa, _ = h.prever("Liga", "A", "B")
    media = h.medias_do_campeonato("Liga")[0]
    assert media < casa < 12
    # Menos da metade da distancia entre a media e o que o A de fato produz.
    assert casa < media + (12 - media) / 2


def test_linhas_caem_conforme_a_barra_sobe():
    h = _historico(_jogos(60, 6, 4))
    jogo = modelo.prever_jogo({"escanteios": h}, "Liga", "A", "B")
    linhas = jogo["escanteios"]["linhas"]
    valores = [linhas[k] for k in sorted(linhas)]
    assert valores == sorted(valores, reverse=True)


def test_prever_jogo_omite_a_estatistica_sem_historico():
    """Faltar dado tem que virar ausencia, nunca um numero de enfeite."""
    escanteios = _historico(_jogos(60, 6, 4))
    cartoes = modelo.construir([], "cartoes")
    jogo = modelo.prever_jogo(
        {"escanteios": escanteios, "cartoes": cartoes}, "Liga", "A", "B"
    )
    assert "escanteios" in jogo
    assert "cartoes" not in jogo


def test_jogo_antigo_pesa_menos_que_jogo_recente():
    antigos = _jogos(120, 10, 10, inicio=date(2024, 1, 1))
    recentes = _jogos(120, 4, 4, inicio=date(2026, 1, 1))
    h = _historico(antigos + recentes)
    casa, _ = h.prever("Liga", "A", "B")
    # A media simples dos dois blocos daria 7; com meia-vida de um ano, o
    # bloco antigo vale uma fracao do recente e a previsao fica perto de 4.
    assert casa < 5.5


def test_linhas_totalizam_o_que_a_media_sugere():
    h = _historico(_jogos(60, 6, 4))
    jogo = modelo.prever_jogo({"escanteios": h}, "Liga", "A", "B")
    dados = jogo["escanteios"]
    assert dados["total"] == pytest.approx(dados["casa"] + dados["fora"])
    # Media ~10, entao a linha 9.5 tem que ficar acima de 50%.
    assert dados["linhas"][9.5] > 0.5


# --------------------------------------------------------------------------
# O arbitro nos cartoes
# --------------------------------------------------------------------------


def test_fator_do_arbitro_encolhe_pela_quantidade_de_jogos():
    from modelo.escanteios_e_cartoes import PESO_DO_ARBITRO_EM_JOGOS, fator_do_arbitro

    # Sem jogos, nada muda.
    assert fator_do_arbitro([0.0, 0.0, 0]) == 1.0
    # O mesmo desvio (+50%) mexe pouco com 4 jogos e muito com 200.
    poucos = fator_do_arbitro([24.0, 16.0, 4])
    muitos = fator_do_arbitro([1200.0, 800.0, 200])
    assert 1.0 < poucos < muitos < 1.5
    # Com peso K, um juiz de K jogos fica exatamente no meio do caminho.
    k = PESO_DO_ARBITRO_EM_JOGOS
    assert fator_do_arbitro([6.0 * k, 4.0 * k, k]) == pytest.approx(1.25)


def test_arbitro_rigoroso_aumenta_os_cartoes_previstos():
    from datetime import date, timedelta

    from modelo import escanteios_e_cartoes as ec

    linhas = []
    times = [f"T{i}" for i in range(8)]
    for rodada in range(40):
        for i in range(0, 8, 2):
            casa, fora = times[(i + rodada) % 8], times[(i + rodada + 1) % 8]
            rigoroso = rodada % 2 == 0
            linhas.append({
                "liga": "L", "data": date(2025, 1, 1) + timedelta(days=rodada * 4),
                "casa": casa, "fora": fora,
                "amarelos_casa": 4 if rigoroso else 2,
                "amarelos_fora": 4 if rigoroso else 2,
                "arbitro": "Rigoroso" if rigoroso else "Calmo",
            })
    historico = ec.construir(linhas, "cartoes")
    assert historico.arbitros["Rigoroso"][2] > 0
    rigoroso = ec.prever_jogo({"cartoes": historico}, "L", "T0", "T1", "Rigoroso")
    calmo = ec.prever_jogo({"cartoes": historico}, "L", "T0", "T1", "Calmo")
    sem = ec.prever_jogo({"cartoes": historico}, "L", "T0", "T1")
    totais = [x["cartoes"]["total"] for x in (rigoroso, sem, calmo)]
    assert totais[0] > totais[1] > totais[2]
    assert rigoroso["cartoes"]["arbitro"]["nome"] == "Rigoroso"
    assert "arbitro" not in sem["cartoes"]


def _temporada_que_mudou(estatistica):
    """Seis turnos de 24 por jogo e, no fim, um mes de 30."""
    casa, fora = modelo.COLUNAS[estatistica]
    linhas = [{**x, casa: x[COLUNAS[0]], fora: x[COLUNAS[1]]}
              for x in _jogos(120, 14, 10)]
    for x in linhas[-30:]:
        x[casa], x[fora] = 17, 13
    return linhas


def test_chutes_seguem_o_nivel_das_ultimas_semanas():
    linhas = _temporada_que_mudou("chutes")
    com = modelo.construir(linhas, "chutes")
    sem = modelo.historico_vazio("chutes", nivel_recente=False)
    for x in linhas:
        sem.avancar_ate(x["data"])
        sem.registrar(x["liga"], x["casa"], x["fora"],
                      x["chutes_casa"], x["chutes_fora"])
    antigo, novo = sum(sem.prever("Liga", "A", "B")), sum(com.prever("Liga", "A", "B"))
    assert antigo < novo < 30


def test_depois_de_uma_pausa_o_nivel_recente_vale_menos():
    linhas = _temporada_que_mudou("chutes")
    logo = modelo.construir(linhas, "chutes")
    depois = modelo.construir(linhas, "chutes",
                              hoje=linhas[-1]["data"] + timedelta(days=60))
    assert 1 < depois.nivel_da_liga("Liga") < logo.nivel_da_liga("Liga")


def test_escanteios_nao_usam_o_nivel_recente():
    h = modelo.construir(_temporada_que_mudou("escanteios"), "escanteios")
    assert h.nivel_da_liga("Liga") == 1.0
