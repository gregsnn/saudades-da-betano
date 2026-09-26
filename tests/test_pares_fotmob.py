"""
O par de cada time nosso no FotMob, e os escudos que saem dele.

O que mais importa testar aqui:

  * nome diferente mas do mesmo time casa (automatico ou por apelido)
  * nome parecido de OUTRO time nao casa (Peñarol uruguaio x Atletico
    Peñarol argentino) - um par errado daria o escudo e os cartoes de outro
  * o pipeline so completa escudo de quem nao tem, e so em liga conhecida
"""
import pytest

from fontes import fonte_fotmob as fotmob
from fontes import pares_fotmob as pares

TIMES_BRA = {"Atlético-MG": 10, "Atlético-GO": 11, "Flamengo": 12,
             "São Paulo": 13, "Palmeiras": 14}


def test_casa_automatico_e_por_apelido():
    achados, sobraram = pares.casar_times(
        {"CR Flamengo", "CA Mineiro", "AC Goianiense", "São Paulo FC"}, TIMES_BRA
    )
    assert achados["CR Flamengo"] == ("Flamengo", 12)
    assert achados["CA Mineiro"] == ("Atlético-MG", 10)
    assert achados["AC Goianiense"] == ("Atlético-GO", 11)
    assert achados["São Paulo FC"] == ("São Paulo", 13)
    assert sobraram == []


def test_time_que_nao_existe_la_sobra_em_vez_de_casar_errado():
    achados, sobraram = pares.casar_times(
        {"CA Peñarol"}, {"Atletico Penarol": 1, "Nacional": 2}
    )
    assert "CA Peñarol" not in achados
    assert sobraram == ["CA Peñarol"]


def test_escudo_pelo_id():
    assert fotmob.escudo(8256).endswith("/teamlogo/8256.png")


def test_partida_do_fotmob_ja_vem_com_escudo():
    p = fotmob.como_partida(
        {"id": "1", "home": {"name": "Náutico", "id": "2369"},
         "away": {"name": "Sport Recife", "id": "6305"},
         "status": {"utcTime": "2026-09-26T19:30:00Z", "started": False}},
        "FM8814", "Série B", "BRA",
    )
    assert p["homeTeam"]["crest"] == fotmob.escudo(2369)
    assert p["awayTeam"]["crest"] == fotmob.escudo(6305)


def test_pipeline_completa_so_quem_esta_sem_escudo(monkeypatch):
    import atualizar

    monkeypatch.setattr(pares, "times_da_liga",
                        lambda _id: {"Hearts FC": 5, "Celtic": 6})
    monkeypatch.setattr(pares, "LIGAS", {"Campeonato Escocês": 64})
    previsoes = [
        {"league": "Campeonato Escocês", "home": "Hearts FC", "away": "Celtic",
         "home_crest": "", "away_crest": "ja-tinha.png"},
        {"league": "Liga Sem Par", "home": "X", "away": "Y",
         "home_crest": "", "away_crest": ""},
    ]
    atualizar.completar_escudos(previsoes)
    assert previsoes[0]["home_crest"] == fotmob.escudo(5)
    assert previsoes[0]["away_crest"] == "ja-tinha.png"
    assert previsoes[1]["home_crest"] == ""


@pytest.mark.parametrize("liga", ["Premier League", "Campeonato Brasileiro Série A",
                                  "Campeonato Escocês", "Copa Libertadores"])
def test_ligas_principais_tem_par(liga):
    assert liga in pares.LIGAS
