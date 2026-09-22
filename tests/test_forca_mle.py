"""
Forca de ataque/defesa por maxima verossimilhanca - o que a razao simples
(forca_dos_times.HistoricoComPeso) nao faz: corrigir por forca do
adversario.

O que mais importa testar aqui:

  * sem amostra, o ajuste nao acontece e ninguem recebe numero inventado
  * dois times com a MESMA media de gols, mas contra adversarios de forca
    diferente, recebem forca de ataque DIFERENTE - e o proprio motivo do
    modulo existir
  * uma rede pequena e de pouca variacao de placar nao pode fazer os
    parametros explodirem numericamente (bug real, encontrado testando)
"""
import pytest

from nucleo.forca_mle import ForcaPorMaximaVerossimilhanca

BASE_CASA, BASE_FORA = 1.35, 1.15


def _partida(casa, fora, gc, gf, dias_atras=10):
    return {"casa": casa, "fora": fora, "gols_casa": gc, "gols_fora": gf,
            "base_casa": BASE_CASA, "base_fora": BASE_FORA,
            "dias_atras": dias_atras}


def test_sem_amostra_nao_ajusta():
    ajuste = ForcaPorMaximaVerossimilhanca()
    ok = ajuste.ajustar([_partida("A", "B", 1, 1)])
    assert ok is False
    assert ajuste.ajustado is False
    assert ajuste.forca("A") is None


def test_time_fora_da_amostra_devolve_none():
    ajuste = ForcaPorMaximaVerossimilhanca()
    ajuste.ajustar(_rede_com_variacao())
    assert ajuste.ajustado is True
    assert ajuste.forca("Time Que Nao Jogou Nesta Rede") is None


def _rede_com_variacao():
    """
    M1..M4 jogam entre si com placar variado (nao sempre igual - isso
    sozinho ja evitaria o bug de explosao numerica, mas o teste de
    regularizacao abaixo usa uma rede ainda mais extrema de proposito).
    F perde bastante dos medios; S ganha bastante. Estrela so joga contra F
    e Zebra so joga contra S, os dois fazendo a MESMA media de gols.
    """
    partidas = []
    medios = ["M1", "M2", "M3", "M4"]
    placares_medios = [(1, 1), (2, 1), (0, 1), (1, 0), (2, 2), (1, 2)]
    i = 0
    for _ in range(3):
        for a in medios:
            for b in medios:
                if a != b:
                    gc, gf = placares_medios[i % len(placares_medios)]
                    partidas.append(_partida(a, b, gc, gf))
                    i += 1

    placares_f = [(0, 2), (1, 3), (0, 3), (1, 2)]
    placares_s = [(3, 0), (2, 0), (3, 1), (2, 1)]
    for k, m in enumerate(medios * 3):
        gc, gf = placares_f[k % len(placares_f)]
        partidas.append(_partida("F", m, gc, gf))
        partidas.append(_partida(m, "F", gf, gc))
        gc, gf = placares_s[k % len(placares_s)]
        partidas.append(_partida("S", m, gc, gf))
        partidas.append(_partida(m, "S", gf, gc))

    placares_2_gols = [(2, 0), (2, 1), (3, 1), (2, 0), (1, 0), (3, 0)]
    for k in range(10):
        gc, gf = placares_2_gols[k % len(placares_2_gols)]
        partidas.append(_partida("Estrela", "F", gc, gf))
        partidas.append(_partida("Zebra", "S", gc, gf))

    return partidas


def test_bater_o_time_forte_vale_mais_que_bater_o_fraco():
    """
    Estrela e Zebra fazem a MESMA media de gols contra os adversarios deles
    - a diferenca e so a forca de quem eles enfrentaram. A razao simples
    (forca_dos_times) daria a mesma forca de ataque para os dois; o MLE
    tem que separar.
    """
    ajuste = ForcaPorMaximaVerossimilhanca()
    assert ajuste.ajustar(_rede_com_variacao()) is True

    ataque_estrela, _ = ajuste.forca("Estrela")
    ataque_zebra, _ = ajuste.forca("Zebra")
    assert ataque_zebra > ataque_estrela

    ataque_f, defesa_f = ajuste.forca("F")
    ataque_s, defesa_s = ajuste.forca("S")
    # F e fraco (concede muito -> defesa > 1); S e forte (concede pouco).
    assert defesa_f > 1.0
    assert defesa_s < 1.0
    assert ataque_s > ataque_f


def test_regularizacao_evita_explosao_numerica():
    """
    Regressao: uma rede pequena onde dois times so jogam contra um unico
    adversario, sempre pelo mesmo placar, fazia os parametros divergirem
    para a casa dos bilhoes antes da regularizacao por time entrar (so a
    ancoragem de media do grupo nao bastava - ela nao limita UM parametro
    especifico, so a media de todos).
    """
    partidas = []
    medios = ["M1", "M2", "M3", "M4"]
    for _ in range(3):
        for a in medios:
            for b in medios:
                if a != b:
                    partidas.append(_partida(a, b, 1, 1))
    for _ in range(3):
        for m in medios:
            partidas.append(_partida("F", m, 0, 3))
            partidas.append(_partida(m, "F", 3, 0))
            partidas.append(_partida("S", m, 3, 0))
            partidas.append(_partida(m, "S", 0, 3))
    for _ in range(8):
        partidas.append(_partida("Estrela", "F", 2, 0))
        partidas.append(_partida("Zebra", "S", 2, 0))

    ajuste = ForcaPorMaximaVerossimilhanca()
    assert ajuste.ajustar(partidas) is True

    for time in ("Estrela", "Zebra", "F", "S"):
        ataque, defesa = ajuste.forca(time)
        assert 0.01 < ataque < 100
        assert 0.01 < defesa < 100


def test_decaimento_da_menos_peso_ao_jogo_antigo():
    """Um jogo muito antigo (dias_atras enorme) pesa quase zero - o ajuste
    tem que se sustentar mesmo se esse jogo sozinho sumisse."""
    partidas = _rede_com_variacao()
    ajuste_com_jogo_antigo = ForcaPorMaximaVerossimilhanca(meia_vida=30)
    partidas_com_extra = partidas + [
        _partida("Estrela", "S", 0, 5, dias_atras=100_000)
    ]
    assert ajuste_com_jogo_antigo.ajustar(partidas_com_extra) is True

    ajuste_sem_esse_jogo = ForcaPorMaximaVerossimilhanca(meia_vida=30)
    assert ajuste_sem_esse_jogo.ajustar(partidas) is True

    a_com, _ = ajuste_com_jogo_antigo.forca("Estrela")
    a_sem, _ = ajuste_sem_esse_jogo.forca("Estrela")
    assert a_com == pytest.approx(a_sem, rel=0.05)
