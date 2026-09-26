"""
A terceira fonte (FotMob) traduzida para o formato do projeto.

O que mais importa testar aqui:

  * cada status do FotMob vira o status certo da football-data.org
    (encerrado, marcado, rolando, intervalo, adiado)
  * o placar sai do scoreStr quando os campos de gol nao vem
  * o minuto ao vivo ("45+2'") chega no formato que o acompanhamento le
  * os ids nao colidem com os das outras fontes
  * sem arquivo de ligas, a fonte fica desligada - nada de rede
"""
from datetime import date

import pytest

import acompanhar
from fontes import fonte_fotmob as fotmob
from modelo.acompanhamento import Acompanhamento


def _bruta(status, **extra):
    return {
        "id": "5190736", "round": "30",
        "home": {"name": "Náutico", "shortName": "Náutico", "id": "2369",
                 **extra.get("casa", {})},
        "away": {"name": "Sport Recife", "id": "6305", **extra.get("fora", {})},
        "status": {"utcTime": "2026-09-26T19:30:00.000Z", **status},
    }


def test_encerrado_com_placar_do_scorestr():
    p = fotmob.como_partida(
        _bruta({"finished": True, "started": True, "scoreStr": "2 - 1"}),
        "FM8814", "Série B", "BRA",
    )
    assert p["status"] == "FINISHED"
    assert p["score"]["fullTime"] == {"home": 2, "away": 1}
    assert p["utcDate"] == "2026-09-26T19:30:00Z"
    assert p["matchday"] == 30
    assert p["competition"] == {"name": "Série B", "code": "FM8814"}
    assert p["homeTeam"]["name"] == "Náutico"


def test_ids_do_fotmob_nao_colidem_com_as_outras_fontes():
    p = fotmob.como_partida(_bruta({"started": False}), "FM8814", "Série B", "BRA")
    assert p["id"] == fotmob.BASE_ID + 5190736
    assert fotmob.e_do_fotmob(p["id"])
    assert not fotmob.e_do_fotmob(537_812)        # football-data.org
    assert not fotmob.e_do_fotmob(900_000_123)    # planilhas


@pytest.mark.parametrize("status, esperado", [
    ({"started": False}, "TIMED"),
    ({"started": True, "liveTime": {"short": "34'"}}, "IN_PLAY"),
    ({"started": True, "reason": {"short": "HT"}}, "PAUSED"),
    ({"cancelled": True, "reason": {"short": "PP"}}, "POSTPONED"),
    ({"cancelled": True}, "CANCELLED"),
])
def test_status(status, esperado):
    p = fotmob.como_partida(_bruta(status), "FM8814", "Série B", "BRA")
    assert p["status"] == esperado


def test_ao_vivo_traz_placar_e_minuto_com_acrescimo():
    p = fotmob.como_partida(
        _bruta({"started": True, "liveTime": {"short": "45+2'"}},
               casa={"score": 1}, fora={"score": 0}),
        "FM8814", "Série B", "BRA",
    )
    assert p["score"]["fullTime"] == {"home": 1, "away": 0}
    assert p["minute"] == 45
    assert p["injuryTime"] == 2


def test_encerrado_sem_placar_e_descartado():
    assert fotmob.como_partida(
        _bruta({"finished": True}), "FM8814", "Série B", "BRA"
    ) is None


def test_arquivo_de_ligas(tmp_path):
    arquivo = tmp_path / "ligas.txt"
    arquivo.write_text(
        "# comentario\n8814    Brasileirão Série B\n\n# 130 MLS\n8971\n",
        encoding="utf-8",
    )
    assert fotmob.ler_ligas_escolhidas(arquivo) == [
        (8814, "Brasileirão Série B"), (8971, "FotMob 8971"),
    ]
    assert fotmob.ler_ligas_escolhidas(tmp_path / "nao_existe.txt") == []


def test_temporada_encerrada_vem_do_cache_sem_rede(tmp_path, monkeypatch):
    monkeypatch.setattr(fotmob.opcoes, "CACHE_DO_FOTMOB", tmp_path)
    (tmp_path / "8814_2025.json").write_text('{"details": {"selectedSeason": "2025"}}',
                                             encoding="utf-8")

    def sem_rede(*_a, **_k):
        raise AssertionError("nao deveria ir a rede")

    monkeypatch.setattr(fotmob, "_buscar", sem_rede)
    dados = fotmob.temporada(8814, "2025", encerrada=True)
    assert dados["details"]["selectedSeason"] == "2025"


def test_monitor_nao_pergunta_ao_fotmob_sem_ligas(monkeypatch, tmp_path):
    monkeypatch.setattr(fotmob.opcoes, "ARQUIVO_LIGAS_FOTMOB", tmp_path / "x.txt")
    monkeypatch.setattr(fotmob, "jogos_do_dia", lambda *_a: pytest.fail("rede"))
    assert acompanhar._do_fotmob(Acompanhamento(), None) == []


def test_monitor_para_de_perguntar_quando_os_jogos_do_fotmob_acabaram(monkeypatch):
    monkeypatch.setattr(fotmob, "ler_ligas_escolhidas", lambda: [(8814, "Série B")])
    monkeypatch.setattr(acompanhar.banco, "dias_com_jogo_a_conferir",
                        lambda *_a, **_k: [date(2026, 9, 26)])
    monkeypatch.setattr(fotmob, "jogos_do_dia", lambda *_a: pytest.fail("rede"))
    a = Acompanhamento({str(fotmob.BASE_ID + 1): {"fase": "fim"}})
    assert acompanhar._do_fotmob(a, None) == []
