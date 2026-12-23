"""O placar da BSD por cima das outras leituras e o relogio que anda."""

from datetime import UTC, datetime, timedelta

import pytest

from fontes import fonte_bsd as bsd
from fontes import pares_bsd
from fontes.fonte_bsd import rede
from modelo.acompanhamento import Acompanhamento, minuto_corrido
from nucleo import opcoes
from servidor import ao_vivo, leitura_ao_vivo, placar_ao_vivo

INICIO = datetime(2026, 12, 26, 15, 0, tzinfo=UTC)
PREVISOES = {555: {"casa": "Arsenal FC", "fora": "Chelsea FC", "liga": "Premier League",
                   "data": "2026-12-26T15:00:00Z", "lambda_casa": 1.6,
                   "lambda_fora": 1.1}}


def aos(minutos):
    return INICIO + timedelta(minutes=minutos)


def _da_org(status="IN_PLAY", casa=0, fora=0):
    return {"id": 555, "utcDate": "2026-12-26T15:00:00Z", "status": status,
            "score": {"fullTime": {"home": casa, "away": fora},
                      "halfTime": {"home": None, "away": None}}}


def _viva(minuto=20, casa=1, status="inprogress", periodo="1st_half"):
    return {"id": 900, "home_team": "Arsenal", "away_team": "Chelsea",
            "event_date": "2026-12-26T15:00:00Z", "status": status, "period": periodo,
            "current_minute": minuto, "period_started_at": "2026-12-26T15:01:30Z",
            "home_score": casa, "away_score": 0}


@pytest.fixture
def placar(monkeypatch):
    """(o placar, a lista de jogos rolando na BSD, os pedidos feitos)."""
    na_bsd, pedidos = [_viva()], []
    monkeypatch.setattr(opcoes, "CHAVE_DA_BSD", "x")
    monkeypatch.setattr(rede, "_restam", None)
    monkeypatch.setattr(pares_bsd, "ids_dos_jogos", lambda *_a: {555: 900})
    monkeypatch.setattr(rede, "buscar", lambda caminho, *_a: (
        pedidos.append(caminho) or {"events": list(na_bsd)}))
    novo = placar_ao_vivo.PlacarDaBsd(placar_ao_vivo.ParesDaBsd())
    monkeypatch.setattr(leitura_ao_vivo, "PLACAR", novo)
    monkeypatch.setattr(ao_vivo, "PLACAR", novo)
    return novo, na_bsd, pedidos


def test_o_gol_da_bsd_chega_antes_do_da_football_data(placar):
    novo, _, pedidos = placar
    [p] = novo.aplicar([_da_org()], PREVISOES, aos(22))
    assert p["score"]["fullTime"] == {"home": 1, "away": 0}
    assert (p["minute"], p["inicioDoTempo"]) == (20, "2026-12-26T15:01:30Z")
    assert pedidos == ["/events/live/"]


def test_jogo_que_saiu_da_lista_segura_o_placar_e_pede_leitura_completa(placar):
    novo, na_bsd, _ = placar
    novo.aplicar([_da_org()], PREVISOES, aos(95))
    na_bsd.clear()
    # A outra fonte ainda nem viu o gol: ele nao some da tela.
    [p] = novo.aplicar([_da_org()], PREVISOES, aos(96))
    assert p["score"]["fullTime"]["home"] == 1 and novo.sumiu
    novo.aplicar([_da_org()], PREVISOES, aos(97))
    assert not novo.sumiu                    # so uma vez
    [p] = novo.aplicar([_da_org("FINISHED", 2)], PREVISOES, aos(98))
    assert (p["status"], p["score"]["fullTime"]["home"]) == ("FINISHED", 2)
    [p] = novo.aplicar([_da_org()], PREVISOES, aos(110))
    assert p["score"]["fullTime"]["home"] == 0      # velho demais para segurar


def test_bsd_fora_do_ar_segura_o_ultimo_placar(placar, monkeypatch):
    novo, _, _ = placar
    novo.aplicar([_da_org()], PREVISOES, aos(22))

    def fora(*_a):
        raise bsd.ErroDaBsd("500")

    monkeypatch.setattr(rede, "buscar", fora)
    [p] = novo.aplicar([_da_org()], PREVISOES, aos(23))
    assert p["score"]["fullTime"]["home"] == 1 and not novo.sumiu


def test_sem_jogo_na_hora_ou_com_a_cota_no_fim_nao_pede_nada(placar, monkeypatch):
    novo, _, pedidos = placar
    novo.aplicar([_da_org("TIMED")], PREVISOES, aos(-60))
    novo.aplicar([_da_org("FINISHED")], PREVISOES, aos(120))
    monkeypatch.setattr(rede, "_restam", (datetime.now(UTC).date(), 100))
    novo.aplicar([_da_org()], PREVISOES, aos(22))
    assert pedidos == []


def test_o_relogio_anda_pela_hora_em_que_o_tempo_comecou():
    inicio = "2026-12-26T15:01:30Z"
    assert minuto_corrido("1t", inicio, 20, aos(23.6)) == "22'"
    assert minuto_corrido("1t", inicio, 45, aos(49.6)) == "45+3'"
    assert minuto_corrido("2t", "2026-12-26T16:05:00Z", 60, aos(82)) == "62'"
    assert minuto_corrido("intervalo", inicio, 47, aos(50)) is None
    assert minuto_corrido("1t", None, 20, aos(23)) is None
    # No 2o tempo com a hora do 1o, ou com a leitura parada: fica o da fonte.
    assert minuto_corrido("2t", inicio, 46, aos(66)) is None


def test_o_minuto_do_gol_e_o_da_fonte_e_o_retrato_leva_o_inicio(placar):
    novo, _, _ = placar
    a = Acompanhamento()
    a.atualizar([_da_org("TIMED")], PREVISOES, {}, aos(-5))
    [p] = novo.aplicar([_da_org()], PREVISOES, aos(23))
    eventos = [e for _, e in a.atualizar([p], PREVISOES, {}, aos(23))]
    assert [(e["tipo"], e["minuto"]) for e in eventos] == [
        ("inicio", "20'"), ("gol_casa", "20'")]
    [jogo] = a.retrato(aos(23))["jogos"]
    assert (jogo["inicio_do_tempo"], jogo["minuto_jogado"]) == (
        "2026-12-26T15:01:30Z", 20)


def test_a_tela_recebe_o_relogio_de_agora(monkeypatch):
    agora = datetime.now(UTC)
    detalhes = ao_vivo.DetalhesDaBsd()
    monkeypatch.setattr(detalhes, "_precisa", lambda *_a: False)
    jogo = {"id": 555, "fase": "1t", "rolando": True, "minuto": "20'",
            "minuto_jogado": 20, "medias_extras": {}, "antes": {}, "agora": {},
            "inicio_do_tempo": (agora - timedelta(minutes=22, seconds=5)).isoformat()}
    [pronto] = detalhes.completar({"jogos": [jogo]})["jogos"]
    assert pronto["minuto"] == "22'" and "inicio_do_tempo" not in pronto
    assert jogo["minuto"] == "20'"           # o retrato guardado nao muda


def test_le_tudo_de_minuto_em_minuto_e_so_o_placar_no_meio(placar, monkeypatch):
    novo, _, _ = placar
    lidas = []
    monkeypatch.setattr(leitura_ao_vivo, "uma_leitura",
                        lambda *_a: lidas.append("tudo") or [_da_org()])
    monkeypatch.setattr(leitura_ao_vivo, "so_o_placar",
                        lambda _a, partidas, _b: lidas.append("placar") or partidas)
    monitor = ao_vivo.AoVivoSobDemanda()
    for segundos in (0, 20, 40, 60):
        monitor._partidas = monitor._partidas_de_agora(
            Acompanhamento(), INICIO + timedelta(seconds=segundos))
    assert lidas == ["tudo", "placar", "placar", "tudo"]
    novo.sumiu = True
    monitor._partidas_de_agora(Acompanhamento(), INICIO + timedelta(seconds=80))
    assert lidas[-1] == "tudo"
