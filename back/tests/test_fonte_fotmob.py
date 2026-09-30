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

from fontes import fonte_fotmob as fotmob
from modelo.acompanhamento import Acompanhamento
from nucleo import opcoes
from servidor import leitura_ao_vivo as acompanhar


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
    # Como o FotMob manda de verdade (26/09/2026): o HT vem no relogio.
    ({"started": True, "ongoing": True,
      "liveTime": {"short": "HT", "long": "Half-Time"}}, "PAUSED"),
    ({"started": True, "ongoing": True, "liveTime": {"short": "67’"}}, "IN_PLAY"),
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
    monkeypatch.setattr(opcoes, "CACHE_DO_FOTMOB", tmp_path)
    (tmp_path / "8814_2025.json").write_text('{"details": {"selectedSeason": "2025"}}',
                                             encoding="utf-8")

    def sem_rede(*_a, **_k):
        raise AssertionError("nao deveria ir a rede")

    monkeypatch.setattr(fotmob.rede, "buscar", sem_rede)
    dados = fotmob.temporada(8814, "2025", encerrada=True)
    assert dados["details"]["selectedSeason"] == "2025"


def test_monitor_nao_pergunta_ao_fotmob_sem_ligas(monkeypatch, tmp_path):
    monkeypatch.setattr(opcoes, "ARQUIVO_LIGAS_FOTMOB", tmp_path / "x.txt")
    monkeypatch.setattr(fotmob, "jogos_do_dia", lambda *_a: pytest.fail("rede"))
    assert acompanhar._do_fotmob(Acompanhamento(), None) == []


def test_monitor_para_de_perguntar_quando_os_jogos_do_fotmob_acabaram(monkeypatch):
    monkeypatch.setattr(fotmob, "ler_ligas_escolhidas", lambda: [(8814, "Série B")])
    monkeypatch.setattr(acompanhar.banco, "dias_com_jogo_a_conferir",
                        lambda *_a, **_k: [date(2026, 9, 26)])
    monkeypatch.setattr(fotmob, "jogos_do_dia", lambda *_a: pytest.fail("rede"))
    a = Acompanhamento({str(fotmob.BASE_ID + 1): {"fase": "fim"}})
    assert acompanhar._do_fotmob(a, None) == []


# --------------------------------------------------------------------------
# Detalhe do jogo: intervalo e cartoes
# --------------------------------------------------------------------------


def _pagina(eventos, stats=None, arbitro="Fulano"):
    return {"content": {
        "matchFacts": {"events": {"events": eventos},
                       "infoBox": {"Referee": {"text": arbitro},
                                   "Stadium": {"name": "Aflitos",
                                               "country": "Brazil"}}},
        "stats": {"Periods": {"All": {"stats": [{"stats": stats or []}]}}},
    }}


def test_detalhe_traz_intervalo_e_cartoes_por_tempo():
    eventos = [
        {"type": "Card", "time": 29, "isHome": True, "card": "Yellow"},
        {"type": "Goal", "time": 40, "isHome": True},
        {"type": "Card", "time": 45, "overloadTime": 2, "isHome": False,
         "card": "Yellow"},
        {"type": "Half", "time": 45, "halfStrShort": "HT",
         "homeScore": 1, "awayScore": 0},
        {"type": "Card", "time": 70, "isHome": False, "card": "YellowRed"},
        {"type": "Card", "time": 88, "isHome": True, "card": "Red"},
        {"type": "Half", "time": 90, "halfStrShort": "FT",
         "homeScore": 1, "awayScore": 0},
    ]
    stats = [{"key": "corners", "stats": [3, 7]}]
    r = fotmob.resumir_detalhes(_pagina(eventos, stats))
    assert r["intervalo"] == [1, 0]
    assert r["cartoes"]["casa"] == {"amarelos": 1, "vermelhos": 1,
                                    "amarelos_1t": 1, "vermelhos_1t": 0}
    # O amarelo dos 45+2 e do 1o tempo; o segundo amarelo conta como vermelho.
    assert r["cartoes"]["fora"] == {"amarelos": 1, "vermelhos": 1,
                                    "amarelos_1t": 1, "vermelhos_1t": 0}
    assert r["escanteios"] == [3, 7]
    assert r["arbitro"] == "Fulano"
    assert r["estadio"]["nome"] == "Aflitos"


def test_sem_evento_de_intervalo_nao_inventa_placar():
    assert fotmob.resumir_detalhes(_pagina([]))["intervalo"] is None


def test_pipeline_completa_o_intervalo_so_de_quem_precisa(monkeypatch):
    from coleta import do_fotmob

    pedido = []
    import banco

    monkeypatch.setattr(banco, "fixtures_com_mercados_pendentes",
                        lambda *_a, **_k: {fotmob.BASE_ID + 7})

    def detalhes(id_fotmob):
        pedido.append(id_fotmob)
        return {"intervalo": [0, 1], "arbitro": "Sicrano"}

    monkeypatch.setattr(fotmob, "detalhes", detalhes)
    linhas = [
        {"fixture_id": fotmob.BASE_ID + 7, "home_goals_ht": None},
        {"fixture_id": fotmob.BASE_ID + 8, "home_goals_ht": None},
    ]
    do_fotmob.completar_com_detalhes_do_fotmob(linhas)
    assert pedido == [7]
    assert (linhas[0]["home_goals_ht"], linhas[0]["away_goals_ht"]) == (0, 1)
    assert linhas[0]["referee"] == "Sicrano"
    assert linhas[1]["home_goals_ht"] is None


def test_detalhe_vira_linha_no_formato_das_planilhas():
    resultado = {"league": "Brasileirão Série B", "date": "2026-09-20T14:00:00Z",
                 "home": "Ponte Preta", "away": "CRB",
                 "home_goals": 1, "away_goals": 0}
    resumo = {"cartoes": {"casa": {"amarelos": 6, "vermelhos": 0},
                          "fora": {"amarelos": 1, "vermelhos": 1}},
              "escanteios": [3, 7], "chutes_no_gol": [3, 7], "arbitro": "Yuri"}
    linha = fotmob.linha_de_mercado(resultado, resumo)
    assert linha["liga"] == "Brasileirão Série B"
    assert linha["data"] == date(2026, 9, 20)
    assert (linha["amarelos_casa"], linha["amarelos_fora"]) == (6, 1)
    assert (linha["vermelhos_casa"], linha["vermelhos_fora"]) == (0, 1)
    assert (linha["escanteios_casa"], linha["escanteios_fora"]) == (3, 7)
    assert linha["arbitro"] == "Yuri"


def test_pipeline_busca_detalhe_so_do_que_falta_e_com_teto(monkeypatch):
    from coleta import do_fotmob

    monkeypatch.setattr(fotmob, "detalhes_em_cache",
                        lambda id_: {"cartoes": {}} if id_ == 1 else None)
    buscados = []

    def detalhes(id_):
        buscados.append(id_)
        return {"cartoes": {}}

    monkeypatch.setattr(fotmob, "detalhes", detalhes)
    # Jogo recente de verdade (de 5 dias atras): com data fixa, o teste
    # quebraria sozinho um mes depois, quando o jogo virasse historico.
    from datetime import date, timedelta

    recente = f"{date.today() - timedelta(days=5)}T14:00:00Z"
    resultados = [
        {"fixture_id": fotmob.BASE_ID + i, "league": "Série B",
         "date": recente, "home": "A", "away": "B",
         "home_goals": 1, "away_goals": 0}
        for i in (1, 2, 3, 4)
    ] + [{"fixture_id": 555, "league": "PL", "date": recente,
          "home": "C", "away": "D", "home_goals": 0, "away_goals": 0}]
    linhas = do_fotmob.linhas_de_mercado_do_fotmob(resultados, buscar_ate=2)
    assert buscados == [2, 3]
    assert len(linhas) == 3


def test_resumo_traz_o_xg_quando_a_liga_tem():
    def pagina(xg):
        stats = [{"key": "ShotsOnTarget", "stats": [5, 2]}]
        if xg:
            stats.append({"key": "expected_goals", "stats": xg})
        periodos = {"All": {"stats": [{"stats": stats}]}}
        return {"content": {"stats": {"Periods": periodos}}}

    assert fotmob.resumir_detalhes(pagina(["1.34", "0.72"]))["xg"] == [1.34, 0.72]
    # Liga sem xG no FotMob (Copa do Brasil, Uruguaio...): a chave existe,
    # vazia - e e isso que diz ao backfill que o jogo ja foi olhado.
    assert fotmob.resumir_detalhes(pagina(None))["xg"] is None


def test_temporada_atual_do_fotmob_so_e_pedida_de_novo_se_algo_mudou():
    from datetime import UTC, datetime, timedelta

    agora = datetime(2026, 9, 26, 22, 0, tzinfo=UTC)

    def temporada(*partidas):
        return {"fixtures": {"allMatches": list(partidas)}}

    def jogo(horas, **status):
        quando = (agora + timedelta(hours=horas)).isoformat().replace("+00:00", "Z")
        return {"status": {"utcTime": quando, **status}}

    vale = fotmob.temporada_atual_ainda_vale
    tres_horas = agora - timedelta(hours=3)
    # So jogo encerrado e jogo futuro: nada mudou.
    assert vale(temporada(jogo(-30, finished=True), jogo(20)), tres_horas, agora)
    # Jogo que ja devia ter comecado, ou rolando: pede de novo.
    assert not vale(temporada(jogo(-1)), tres_horas, agora)
    assert not vale(temporada(jogo(-0.5, started=True)), tres_horas, agora)
    # Adiado nao conta; copia de mais de 24 horas, sempre pede.
    assert vale(temporada(jogo(-5, cancelled=True)), tres_horas, agora)
    assert not vale(temporada(), agora - timedelta(hours=25), agora)


def test_temporada_atual_do_fotmob_reaproveita_do_disco(tmp_path, monkeypatch):
    monkeypatch.setattr(opcoes, "CACHE_DO_FOTMOB", tmp_path)
    monkeypatch.setattr(fotmob.temporadas, "_nesta_execucao", {})
    pedidos = []

    def buscar(*_a, **_k):
        pedidos.append(1)
        return {"details": {"selectedSeason": "2026"},
                "fixtures": {"allMatches": []}}

    monkeypatch.setattr(fotmob.rede, "buscar", buscar)
    fotmob.temporada(268)
    monkeypatch.setattr(fotmob.temporadas, "_nesta_execucao", {})   # outra execucao
    fotmob.temporada(268)
    assert len(pedidos) == 1


def test_minuto_com_marcas_invisiveis_e_acrescimo_escrito_como_96():
    # Como o FotMob mandou em 26/09/2026, com os jogos nos acrescimos: marcas
    # de direcao (U+200E) em volta do apostrofo, e 96 em vez de 90+6.
    texto = "96‎’‎"
    p = fotmob.como_partida(
        _bruta({"started": True, "liveTime": {"short": texto, "maxTime": 90}}),
        "FM8814", "Série B", "BRA",
    )
    assert (p["minute"], p["injuryTime"]) == (90, 6)
    # No meio do jogo, o minuto e o minuto.
    p = fotmob.como_partida(
        _bruta({"started": True, "liveTime": {"short": "67‎’‎", "maxTime": 90}}),
        "FM8814", "Série B", "BRA",
    )
    assert (p["minute"], p["injuryTime"]) == (67, None)


def test_xg_do_fotmob_so_nas_ligas_medidas(monkeypatch):
    from coleta import do_fotmob

    resumos = {10: {"xg": [1.4, 0.6]}, 20: {"xg": [2.1, 0.9]}, 30: {"xg": [0.5, 0.5]}}
    monkeypatch.setattr(fotmob, "detalhes_em_cache", lambda i: resumos.get(i))
    from fontes import pares_fotmob

    monkeypatch.setattr(
        pares_fotmob, "ids_dos_jogos",
        lambda jogos, _liga: {j["fixture_id"]: 20 for j in jogos},
    )
    base = fotmob.BASE_ID
    resultados = [
        # Serie B, do proprio FotMob: o id ja e o de la.
        {"fixture_id": base + 10, "league": "Brasileirão Série B",
         "date": "2026-09-20T19:00:00Z", "home": "Náutico", "away": "Sport"},
        # Eredivisie, da football-data.org: o id vem do pareamento.
        {"fixture_id": 555, "league": "Eredivisie",
         "date": "2026-09-20T15:00:00Z", "home": "Ajax", "away": "PSV"},
        # Premier League tem o xG do Understat: fica de fora daqui.
        {"fixture_id": base + 30, "league": "Premier League",
         "date": "2026-09-20T15:00:00Z", "home": "A", "away": "B"},
    ]
    partidas = do_fotmob.xg_do_fotmob(resultados, buscar_ate=0)
    assert {(p["liga"], p["casa"], p["xg_casa"]) for p in partidas} == {
        ("Brasileirão Série B", "Náutico", 1.4), ("Eredivisie", "Ajax", 2.1),
    }


def _pagina_ao_vivo(eventos, placar, estatisticas=()):
    return {
        "header": {"status": {"scoreStr": placar}},
        "content": {
            "matchFacts": {"events": {"events": eventos}},
            "stats": {"Periods": {"All": {"stats": [{"stats": [
                {"key": k, "stats": v} for k, v in estatisticas
            ]}]}}},
        },
    }


def test_ao_vivo_lances_em_ordem_com_placar_e_estatisticas():
    def cartao(minuto, casa, cor, nome, extra=None):
        return {"type": "Card", "time": minuto, "overloadTime": extra,
                "isHome": casa, "card": cor, "nameStr": nome}

    pagina = _pagina_ao_vivo([
        cartao(44, True, "Yellow", "Lozano"),
        {"type": "Goal", "time": 9, "isHome": False, "nameStr": "Suárez"},
        {"type": "Half", "time": 45},
        cartao(45, False, "YellowRed", "Angulo", extra=2),
    ], "0 - 1", [("corners", [2, 0]), ("BallPossesion", [56, 44]),
                 ("expected_goals", ["1.12", "0.40"])])
    r = fotmob.resumir_ao_vivo(pagina)
    assert [(x["minuto"], x["tipo"], x["lado"]) for x in r["lances"]] == [
        ("9'", "gol", "fora"), ("44'", "amarelo", "casa"),
        ("45+2'", "vermelho", "fora"),
    ]
    assert r["lances"][0]["placar"] == [0, 1]
    assert r["estatisticas"] == {
        "escanteios": [2, 0], "posse": [56, 44], "xg": [1.12, 0.4],
    }


def test_gol_contra_confere_com_o_placar_oficial():
    # O FotMob marcou o lado de quem chutou: montado ficaria 1x0, e o
    # oficial e 0x1.
    gol = {"type": "Goal", "time": 30, "isHome": True, "ownGoal": True,
           "nameStr": "Zagueiro"}
    (lance,) = fotmob.resumir_ao_vivo(_pagina_ao_vivo([gol], "0 - 1"))["lances"]
    assert (lance["tipo"], lance["lado"]) == ("gol_contra", "fora")
    assert lance["placar"] == [0, 1]


def _pagina_antes_do_jogo(tipo="predicted", titulares=True):
    def time(nome, fora):
        return {
            "name": nome, "formation": "4-4-2",
            "starters": (
                [{"name": f"{nome} {i}"} for i in range(11)] if titulares else []
            ),
            "unavailable": fora,
        }
    return {"content": {
        "matchFacts": {"infoBox": {
            "Referee": {"text": "Szymon Marciniak"},
            "Stadium": {"country": "Serbia"},
        }},
        "lineup": {
            "lineupType": tipo,
            "homeTeam": time("Serbia", []),
            "awayTeam": time("Netherlands", [
                {"name": "Jurriën Timber", "unavailability":
                 {"type": "injury", "expectedReturn": "Doubtful"}},
                {"name": "Donyell Malen", "unavailability":
                 {"type": "injury", "expectedReturn": "Early October 2026"}},
                {"name": "Fulano", "unavailability": {"type": "suspension"}},
            ]),
        },
    }}


def test_antes_do_jogo_traz_desfalques_e_escalacao():
    r = fotmob.resumir_antes_do_jogo(_pagina_antes_do_jogo())
    assert r["arbitro"] == "Szymon Marciniak"
    assert r["pais_do_estadio"] == "Serbia"
    assert r["desfalques"]["casa"] == []
    assert r["desfalques"]["fora"] == [
        {"jogador": "Jurriën Timber", "motivo": "lesao", "volta": "dúvida"},
        {"jogador": "Donyell Malen", "motivo": "lesao",
         "volta": "início de outubro 2026"},
        {"jogador": "Fulano", "motivo": "suspensao", "volta": None},
    ]
    assert r["escalacao"]["tipo"] == "provavel"
    assert r["escalacao"]["casa"]["formacao"] == "4-4-2"
    assert len(r["escalacao"]["fora"]["titulares"]) == 11


def test_sem_titulares_nao_ha_escalacao():
    # "standard" sem titulares: a oficial ainda nao saiu.
    r = fotmob.resumir_antes_do_jogo(_pagina_antes_do_jogo("standard", titulares=False))
    assert r["escalacao"] is None
    assert len(r["desfalques"]["fora"]) == 3


def test_pagina_sem_escalacao_nenhuma():
    r = fotmob.resumir_antes_do_jogo({"content": {}})
    assert r == {"arbitro": None, "pais_do_estadio": None,
                 "desfalques": {"casa": [], "fora": []}, "escalacao": None}


@pytest.mark.parametrize("ingles, portugues", [
    ("Doubtful", "dúvida"),
    ("Late September 2026", "fim de setembro 2026"),
    ("A few weeks", "algumas semanas"),
    ("About 1-2 weeks", "cerca de 1-2 semanas"),
    ("Out for season", "fora da temporada"),
    (None, None),
])
def test_previsao_de_volta_em_portugues(ingles, portugues):
    assert fotmob._previsao_de_volta(ingles) == portugues


@pytest.mark.parametrize("bruto, esperado", [
    ({"nameStr": "<TBD>", "player": {"name": "<TBD>"}}, ""),
    ({"nameStr": "TBD", "fullName": "Tony Kaltack"}, "Tony Kaltack"),
    ({"nameStr": "Maitere Tanerii"}, "Maitere Tanerii"),
    ({}, ""),
])
def test_nome_do_jogador_ignora_o_a_definir(bruto, esperado):
    assert fotmob._nome_do_jogador(bruto) == esperado


def test_historico_que_falta_e_completado_aos_poucos_do_mais_novo(monkeypatch):
    from coleta import do_fotmob

    buscados = []

    def detalhes(id_fotmob):
        buscados.append(id_fotmob)
        return {"cartoes": {}}

    monkeypatch.setattr(fotmob, "detalhes", detalhes)
    monkeypatch.setattr(fotmob, "detalhes_em_cache", lambda _id: None)
    resultados = [
        {"fixture_id": fotmob.BASE_ID + i, "league": "Campeonato Peruano",
         "date": f"2024-0{i}-10T20:00:00Z", "home": "A", "away": "B",
         "home_goals": 1, "away_goals": 0}
        for i in (1, 2, 3, 4)
    ]
    linhas = do_fotmob.linhas_de_mercado_do_fotmob(resultados, historico_ate=2)
    assert buscados == [4, 3]          # os dois mais novos, nesta execucao
    assert len(linhas) == 2


def test_jogos_de_agora_le_o_dia_anterior_de_madrugada_em_utc(monkeypatch):
    from datetime import UTC, date, datetime

    lidos = []
    monkeypatch.setattr(fotmob.jogos, "jogos_do_dia",
                        lambda dia, *_resto: lidos.append(dia) or [])
    fotmob.jogos_de_agora(datetime(2026, 9, 28, 1, 30, tzinfo=UTC), [])
    assert lidos == [date(2026, 9, 27), date(2026, 9, 28)]   # 22h30 em Brasilia
    lidos.clear()
    fotmob.jogos_de_agora(datetime(2026, 9, 28, 15, 0, tzinfo=UTC), [])
    assert lidos == [date(2026, 9, 28)]


def test_resumo_buscado_de_novo_guarda_os_numeros_do_flashscore(monkeypatch, tmp_path):
    import json

    monkeypatch.setattr(opcoes, "CACHE_DO_FOTMOB", tmp_path)
    (tmp_path / "detalhes").mkdir()
    (tmp_path / "detalhes" / "7.json").write_text(json.dumps({
        "escanteios": [12, 4], "flashscore": "abc", "estatisticas": {"posse": [59, 41]},
    }), encoding="utf-8")
    monkeypatch.setattr(fotmob.rede, "buscar", lambda *_a, **_k: {})
    resumo = fotmob.detalhes(7, refazer=True)
    assert resumo["escanteios"] == [12, 4] and resumo["flashscore"] == "abc"
    assert resumo["estatisticas"]["posse"] == [59, 41]


def test_ao_vivo_pega_as_ligas_da_football_data_pelo_par(monkeypatch, tmp_path):
    from datetime import UTC, datetime

    import banco
    from coleta import do_fotmob
    from fontes import pares_fotmob

    agora = datetime(2026, 10, 3, 19, 30, tzinfo=UTC)
    monkeypatch.setattr(fotmob, "ler_ligas_escolhidas", lambda: [(8814, "Série B")])
    monkeypatch.setattr(fotmob, "ler_competicoes_de_selecoes", lambda: [])
    monkeypatch.setattr(pares_fotmob, "LIGAS", {"Premier League": 47})

    def jogos_de_agora(_agora, ligas, _selecoes=()):
        assert (47, "Premier League") in ligas and (8814, "Série B") in ligas
        return [
            {"id": fotmob.BASE_ID + 900, "competition": {"name": "Premier League"},
             "status": "IN_PLAY", "minute": 30},
            {"id": fotmob.BASE_ID + 901, "competition": {"name": "Série B"},
             "status": "IN_PLAY", "minute": 60},
        ]

    monkeypatch.setattr(fotmob, "jogos_de_agora", jogos_de_agora)
    monkeypatch.setattr(banco, "previsoes_entre", lambda *_a: {
        555: {"casa": "Arsenal FC", "fora": "Chelsea FC",
              "data": "2026-10-03T19:00:00Z", "liga": "Premier League"}})
    monkeypatch.setattr(pares_fotmob, "ids_dos_jogos", lambda *_a: {555: 900})
    partidas = do_fotmob.partidas_ao_vivo(agora, tmp_path / "h.db")
    por_id = {p["id"]: p["id_fotmob"] for p in partidas}
    # O jogo da Premier League vira o nosso 555; o da Serie B fica com o dele.
    assert por_id == {555: 900, fotmob.BASE_ID + 901: 901}


def test_historico_pula_a_liga_em_que_o_fotmob_nao_tem_numero(monkeypatch):
    from coleta import do_fotmob

    buscados = []

    def detalhes(id_fotmob):
        buscados.append(id_fotmob)
        return {"cartoes": {}}          # so placar: nenhum numero

    monkeypatch.setattr(fotmob, "detalhes", detalhes)
    monkeypatch.setattr(fotmob, "detalhes_em_cache", lambda _id: None)
    resultados = [
        {"fixture_id": fotmob.BASE_ID + i, "league": "Liga Sem Reserva",
         "date": f"2024-05-{i:02d}T20:00:00Z", "home": "A", "away": "B",
         "home_goals": 1, "away_goals": 0}
        for i in range(1, 21)
    ]
    do_fotmob.linhas_de_mercado_do_fotmob(resultados, historico_ate=400)
    assert len(buscados) == do_fotmob.SEM_NUMEROS_BASTA


def test_historico_nao_pula_a_liga_com_reserva_no_flashscore(monkeypatch):
    # O FotMob so tem o placar da Georgia, mas o Flashscore tem os numeros:
    # o resumo vem, e a reserva completa nas execucoes seguintes.
    from coleta import do_fotmob

    buscados = []

    def detalhes(id_fotmob):
        buscados.append(id_fotmob)
        return {"cartoes": {}}

    monkeypatch.setattr(fotmob, "detalhes", detalhes)
    monkeypatch.setattr(fotmob, "detalhes_em_cache", lambda _id: None)
    resultados = [
        {"fixture_id": fotmob.BASE_ID + i, "league": "Campeonato Georgiano",
         "date": f"2024-05-{i:02d}T20:00:00Z", "home": "A", "away": "B",
         "home_goals": 1, "away_goals": 0}
        for i in range(1, 21)
    ]
    do_fotmob.linhas_de_mercado_do_fotmob(resultados, historico_ate=400)
    assert len(buscados) == 20
