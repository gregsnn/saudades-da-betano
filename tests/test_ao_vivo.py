"""
Chance ao vivo - o que ainda pode acontecer, dado o minuto e o placar.

O que mais importa testar aqui:

  * aos 0' e 0x0, a projecao e a propria previsao de antes do jogo
  * o que ja aconteceu e certo: com 2x1 no placar, o mais de 2.5 bateu
  * o tempo e contado em fatia de gols, e acrescimo conta dentro do tempo
  * mais perto do fim, menos chance de o placar mudar
  * a ferramenta acha a previsao gravada pelo nome, mesmo escrito diferente
"""
import sqlite3
from datetime import UTC, datetime, timedelta

import pytest

from ferramentas import ao_vivo as ferramenta
from modelo import ao_vivo
from modelo import banco as banco_mod
from modelo import modelo_de_gols as previsao


def test_minuto_como_aparece_na_tela():
    assert ao_vivo.ler_minuto("34") == (1, 34.0)
    assert ao_vivo.ler_minuto("45+2") == (1, 47.0)
    assert ao_vivo.ler_minuto("60'") == (2, 15.0)
    assert ao_vivo.ler_minuto("90+3") == (2, 48.0)


def test_fatia_restante_no_inicio_no_intervalo_e_no_fim():
    assert ao_vivo.fatia_restante("0") == pytest.approx(1.0)
    # No intervalo, sobra a fatia do segundo tempo.
    assert ao_vivo.fatia_restante("45+2") == pytest.approx(
        1 - ao_vivo.FATIA_DO_PRIMEIRO_TEMPO
    )
    # Depois do ultimo acrescimo previsto sobra pouco, mas nao zero.
    fim = ao_vivo.fatia_restante("90+10")
    assert 0 < fim < 0.01


def test_inicio_de_jogo_e_a_previsao_de_antes():
    antes = previsao.probabilities(1.6, 1.1)
    agora = ao_vivo.probabilidades(1.6, 1.1, "0", 0, 0)
    for chave in ("home_win", "draw", "away_win", "over_2_5", "btts"):
        # A matriz e cortada em 12 gols nos dois calculos, com somas em
        # ordem diferente: iguais ate o arredondamento.
        assert agora[chave] == pytest.approx(antes[chave], abs=1e-6)


def test_o_que_ja_aconteceu_e_certo():
    p = ao_vivo.probabilidades(1.4, 1.2, "70", 2, 1)
    assert p["over_2_5"] == pytest.approx(1.0)
    assert p["btts"] == pytest.approx(1.0)
    assert p["under_2_5"] == pytest.approx(0.0)
    assert p["home_win"] > p["away_win"]


def test_quanto_mais_perto_do_fim_menos_o_placar_muda():
    cedo = ao_vivo.probabilidades(1.4, 1.2, "20", 1, 0)
    tarde = ao_vivo.probabilidades(1.4, 1.2, "85", 1, 0)
    assert tarde["home_win"] > cedo["home_win"]
    assert tarde["gols_restantes"] < cedo["gols_restantes"]
    assert tarde["sem_mais_gols"] > cedo["sem_mais_gols"]


def test_proximo_gol_soma_um_com_nao_sair_mais_gol():
    p = ao_vivo.probabilidades(1.8, 0.7, "30", 0, 0)
    total = p["proximo_gol_casa"] + p["proximo_gol_fora"] + p["sem_mais_gols"]
    assert total == pytest.approx(1.0)
    assert p["proximo_gol_casa"] > p["proximo_gol_fora"]


def test_media_da_liga_encolhe_o_total_mas_nao_a_divisao():
    sem = ao_vivo.lambdas_restantes(2.4, 1.2, "0")
    com = ao_vivo.lambdas_restantes(2.4, 1.2, "0", media_da_liga=2.6)
    assert sum(com) == pytest.approx(2.6 + ao_vivo.ENCOLHIMENTO_DO_TOTAL * (3.6 - 2.6))
    assert com[0] / com[1] == pytest.approx(sem[0] / sem[1])


def test_valor_justo_e_retorno_vezes_chance():
    assert ao_vivo.valor_justo(3660, 0.87) == pytest.approx(3184.2)


# --------------------------------------------------------------------------
# A ferramenta: achar a previsao gravada
# --------------------------------------------------------------------------


def _daqui(dias):
    quando = datetime.now(UTC) + timedelta(days=dias)
    return quando.strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture
def banco(tmp_path):
    caminho = tmp_path / "historico.db"
    conn = sqlite3.connect(caminho)
    conn.execute(
        "CREATE TABLE previsoes (casa TEXT, fora TEXT, liga TEXT, "
        "data_jogo TEXT, lambda_casa REAL, lambda_fora REAL, "
        "gols_casa INTEGER, gols_fora INTEGER)"
    )
    conn.executemany(
        "INSERT INTO previsoes VALUES (?,?,?,?,?,?,?,?)",
        [
            ("Arsenal FC", "Chelsea FC", "Premier League",
             _daqui(-200), 1.1, 1.1, 2, 2),
            ("Arsenal FC", "Chelsea FC", "Premier League",
             _daqui(1), 1.7, 0.9, None, None),
        ] + [
            ("Time X", "Time Y", "Premier League",
             "2099-01-01T15:00:00Z", 1.5, 1.2, None, None)
        ] * 12,
    )
    conn.commit()
    conn.close()
    return caminho


def test_acha_o_jogo_pelo_nome_curto_e_pega_o_mais_proximo(banco):
    achado = ferramenta.buscar_previsao(banco, "Arsenal", "Chelsea")
    assert achado["casa"] == "Arsenal FC"
    # Duas previsoes do mesmo confronto: vale a de amanha, nao a de meses
    # atras - e o jogo que esta rolando.
    assert achado["lambda_casa"] == pytest.approx(1.7)


def test_jogo_sem_previsao_devolve_none(banco):
    assert ferramenta.buscar_previsao(banco, "Flamengo", "Palmeiras") is None


def test_media_da_liga_sai_das_previsoes_enquanto_ha_pouco_jogo_conferido(banco):
    media = banco_mod.media_de_gols_da_liga(banco, "Premier League")
    # 1 jogo conferido so: vale a media dos gols esperados das 14 previsoes.
    esperado = (2.2 + 2.6 + 12 * 2.7) / 14
    assert media == pytest.approx(esperado)
