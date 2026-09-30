"""
O FotMob como reserva da football-data.org.

O que mais importa testar aqui:

  * a reserva devolve a temporada com os nomes de time da football-data.org
    (senao o time vira outro para o modelo e a forca recomeca do zero)
  * so entra quando a football-data.org falha
  * se a reserva tambem falhar, o erro original segue
"""
import json

import pytest

from coleta import principais
from fontes import fonte_fotmob as fotmob
from fontes import reserva_fotmob


def _dados_fotmob():
    return {
        "details": {"selectedSeason": "2026", "country": "BRA"},
        "allAvailableSeasons": ["2026", "2025"],
        "fixtures": {"allMatches": [
            {"id": "7", "round": "1",
             "home": {"name": "Atlético-MG", "id": "10"},
             "away": {"name": "Flamengo", "id": "12"},
             "status": {"utcTime": "2026-05-01T20:00:00Z", "finished": True,
                        "started": True, "scoreStr": "2 - 1"}},
        ]},
    }


@pytest.fixture
def cache_da_org(tmp_path, monkeypatch):
    monkeypatch.setattr(reserva_fotmob.opcoes, "CACHE_DA_API", tmp_path)
    (tmp_path / "BSA_2025.json").write_text(json.dumps({"matches": [
        {"homeTeam": {"name": "CA Mineiro"}, "awayTeam": {"name": "CR Flamengo"}},
    ]}), encoding="utf-8")
    monkeypatch.setattr(fotmob, "temporada", lambda *_a, **_k: _dados_fotmob())
    return tmp_path


@pytest.mark.usefixtures("cache_da_org")
def test_reserva_traduz_os_nomes_para_os_da_football_data():
    resposta = reserva_fotmob.temporada("BSA", 2026)
    partida = resposta["matches"][0]
    assert partida["homeTeam"]["name"] == "CA Mineiro"
    assert partida["awayTeam"]["name"] == "CR Flamengo"
    assert partida["score"]["fullTime"] == {"home": 2, "away": 1}
    assert resposta["competition"]["name"] == "Campeonato Brasileiro Série A"


@pytest.mark.usefixtures("cache_da_org")
def test_temporada_que_nao_existe_no_fotmob_e_erro():
    with pytest.raises(fotmob.ErroDoFotmob):
        reserva_fotmob.temporada("BSA", 1999)


@pytest.mark.usefixtures("cache_da_org")
def test_pipeline_usa_a_reserva_so_quando_a_org_falha(monkeypatch):
    def org_fora(*_a):
        raise RuntimeError("503 do servidor")

    monkeypatch.setattr(principais.api, "buscar_temporada", org_fora)
    resposta, do_disco = principais._temporada_com_reserva("BSA", 2026, False)
    assert do_disco is False
    assert resposta["matches"][0]["homeTeam"]["name"] == "CA Mineiro"

    da_org = {"matches": [{"homeTeam": {"name": "CA Mineiro"},
                           "awayTeam": {"name": "Remo FC"}}]}
    monkeypatch.setattr(principais.api, "buscar_temporada",
                        lambda *_a: (da_org, False))
    resposta, _ = principais._temporada_com_reserva("BSA", 2026, False)
    assert resposta is da_org
    # Resposta boa da temporada atual: os nomes ficam guardados para a reserva.
    assert "Remo FC" in reserva_fotmob.nossos_nomes("BSA")


def test_se_a_reserva_tambem_falha_segue_o_erro_original(monkeypatch):
    def org_fora(*_a):
        raise RuntimeError("503 do servidor")

    def fotmob_fora(*_a, **_k):
        raise fotmob.ErroDoFotmob("FotMob fora")

    monkeypatch.setattr(principais.api, "buscar_temporada", org_fora)
    monkeypatch.setattr(reserva_fotmob, "temporada", fotmob_fora)
    with pytest.raises(RuntimeError, match="503"):
        principais._temporada_com_reserva("BSA", 2026, False)


def test_competicao_sem_par_no_fotmob_nao_tem_reserva(monkeypatch):
    def org_fora(*_a):
        raise RuntimeError("404")

    monkeypatch.setattr(principais.api, "buscar_temporada", org_fora)
    with pytest.raises(RuntimeError):
        principais._temporada_com_reserva("XYZ", 2026, False)


def test_nomes_da_temporada_atual_ficam_guardados_para_a_reserva(cache_da_org):
    reserva_fotmob.lembrar_nomes("BSA", {"matches": [
        {"homeTeam": {"name": "Chapecoense AF"}, "awayTeam": {"name": "CR Flamengo"}},
    ]})
    assert "Chapecoense AF" in reserva_fotmob.nossos_nomes("BSA")
    assert (cache_da_org / "nomes_BSA.json").exists()
