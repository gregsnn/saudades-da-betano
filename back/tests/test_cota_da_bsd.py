"""A cota de pedidos do ao vivo e a pausa quando a BSD pede para parar."""

from datetime import UTC, datetime

import pytest

from fontes.fonte_bsd import rede
from nucleo import opcoes
from servidor.cota_da_bsd import COTA_GUARDADA, Cota


def test_cota_segura_o_minuto_e_libera_depois():
    agora = [0.0]
    cota = Cota(por_minuto=3, relogio=lambda: agora[0])
    assert [cota.usar() for _ in range(4)] == [True, True, True, False]
    cota.registrar()                       # o relogio do placar vai mesmo assim
    assert cota.usados() == 4
    agora[0] = 61.0
    assert cota.usar() and cota.usados() == 1


def test_os_lances_param_quando_a_cota_do_dia_esta_no_fim(monkeypatch):
    cota = Cota(por_minuto=3, relogio=lambda: 0.0)
    assert cota.usar(2) and not cota.usar(2)       # dois pedidos por jogo
    monkeypatch.setattr(rede, "_restam", (datetime.now(UTC).date(), COTA_GUARDADA))
    assert not Cota().usar()


def test_403_ou_429_param_a_bsd_por_um_tempo(monkeypatch):
    class Resposta:
        status_code = 429
        headers = {"Ratelimit": '"football";r=0;t=26956'}

    pedidos = []
    monkeypatch.setattr(rede, "PAUSA", 0)
    monkeypatch.setattr(rede, "_restam", None)
    monkeypatch.setattr(opcoes, "CHAVE_DA_BSD", "x")
    monkeypatch.setattr(rede, "_parado_ate", 0.0)
    monkeypatch.setattr(rede.sessao, "get",
                        lambda *a, **_k: pedidos.append(a) or Resposta())
    with pytest.raises(rede.ErroDaBsd, match="429"):
        rede.buscar("/events/1/")
    assert rede.parado() > 14 * 60
    with pytest.raises(rede.ErroDaBsd, match="pausa"):
        rede.buscar("/events/1/")
    assert len(pedidos) == 1               # o segundo nem saiu
    assert not rede.cabem(0)               # e a cota do dia acabou
