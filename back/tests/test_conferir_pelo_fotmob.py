"""
Os numeros do jogo das ligas das planilhas, pelo FotMob (11/10/2026): a
football-data.co.uk parou de atualizar a temporada 2026/27 em 20/09 e 62
bilhetes de 9 e 10/10 ficaram abertos esperando chutes, defesas e cartoes.
"""

from coleta.do_fotmob import historico
from fontes import fonte_fotmob as fotmob
from fontes import pares_fotmob


def _resultado(fixture_id, liga, casa="A", fora="B"):
    return {"fixture_id": fixture_id, "league": liga, "date": "2026-10-10T14:00:00Z",
            "home": casa, "away": fora, "home_goals": 2, "away_goals": 1}


def _resumo():
    return {"versao": fotmob.VERSAO_DO_RESUMO, "lances": [],
            "estatisticas": {"chutes": [10, 8],
                             **{f"n{i}": [i, i] for i in range(10)}},
            "escalacao": None}


def test_as_ligas_das_planilhas_pedem_detalhe_so_para_conferir():
    assert "Premier League" in historico.LIGAS_DAS_PLANILHAS_COM_DETALHES
    assert "Campeonato Turco" in historico.LIGAS_DAS_PLANILHAS_COM_DETALHES
    # A do Brasileirao ja tinha, e nao duplica.
    assert "Campeonato Brasileiro Série A" not in (
        historico.LIGAS_DAS_PLANILHAS_COM_DETALHES)


def test_jogo_da_premier_pega_o_detalhe_pelo_par_no_fotmob(monkeypatch):
    chamadas = []

    def ids(jogos, liga):
        chamadas.append(liga)
        return {j["fixture_id"]: 777 for j in jogos}

    monkeypatch.setattr(pares_fotmob, "ids_dos_jogos", ids)
    monkeypatch.setattr(fotmob, "detalhes_em_cache", lambda _id: _resumo())

    saida = historico.detalhes_dos_encerrados(
        [_resultado(558588, "Premier League"), _resultado(9, "Liga que nao tem par")],
        [558588, 9])

    assert saida[558588]["estatisticas"]["chutes"] == [10, 8]
    assert 9 not in saida
    assert chamadas == ["Premier League"]          # so a liga com jogo pendente


def test_a_liga_da_planilha_nao_entra_no_historico_de_cartoes_e_escanteios(
        monkeypatch):
    """Entrar la contaria o jogo duas vezes quando a planilha voltar."""
    monkeypatch.setattr(
        pares_fotmob, "ids_dos_jogos",
        lambda jogos, _liga: {j["fixture_id"]: 777 for j in jogos})
    monkeypatch.setattr(fotmob, "detalhes_em_cache", lambda _id: _resumo())

    ids = historico._ids_no_fotmob([_resultado(558588, "Premier League")])

    assert ids == {}


def test_pagina_guardada_cedo_com_poucos_numeros_e_baixada_de_novo(monkeypatch):
    """O FotMob publica faltas, defesas e cartoes horas depois do apito."""
    monkeypatch.setattr(
        pares_fotmob, "ids_dos_jogos",
        lambda jogos, _liga: {j["fixture_id"]: 777 for j in jogos})
    cedo = {**_resumo(), "estatisticas": {"chutes": [10, 8]}}
    monkeypatch.setattr(fotmob, "detalhes_em_cache", lambda _id: cedo)
    refeitos = []

    def detalhes(id_fotmob, refazer=False):
        refeitos.append((id_fotmob, refazer))
        return _resumo()

    monkeypatch.setattr(fotmob, "detalhes", detalhes)

    saida = historico.detalhes_dos_encerrados(
        [_resultado(558588, "Premier League")], [558588])

    assert refeitos == [(777, True)]
    assert len(saida[558588]["estatisticas"]) > 10
