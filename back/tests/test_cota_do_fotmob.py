"""A cota de pedidos ao FotMob por minuto e a pausa quando ele pede para parar."""

import pytest

from fontes.fonte_fotmob import rede
from servidor.cota_do_fotmob import Cota


def test_cota_segura_o_minuto_e_libera_depois():
    agora = [0.0]
    cota = Cota(por_minuto=3, relogio=lambda: agora[0])
    assert [cota.usar() for _ in range(4)] == [True, True, True, False]
    cota.registrar()                       # o relogio do placar vai mesmo assim
    assert cota.usados() == 4
    agora[0] = 61.0
    assert cota.usar() and cota.usados() == 1


def test_403_ou_429_param_o_fotmob_por_um_tempo(monkeypatch):
    class Resposta:
        status_code = 429

    pedidos = []
    monkeypatch.setattr(rede, "PAUSA", 0)
    monkeypatch.setattr(rede, "_parado_ate", 0.0)
    monkeypatch.setattr(rede.sessao, "get",
                        lambda *a, **_k: pedidos.append(a) or Resposta())
    with pytest.raises(rede.ErroDoFotmob, match="429"):
        rede.buscar("/matchDetails")
    assert rede.parado() > 14 * 60
    with pytest.raises(rede.ErroDoFotmob, match="pausa"):
        rede.buscar("/matchDetails")
    assert len(pedidos) == 1               # o segundo nem saiu
