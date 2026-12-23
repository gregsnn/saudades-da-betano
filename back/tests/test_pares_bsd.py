"""
O par de cada time nosso na BSD, e os escudos que saem dele.

O que mais importa testar aqui:

  * nome diferente mas do mesmo time casa (automatico ou por apelido)
  * nome parecido de OUTRO time nao casa (Peñarol uruguaio x Atletico
    Peñarol argentino) - um par errado daria o escudo e os cartoes de outro
  * o pipeline so completa escudo de quem nao tem, e so em liga conhecida
"""
import pytest

from fontes import fonte_bsd as bsd
from fontes import pares_bsd as pares

TIMES_BRA = {"Atlético Mineiro": 10, "Atlético Goianiense": 11, "Flamengo": 12,
             "São Paulo": 13, "Palmeiras": 14}


def test_casa_automatico_e_por_apelido():
    achados, sobraram = pares.casar_times(
        {"CR Flamengo", "CA Mineiro", "AC Goianiense", "São Paulo FC"}, TIMES_BRA
    )
    assert achados["CR Flamengo"] == ("Flamengo", 12)
    assert achados["CA Mineiro"] == ("Atlético Mineiro", 10)
    assert achados["AC Goianiense"] == ("Atlético Goianiense", 11)
    assert achados["São Paulo FC"] == ("São Paulo", 13)
    assert sobraram == []


def test_time_que_nao_existe_la_sobra_em_vez_de_casar_errado():
    achados, sobraram = pares.casar_times(
        {"CA Peñarol"}, {"Atletico Penarol": 1, "Nacional": 2}
    )
    assert "CA Peñarol" not in achados
    assert sobraram == ["CA Peñarol"]


def test_sporting_nao_vira_o_braga():
    # 23/12/2026: o automatico dava "Sporting Braga" para os dois.
    achados, _ = pares.casar_times(
        {"Sporting Clube de Portugal", "Sporting Clube de Braga"},
        {"Sporting Braga": 1, "FC Porto": 2, "Sporting CP": 3})
    assert achados == {"Sporting Clube de Portugal": ("Sporting CP", 3),
                       "Sporting Clube de Braga": ("Sporting Braga", 1)}


def test_escudo_pelo_id():
    assert bsd.escudo(8256).endswith("/img/team/8256/")


def test_pipeline_completa_so_quem_esta_sem_escudo(monkeypatch):
    from coleta import da_bsd

    monkeypatch.setattr(pares, "times_da_liga",
                        lambda _id: {"Hearts FC": 5, "Celtic": 6})
    monkeypatch.setattr(pares, "LIGAS", {"Campeonato Escocês": 64})
    previsoes = [
        {"league": "Campeonato Escocês", "home": "Hearts FC", "away": "Celtic",
         "home_crest": "", "away_crest": "ja-tinha.png"},
        {"league": "Liga Sem Par", "home": "X", "away": "Y",
         "home_crest": "", "away_crest": ""},
    ]
    da_bsd.completar_escudos(previsoes)
    assert previsoes[0]["home_crest"] == bsd.escudo(5)
    assert previsoes[0]["away_crest"] == "ja-tinha.png"
    assert previsoes[1]["home_crest"] == ""


@pytest.mark.parametrize("liga", ["Premier League", "Campeonato Brasileiro Série A",
                                  "Campeonato Escocês", "Copa Libertadores"])
def test_ligas_principais_tem_par(liga):
    assert liga in pares.LIGAS


def _temporada_da_bsd():
    def jogo(id_, quando, casa, fora):
        return {"id": id_, "event_date": quando, "home_team": casa, "home_team_id": 1,
                "away_team": fora, "away_team_id": 2}
    return {"temporada": "2026", "temporadas": ["2026"], "jogos": [
        jogo(900, "2026-05-02T00:30:00Z", "Atlético Mineiro", "Flamengo"),
        jogo(901, "2026-05-09T19:00:00Z", "Flamengo", "Atlético Mineiro")]}


def test_liga_o_jogo_da_football_data_ao_da_bsd_com_folga_de_fuso(monkeypatch):
    monkeypatch.setattr(bsd, "temporada", lambda *_a, **_k: _temporada_da_bsd())
    monkeypatch.setattr(pares, "times_da_liga",
                        lambda _id: {"Atlético Mineiro": 10, "Flamengo": 12})
    jogos = [
        # 21h30 de Brasilia do dia 1 = 00h30 UTC do dia 2 na BSD.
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


def test_liga_sem_par_na_bsd_nao_liga_nada():
    assert pares.ids_dos_jogos([{"fixture_id": 1}], "Liga Inexistente") == {}
