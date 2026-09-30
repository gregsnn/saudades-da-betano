"""
buscar_temporada: cache de resultado, e o cache do 404.

Sem rede - `buscar` e sempre substituido. O que importa aqui e o bug real:
torneio de selecao (Copa do Mundo, Eurocopa) so acontece de 4 em 4 anos, e
sem cachear o 404 de uma temporada passada que nao existe, `SEASONS_BACK`
fazia toda execucao pagar de novo a mesma requisicao fadada a falhar.
"""
import json

import pytest

from fontes import fonte_football_data_org as api
from nucleo import opcoes

# Uma partida no formato da API (fontes/contratos.Partida).
PARTIDA = {
    "id": 1, "utcDate": "2024-09-20T14:00:00Z", "status": "FINISHED",
    "competition": {"name": "Premier League", "code": "PL"},
    "homeTeam": {"id": 57, "name": "Arsenal FC"},
    "awayTeam": {"id": 61, "name": "Chelsea FC"},
    "score": {"fullTime": {"home": 2, "away": 1}},
}

def test_temporada_passada_com_404_fica_em_cache_vazio(tmp_path, monkeypatch):
    monkeypatch.setattr(opcoes, "CACHE_DA_API", tmp_path)
    monkeypatch.setattr(
        api, "buscar",
        lambda *_a, **_k: (_ for _ in ()).throw(api.ErroDeUmaCompeticao("404")),
    )

    resposta, do_disco = api.buscar_temporada("WC", 2024, pode_ficar_em_cache=True)

    assert resposta == {"matches": []}
    assert do_disco is False
    destino = tmp_path / "WC_2024.json"
    assert destino.exists()
    assert json.loads(destino.read_text(encoding="utf-8")) == {"matches": []}


def test_segunda_chamada_nao_bate_na_rede_de_novo(tmp_path, monkeypatch):
    monkeypatch.setattr(opcoes, "CACHE_DA_API", tmp_path)
    monkeypatch.setattr(
        api, "buscar",
        lambda *_a, **_k: (_ for _ in ()).throw(api.ErroDeUmaCompeticao("404")),
    )
    api.buscar_temporada("WC", 2024, pode_ficar_em_cache=True)

    monkeypatch.setattr(
        api, "buscar",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("bateu na rede")),
    )
    resposta, do_disco = api.buscar_temporada("WC", 2024, pode_ficar_em_cache=True)

    assert resposta == {"matches": []}
    assert do_disco is True


def test_temporada_atual_com_404_nao_fica_em_cache_e_propaga(tmp_path, monkeypatch):
    """
    Um 404 na temporada atual costuma ser codigo errado em leagues.txt, nao
    um torneio que nao aconteceu naquele ano - essa falha tem que continuar
    aparecendo, nunca virar cache silencioso.
    """
    monkeypatch.setattr(opcoes, "CACHE_DA_API", tmp_path)
    monkeypatch.setattr(
        api, "buscar",
        lambda *_a, **_k: (_ for _ in ()).throw(api.ErroDeUmaCompeticao("404")),
    )

    with pytest.raises(api.ErroDeUmaCompeticao):
        api.buscar_temporada("PL", 2026, pode_ficar_em_cache=False)

    assert not (tmp_path / "PL_2026.json").exists()


def test_erro_que_interrompe_tudo_nao_e_confundido_com_404(tmp_path, monkeypatch):
    """Cota estourada ou chave invalida tem que derrubar a execucao, nunca
    virar um cache vazio silencioso."""
    monkeypatch.setattr(opcoes, "CACHE_DA_API", tmp_path)
    monkeypatch.setattr(
        api, "buscar",
        lambda *_a, **_k: (_ for _ in ()).throw(api.ErroQueInterrompeTudo("429")),
    )

    with pytest.raises(api.ErroQueInterrompeTudo):
        api.buscar_temporada("WC", 2024, pode_ficar_em_cache=True)

    assert not (tmp_path / "WC_2024.json").exists()


def test_sucesso_de_temporada_passada_continua_em_cache(tmp_path, monkeypatch):
    """Regressao: o cache do sucesso nao pode ter sido afetado pelo cache
    novo do 404."""
    monkeypatch.setattr(opcoes, "CACHE_DA_API", tmp_path)
    monkeypatch.setattr(api, "buscar", lambda *_a, **_k: {"matches": [PARTIDA]})

    resposta, do_disco = api.buscar_temporada("PL", 2024, pode_ficar_em_cache=True)
    assert resposta == {"matches": [PARTIDA]}
    assert do_disco is False

    monkeypatch.setattr(
        api, "buscar",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("bateu na rede")),
    )
    resposta2, do_disco2 = api.buscar_temporada("PL", 2024, pode_ficar_em_cache=True)
    assert resposta2 == {"matches": [PARTIDA]}
    assert do_disco2 is True


# --------------------------------------------------------------------------
# Temporada em andamento: so pede de novo se algum jogo pode ter mudado
# --------------------------------------------------------------------------

from datetime import UTC, datetime, timedelta  # noqa: E402

AGORA = datetime(2026, 9, 26, 22, 0, tzinfo=UTC)


def _jogo(status, horas_a_partir_de_agora):
    quando = AGORA + timedelta(hours=horas_a_partir_de_agora)
    return {"status": status, "utcDate": quando.isoformat().replace("+00:00", "Z")}


def test_sem_jogo_desde_a_ultima_busca_a_copia_vale():
    resposta = {"matches": [_jogo("FINISHED", -30), _jogo("TIMED", 20)]}
    assert api.temporada_atual_ainda_vale(resposta, AGORA - timedelta(hours=3), AGORA)


def test_jogo_que_ja_devia_ter_comecado_pede_de_novo():
    # Marcado para uma hora atras e, na copia, ainda "por jogar": mudou.
    resposta = {"matches": [_jogo("TIMED", -1)]}
    vale = api.temporada_atual_ainda_vale
    assert not vale(resposta, AGORA - timedelta(hours=3), AGORA)


def test_jogo_rolando_na_copia_pede_de_novo():
    resposta = {"matches": [_jogo("IN_PLAY", -0.5)]}
    vale = api.temporada_atual_ainda_vale
    assert not vale(resposta, AGORA - timedelta(hours=1), AGORA)


def test_torneio_encerrado_vale_ate_24_horas():
    resposta = {"matches": [_jogo("FINISHED", -2000)]}
    assert api.temporada_atual_ainda_vale(resposta, AGORA - timedelta(hours=23), AGORA)
    vale = api.temporada_atual_ainda_vale
    assert not vale(resposta, AGORA - timedelta(hours=25), AGORA)


def test_jogo_adiado_nao_pede_de_novo():
    resposta = {"matches": [_jogo("POSTPONED", -5)]}
    assert api.temporada_atual_ainda_vale(resposta, AGORA - timedelta(hours=3), AGORA)


def test_temporada_atual_reaproveita_do_disco(tmp_path, monkeypatch):
    monkeypatch.setattr(opcoes, "CACHE_DA_API", tmp_path)
    pedidos = []

    def buscar(*_a, **_k):
        pedidos.append(1)
        futuro = (datetime.now(UTC) + timedelta(days=3)).isoformat()
        return {"matches": [{"status": "TIMED", "utcDate": futuro}]}

    monkeypatch.setattr(api, "buscar", buscar)
    _, do_disco = api.buscar_temporada("PL", 2026, pode_ficar_em_cache=False)
    assert not do_disco
    _, do_disco = api.buscar_temporada("PL", 2026, pode_ficar_em_cache=False)
    assert do_disco and len(pedidos) == 1
