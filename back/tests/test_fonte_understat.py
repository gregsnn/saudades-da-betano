"""
Gols esperados.

Sem rede: tudo aqui parte de um JSON montado a mao no formato que a fonte
usa. O que se testa e a remontagem das partidas, que e onde esse tipo de
integracao erra em silencio - um jogo perdido nao levanta excecao nenhuma,
so some. Tambem testa o cache de `baixar`: a temporada em andamento tinha o
mesmo bug que a football-data.co.uk - uma vez escrito, o cache nunca
revalidava, mesmo a temporada ganhando jogo novo toda rodada.
"""
import os
import time
from datetime import date

import pytest

from fontes import fonte_understat as xg


def _json(jogos, times=None, profundidade=None):
    """
    Monta o JSON no formato da fonte: lista de jogos mais ficha por time.

    `jogos` = (id_casa, nome_casa, id_fora, nome_fora, gols_c, gols_f,
               xg_com_penalti_c, xg_com_penalti_f, quando)
    `times` = {(id_time, quando): (npxG, npxGA)} para o historico por time.
    `profundidade` = {(id_time, quando): (deep, deep_allowed)}, opcional.
    """
    times = times or {}
    profundidade = profundidade or {}
    fichas = {}
    for id_casa, nome_casa, id_fora, nome_fora, *_resto, quando in jogos:
        for id_time, nome in ((id_casa, nome_casa), (id_fora, nome_fora)):
            ficha = fichas.setdefault(
                id_time, {"id": id_time, "title": nome, "history": []}
            )
            if (id_time, quando) in times:
                npxg, npxga = times[(id_time, quando)]
                entrada = {"date": quando, "npxG": npxg, "npxGA": npxga}
                if (id_time, quando) in profundidade:
                    deep, deep_allowed = profundidade[(id_time, quando)]
                    entrada["deep"] = deep
                    entrada["deep_allowed"] = deep_allowed
                ficha["history"].append(entrada)
    return {
        "teams": fichas,
        "players": [],
        "dates": [
            {
                "id": str(i), "isResult": True,
                "h": {"id": c, "title": nc}, "a": {"id": f, "title": nf},
                "goals": {"h": str(gc), "a": str(gf)},
                "xG": {"h": str(xc), "a": str(xf)},
                "datetime": quando,
                "forecast": {"w": "0.5", "d": "0.3", "l": "0.2"},
            }
            for i, (c, nc, f, nf, gc, gf, xc, xf, quando) in enumerate(jogos)
        ],
    }


JOGO = ("1", "Arsenal", "2", "Chelsea", 2, 1, 1.9, 1.2,
        "2026-08-15 15:00:00")


def test_remonta_a_partida_com_os_dois_times():
    p = xg._partidas_do_json(_json([JOGO]), "EPL")
    assert len(p) == 1
    assert p[0]["casa"] == "Arsenal"
    assert p[0]["fora"] == "Chelsea"
    assert p[0]["gols_casa"] == 2
    assert p[0]["gols_fora"] == 1
    assert p[0]["data"] == date(2026, 8, 15)
    assert p[0]["liga"] == "Premier League"


def test_prefere_o_xg_sem_penalti():
    """
    Penalti vale ~0,76 de xG e diz pouco sobre o jogo criado.

    A lista de jogos traz o xG com penalti; o historico por time traz o sem.
    Quando os dois existem, vale o sem.
    """
    dados = _json([JOGO], times={("1", "2026-08-15 15:00:00"): (1.1, 0.9)})
    p = xg._partidas_do_json(dados, "EPL")[0]
    assert p["xg_casa"] == 1.1
    assert p["xg_fora"] == 0.9
    assert p["com_penalti"] is False


def test_sem_historico_do_time_usa_o_xg_que_existe():
    p = xg._partidas_do_json(_json([JOGO]), "EPL")[0]
    assert p["xg_casa"] == pytest.approx(1.9)
    assert p["com_penalti"] is True


def test_jogos_no_mesmo_minuto_nao_se_perdem():
    """
    Sabado as 15h na Inglaterra sao cinco jogos comecando juntos.

    A primeira versao deste modulo agrupava por horario e perdia 30% das
    partidas por causa disso - sem erro nenhum, so sumiam.
    """
    quando = "2026-08-15 15:00:00"
    jogos = [
        ("1", "Arsenal", "2", "Chelsea", 2, 1, 1.9, 1.2, quando),
        ("3", "Everton", "4", "Fulham", 0, 0, 0.8, 0.7, quando),
        ("5", "Leeds", "6", "Brentford", 1, 3, 1.1, 2.4, quando),
    ]
    p = xg._partidas_do_json(_json(jogos), "EPL")
    assert len(p) == 3
    assert {x["casa"] for x in p} == {"Arsenal", "Everton", "Leeds"}


def test_jogo_que_ainda_nao_aconteceu_fica_de_fora():
    dados = _json([JOGO])
    dados["dates"][0]["isResult"] = False
    assert xg._partidas_do_json(dados, "EPL") == []


def test_guarda_o_palpite_da_fonte_separado():
    """
    O palpite do Understat vem junto, mas nao entra em conta nenhuma.

    Ele e calculado a partir do xG da propria partida - correlaciona 0,94
    com um Poisson feito daquele xG -, ou seja, ja viu o jogo acontecer.
    Fica guardado como curiosidade, nunca como previsao.
    """
    p = xg._partidas_do_json(_json([JOGO]), "EPL")[0]
    assert p["deles"] == {"casa": 0.5, "empate": 0.3, "fora": 0.2}


def test_extrai_profundidade_dos_dois_lados():
    """
    deep_fora vem do deep_allowed do mandante, nao do historico do
    visitante - o mesmo atalho ja usado para o xG, aplicado aqui.
    """
    dados = _json(
        [JOGO],
        times={("1", "2026-08-15 15:00:00"): (1.1, 0.9)},
        profundidade={("1", "2026-08-15 15:00:00"): (7, 4)},
    )
    p = xg._partidas_do_json(dados, "EPL")[0]
    assert p["deep_casa"] == 7
    assert p["deep_fora"] == 4


def test_sem_profundidade_fica_none():
    p = xg._partidas_do_json(_json([JOGO]), "EPL")[0]
    assert p["deep_casa"] is None
    assert p["deep_fora"] is None


def test_partidas_saem_em_ordem_de_data(monkeypatch):
    jogos = [
        ("1", "A", "2", "B", 1, 0, 1.0, 0.5, "2026-09-01 15:00:00"),
        ("3", "C", "4", "D", 2, 2, 1.5, 1.5, "2026-08-01 15:00:00"),
    ]
    monkeypatch.setattr(xg, "baixar", lambda *_: _json(jogos))
    monkeypatch.setattr(xg, "LIGAS", {"EPL": "Premier League"})
    p = xg.carregar(anos=(2026,))
    assert [x["data"].month for x in p] == [8, 9]


# --------------------------------------------------------------------------
# baixar: cache eterno so serve para temporada encerrada
# --------------------------------------------------------------------------


def _tornar_velho(caminho, horas):
    marca = time.time() - horas * 3600
    os.utime(caminho, (marca, marca))


def test_temporada_passada_nunca_revalida(tmp_path, monkeypatch):
    monkeypatch.setattr(xg, "CACHE", tmp_path)
    monkeypatch.setattr(xg.opcoes, "TEMPORADA_ATUAL", 2026)
    arquivo = tmp_path / "EPL_2023.json"
    arquivo.write_text('{"antigo": true}', encoding="utf-8")
    _tornar_velho(arquivo, horas=1000)

    monkeypatch.setattr(
        xg.requests, "get",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("bateu na rede")),
    )

    assert xg.baixar("EPL", 2023) == {"antigo": True}


def test_temporada_atual_com_cache_fresco_nao_revalida(tmp_path, monkeypatch):
    monkeypatch.setattr(xg, "CACHE", tmp_path)
    monkeypatch.setattr(xg.opcoes, "TEMPORADA_ATUAL", 2026)
    arquivo = tmp_path / "EPL_2026.json"
    arquivo.write_text('{"de_agora": true}', encoding="utf-8")  # mtime = agora

    monkeypatch.setattr(
        xg.requests, "get",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("bateu na rede")),
    )

    assert xg.baixar("EPL", 2026) == {"de_agora": True}


def test_temporada_atual_com_cache_velho_busca_de_novo(tmp_path, monkeypatch):
    monkeypatch.setattr(xg, "CACHE", tmp_path)
    monkeypatch.setattr(xg.opcoes, "TEMPORADA_ATUAL", 2026)
    arquivo = tmp_path / "EPL_2026.json"
    arquivo.write_text('{"antigo": true}', encoding="utf-8")
    _tornar_velho(arquivo, horas=21)

    class RespostaFalsa:
        def raise_for_status(self):
            pass

        def json(self):
            return {"novo": True}

    monkeypatch.setattr(xg.requests, "get", lambda *_a, **_k: RespostaFalsa())
    monkeypatch.setattr(xg.time, "sleep", lambda *_: None)

    assert xg.baixar("EPL", 2026) == {"novo": True}
    assert arquivo.read_text(encoding="utf-8") == '{"novo": true}'
