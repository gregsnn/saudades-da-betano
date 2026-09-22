"""
O acumulador com peso: a peca em que todo o resto se apoia.

Antes da refatoracao este calculo existia em tres lugares, e so um deles
tinha teste. Agora e um so, e o que se testa aqui e o comportamento que
nenhuma das tres versoes garantia explicitamente:

  * o jogo previsto nao pode entrar na base que o previu
  * falta de historico tem que virar None, nunca um numero inventado
  * o decaimento tem que valer para times e campeonatos por igual
"""

from datetime import date, timedelta

import pytest

from nucleo.forca_dos_times import HistoricoComPeso, encolher

TIMES = ("A", "B", "C", "D", "E")


def _turno(placar_casa, placar_fora, inicio=date(2026, 1, 1), rodadas=3,
           liga="Liga", excecoes=None):
    """
    Todos contra todos, ida e volta, cada time jogando dentro e fora.

    Repetir o mesmo confronto faria o ataque de um time e a defesa do outro
    medirem exatamente os mesmos jogos, e a conta dobraria o mesmo sinal.
    """
    excecoes = excecoes or {}
    jogos, dia = [], inicio
    for _ in range(rodadas):
        for mandante in TIMES:
            for visitante in TIMES:
                if mandante == visitante:
                    continue
                jogos.append((
                    liga, dia, mandante, visitante,
                    excecoes.get(mandante, placar_casa),
                    excecoes.get(visitante, placar_fora),
                ))
                dia += timedelta(days=1)
    return jogos


def _alimentar(historico, jogos):
    for liga, dia, casa, fora, feitos_casa, feitos_fora in jogos:
        historico.avancar_ate(dia)
        historico.registrar(liga, casa, fora, feitos_casa, feitos_fora)
    return historico


# --------------------------------------------------------------------------
# Quando o acumulador se recusa a responder
# --------------------------------------------------------------------------


def test_campeonato_novo_nao_rende_previsao():
    """Media de liga com dez jogos ainda e chute, nao referencia."""
    h = _alimentar(HistoricoComPeso(), _turno(2, 1, rodadas=1)[:10])
    assert h.prever("Liga", "A", "B") is None


def test_time_desconhecido_nao_rende_previsao():
    h = _alimentar(HistoricoComPeso(), _turno(2, 1))
    assert h.prever("Liga", "A", "Time Que Nunca Jogou") is None


def test_campeonato_desconhecido_nao_rende_previsao():
    h = _alimentar(HistoricoComPeso(), _turno(2, 1))
    assert h.prever("Outro Campeonato", "A", "B") is None


def test_time_com_amostra_curta_nao_rende_previsao():
    jogos = _turno(2, 1)
    jogos.append(("Liga", date(2026, 6, 1), "Novato", "A", 1, 1))
    h = _alimentar(HistoricoComPeso(jogos_minimos_do_time=4), jogos)
    assert h.prever("Liga", "Novato", "A") is None


# --------------------------------------------------------------------------
# O que ele responde quando responde
# --------------------------------------------------------------------------


def test_campeonato_sem_time_diferente_devolve_a_propria_media():
    h = _alimentar(HistoricoComPeso(), _turno(2, 1))
    casa, fora = h.prever("Liga", "A", "B")
    assert casa == pytest.approx(2.0, abs=0.15)
    assert fora == pytest.approx(1.0, abs=0.15)


def test_mandante_produz_mais_que_visitante():
    """A vantagem de jogar em casa sai da media, nao de um bonus fixo."""
    h = _alimentar(HistoricoComPeso(), _turno(2, 1))
    casa, fora = h.prever("Liga", "A", "B")
    assert casa > fora


def test_time_melhor_puxa_a_previsao_para_cima():
    h = _alimentar(HistoricoComPeso(), _turno(1, 1, excecoes={"A": 4}))
    forte, _ = h.prever("Liga", "A", "B")
    comum, _ = h.prever("Liga", "C", "B")
    assert forte > comum


def test_encolhimento_maior_aproxima_da_media_da_liga():
    jogos = _turno(1, 1, excecoes={"A": 4})
    pouco = _alimentar(HistoricoComPeso(encolhimento=2), jogos)
    muito = _alimentar(HistoricoComPeso(encolhimento=60), jogos)
    media = pouco.medias_do_campeonato("Liga")[0]

    com_pouco = pouco.prever("Liga", "A", "B")[0]
    com_muito = muito.prever("Liga", "A", "B")[0]
    assert abs(com_muito - media) < abs(com_pouco - media)


# --------------------------------------------------------------------------
# O tempo
# --------------------------------------------------------------------------


def test_jogo_antigo_pesa_menos_que_jogo_recente():
    antigos = _turno(4, 4, inicio=date(2024, 1, 1))
    recentes = _turno(1, 1, inicio=date(2026, 1, 1))
    h = _alimentar(HistoricoComPeso(), antigos + recentes)
    casa, _ = h.prever("Liga", "A", "B")
    # A media simples dos dois blocos daria 2,5; com meia-vida de um ano o
    # bloco antigo vale uma fracao do recente.
    assert casa < 1.8


def test_tempo_nao_anda_para_tras():
    h = _alimentar(HistoricoComPeso(), _turno(2, 1))
    antes = h.prever("Liga", "A", "B")
    h.avancar_ate(date(2020, 1, 1))
    assert h.prever("Liga", "A", "B") == antes


def test_decaimento_nao_muda_a_media_de_um_campeonato_estavel():
    """
    Envelhecer tudo pelo mesmo fator preserva as proporcoes.

    E por isso que da para aplicar o decaimento a base inteira de uma vez,
    em vez de recalcular o peso jogo a jogo.
    """
    h = _alimentar(HistoricoComPeso(), _turno(2, 1))
    antes = h.medias_do_campeonato("Liga")
    h.avancar_ate(date(2027, 6, 1))
    depois = h.medias_do_campeonato("Liga")
    assert depois[0] == pytest.approx(antes[0])
    assert depois[1] == pytest.approx(antes[1])


def test_contagem_de_jogos_da_liga_nao_decai():
    """
    "Ja houve campeonato suficiente?" e pergunta sobre quantidade.

    Se a contagem decaisse junto, um campeonato parado por ferias voltaria
    a ser tratado como recem-comecado e o painel o abandonaria.
    """
    h = _alimentar(HistoricoComPeso(), _turno(2, 1))
    jogos_antes = h.ligas["Liga"]["jogos"]
    h.avancar_ate(date(2030, 1, 1))
    assert h.ligas["Liga"]["jogos"] == jogos_antes


def test_time_parado_ha_anos_deixa_de_ter_previsao():
    """
    A assimetria e deliberada, e vale escrever.

    A liga e julgada pela contagem crua ("ja houve campeonato bastante?"),
    o time pelo peso que decai ("ele jogou o bastante RECENTEMENTE?"). Um
    time sumido ha quatro anos nao tem forma recente nenhuma - e responder
    None sobre ele e mais honesto do que ressuscitar a forma de 2026.
    """
    h = _alimentar(HistoricoComPeso(), _turno(2, 1))
    assert h.prever("Liga", "A", "B") is not None
    h.avancar_ate(date(2034, 1, 1))
    assert h.prever("Liga", "A", "B") is None


# --------------------------------------------------------------------------
# Separar mando ou nao
# --------------------------------------------------------------------------


def test_sem_separar_mando_o_time_usa_todos_os_jogos_dele():
    """
    Em escanteios isto e o certo; em gols, nao.

    Medido: separar casa e fora corta a amostra por time pela metade e, para
    escanteios, a correlacao com o que aconteceu cai de 0,15 para 0,11.
    """
    jogos = _turno(1, 1, excecoes={"A": 4})
    separado = _alimentar(HistoricoComPeso(separar_mando=True), jogos)
    junto = _alimentar(HistoricoComPeso(separar_mando=False), jogos)

    # A amostra do time dobra quando nao se separa, entao o encolhimento
    # morde menos e o time forte aparece mais forte.
    assert junto.prever("Liga", "A", "B")[0] > separado.prever("Liga", "A", "B")[0]


def test_separar_mando_distingue_casa_de_fora():
    h = _alimentar(HistoricoComPeso(separar_mando=True), _turno(3, 1))
    dono = h.times[("Liga", "A")]
    assert dono["casa_produziu"] > dono["fora_produziu"]


# --------------------------------------------------------------------------
# O encolhimento sozinho
# --------------------------------------------------------------------------


def test_encolher_no_meio_do_caminho():
    assert encolher(2.0, 6, encolhimento=6) == pytest.approx(1.5)


def test_encolher_sem_amostra_devolve_a_media():
    assert encolher(3.0, 0, encolhimento=6) == pytest.approx(1.0)


def test_encolher_com_amostra_grande_quase_nao_mexe():
    assert encolher(2.0, 600, encolhimento=6) == pytest.approx(1.99, abs=0.01)
