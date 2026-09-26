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
    from coleta import do_fotmob

    monkeypatch.setattr(pares, "times_da_liga",
                        lambda _id: {"Hearts FC": 5, "Celtic": 6})
    monkeypatch.setattr(pares, "LIGAS", {"Campeonato Escocês": 64})
    previsoes = [
        {"league": "Campeonato Escocês", "home": "Hearts FC", "away": "Celtic",
         "home_crest": "", "away_crest": "ja-tinha.png"},
        {"league": "Liga Sem Par", "home": "X", "away": "Y",
         "home_crest": "", "away_crest": ""},
    ]
    do_fotmob.completar_escudos(previsoes)
    assert previsoes[0]["home_crest"] == fotmob.escudo(5)
    assert previsoes[0]["away_crest"] == "ja-tinha.png"
    assert previsoes[1]["home_crest"] == ""


@pytest.mark.parametrize("liga", ["Premier League", "Campeonato Brasileiro Série A",
                                  "Campeonato Escocês", "Copa Libertadores"])
def test_ligas_principais_tem_par(liga):
    assert liga in pares.LIGAS


def _temporada_fotmob():
    return {
        "details": {"selectedSeason": "2026"}, "allAvailableSeasons": ["2026"],
        "fixtures": {"allMatches": [
            {"id": "900", "status": {"utcTime": "2026-05-02T00:30:00Z"},
             "home": {"name": "Atlético-MG", "id": "10"},
             "away": {"name": "Flamengo", "id": "12"}},
            {"id": "901", "status": {"utcTime": "2026-05-09T19:00:00Z"},
             "home": {"name": "Flamengo", "id": "12"},
             "away": {"name": "Atlético-MG", "id": "10"}},
        ]},
    }


def test_liga_o_jogo_da_football_data_ao_do_fotmob_com_folga_de_fuso(monkeypatch):
    monkeypatch.setattr(fotmob, "temporada", lambda *_a, **_k: _temporada_fotmob())
    monkeypatch.setattr(pares, "times_da_liga",
                        lambda _id: {"Atlético-MG": 10, "Flamengo": 12})
    jogos = [
        # 21h30 de Brasilia do dia 1 = 00h30 UTC do dia 2 no FotMob.
        {"fixture_id": 1, "date": "2026-05-01T23:59:00Z",
         "home": "CA Mineiro", "away": "CR Flamengo"},
        {"fixture_id": 2, "date": "2026-05-09T19:00:00Z",
         "home": "CR Flamengo", "away": "CA Mineiro"},
        # Mando invertido nao casa: e outro jogo.
        {"fixture_id": 3, "date": "2026-05-09T19:00:00Z",
         "home": "CA Mineiro", "away": "CR Flamengo"},
    ]
    ids = pares.ids_dos_jogos(jogos, "Campeonato Brasileiro Série A")
    assert ids == {1: 900, 2: 901}


def test_liga_sem_par_no_fotmob_nao_liga_nada():
    assert pares.ids_dos_jogos([{"fixture_id": 1}], "Liga Inexistente") == {}
