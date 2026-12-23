"""
A BSD traduzida para o formato do projeto.

O que mais importa testar aqui:

  * cada status da BSD vira o status certo da football-data.org (encerrado,
    marcado, rolando, intervalo, adiado)
  * o minuto ao vivo com acrescimo chega no formato que o acompanhamento le
  * a temporada "atual" e a que tem jogo, nao a que a BSD marca como atual
  * lances, cartoes e numeros saem dos tres pedidos com o lado certo
  * os ids nao colidem com os das outras fontes
  * sem arquivo de ligas ou sem chave, a fonte fica desligada - nada de rede
"""
import json
from datetime import UTC, date, datetime, timedelta

import pytest

from fontes import fonte_bsd as bsd
from fontes import pares_bsd
from fontes.fonte_bsd import (
    antes_do_jogo,
    jogo_rolando,
    nomes,
    pagina_do_jogo,
    rede,
    temporadas,
)
from fontes.fonte_bsd import jogos as jogos_da_bsd
from modelo.acompanhamento import Acompanhamento
from nucleo import opcoes
from servidor import leitura_ao_vivo as acompanhar


def _bruta(status="notstarted", **extra):
    return {
        "id": 736, "league_id": 35, "home_team_id": 23, "home_team": "Náutico",
        "away_team_id": 63, "away_team": "Sport Recife", "referee_id": None,
        "event_date": "2026-09-26T19:30:00+00:00", "status": status, "period": "",
        "current_minute": None, "round_number": 30, "round_name": "",
        "stage": "regular-season", "stage_name": "Regular season",
        "home_score": None, "away_score": None,
        "home_score_ht": None, "away_score_ht": None, **extra,
    }


def _partida(status="notstarted", **extra):
    return bsd.como_partida(_bruta(status, **extra), "BSD35", "Copa do Brasil")


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    """Cache vazio, chave no lugar e a rede proibida ate o teste abrir."""
    monkeypatch.setattr(opcoes, "CACHE_DA_BSD", tmp_path)
    monkeypatch.setattr(opcoes, "CHAVE_DA_BSD", "x")
    monkeypatch.setattr(temporadas, "_na_memoria", {})
    monkeypatch.setattr(temporadas, "copias_antigas", [])
    monkeypatch.setattr(rede, "buscar", lambda *_a: pytest.fail("rede"))
    return tmp_path


def _rede(monkeypatch, respostas):
    """A rede de mentira: {caminho: resposta}. Devolve a lista dos pedidos."""
    pedidos = []

    def buscar(caminho, _filtros=None):
        pedidos.append(caminho)
        return respostas[caminho]

    monkeypatch.setattr(rede, "buscar", buscar)
    return pedidos


def test_encerrado_traz_placar_intervalo_e_rodada():
    p = _partida("finished", home_score=2, away_score=1, home_score_ht=1,
                 away_score_ht=0, current_minute=96, period="FT")
    assert p["status"] == "FINISHED"
    assert p["score"] == {"fullTime": {"home": 2, "away": 1},
                          "halfTime": {"home": 1, "away": 0}}
    assert p["utcDate"] == "2026-09-26T19:30:00Z"
    assert (p["matchday"], p["stage"]) == (30, None)
    assert p["competition"] == {"name": "Copa do Brasil", "code": "BSD35"}
    assert p["homeTeam"]["crest"] == bsd.escudo(23)
    assert "minute" not in p


def test_ids_da_bsd_nao_colidem_com_as_outras_fontes():
    p = _partida()
    assert p["id"] == bsd.BASE_ID + 736
    assert bsd.e_da_bsd(p["id"])
    # O maior id do FotMob no banco em 12/2026 passava de 4 bilhoes.
    assert not bsd.e_da_bsd(4_000_024_917)


@pytest.mark.parametrize(("status", "extra", "esperado"), [
    ("notstarted", {}, "TIMED"),
    ("1st_half", {"period": "1T"}, "IN_PLAY"),
    ("inprogress", {"period": "2nd_half"}, "IN_PLAY"),
    ("halftime", {}, "PAUSED"),
    ("inprogress", {"period": "HT"}, "PAUSED"),
    ("extra_time", {}, "IN_PLAY"),
    ("postponed", {}, "POSTPONED"),
    ("canceled", {}, "CANCELLED"),
    ("cancelled", {}, "CANCELLED"),
])
def test_status(status, extra, esperado):
    assert _partida(status, **extra)["status"] == esperado


def test_jogo_sem_resultado_e_encerrado_sem_placar_ficam_de_fora():
    assert _partida("unresolved") is None
    assert _partida("finished") is None


@pytest.mark.parametrize(("periodo", "minuto", "esperado"), [
    ("1T", 34, (34, None)), ("1T", 47, (45, 2)), ("2T", 96, (90, 6)),
    ("2nd_half", 71, (71, None)), ("ET1", 97, (97, None)),
])
def test_ao_vivo_traz_placar_e_minuto_com_acrescimo(periodo, minuto, esperado):
    p = _partida("inprogress", period=periodo, current_minute=minuto,
                 home_score=1, away_score=0, home_score_ht=1, away_score_ht=0)
    assert (p["minute"], p["injuryTime"]) == esperado
    assert p["score"]["fullTime"] == {"home": 1, "away": 0}
    # Rolando, a BSD manda o placar de agora como o do intervalo.
    assert p["score"]["halfTime"] == {"home": None, "away": None}


@pytest.mark.parametrize(("extra", "esperado"), [
    ({}, (None, 30)),
    ({"stage": "group-stage", "stage_name": "Group stage", "round_number": 3},
     ("Group stage", 3)),
    ({"round_name": "Quarterfinals", "round_number": 27}, ("Quarterfinals", None)),
])
def test_fase_e_rodada(extra, esperado):
    assert jogos_da_bsd.fase_e_rodada(_bruta(**extra)) == esperado


# --------------------------------------------------------------------------
# Ligas, chave e temporadas
# --------------------------------------------------------------------------


def test_arquivo_de_ligas(tmp_path):
    arquivo = tmp_path / "ligas.txt"
    arquivo.write_text(
        "# comentario\n34    Brasileirão Série B\n\n# 18 MLS\nC8 Europa League\n"
        "S64  Liga das Nações\n55\nK71 prefixo velho\n", encoding="utf-8")
    assert bsd.ler_ligas_escolhidas(arquivo) == [
        (34, "Brasileirão Série B"), (8, "Europa League"), (55, "BSD 55")]
    assert bsd.ids_de_copas(arquivo) == {8}
    assert bsd.ler_competicoes_de_selecoes(arquivo) == [(64, "Liga das Nações")]
    assert bsd.ler_ligas_escolhidas(tmp_path / "nao_existe.txt") == []


def test_sem_chave_a_fonte_nao_pede_nada(monkeypatch):
    monkeypatch.setattr(opcoes, "CHAVE_DA_BSD", None)
    monkeypatch.setattr(rede.sessao, "get", lambda *_a, **_k: pytest.fail("rede"))
    assert not bsd.ligada()
    with pytest.raises(bsd.ErroDaBsd, match="BSD_API_KEY"):
        rede.buscar("/events/")


def _temporadas_da_bsd():
    def t(ano, id_, jogos):
        return {"id": id_, "year": ano, "is_current": ano == 2027,
                "stages": [{"matches": jogos}] if jogos else []}
    return {"seasons": [t(2027, 9, 0), t(2026, 8, 380), t(2025, 7, 380)]}


def test_a_temporada_atual_e_a_mais_nova_que_tem_jogo(pasta, monkeypatch):
    """23/12/2026: o Brasileirao 2027 ja era o "atual" da BSD, sem tabela."""
    pedidos = _rede(monkeypatch, {
        "/leagues/9/seasons/": _temporadas_da_bsd(),
        "/events/": {"count": 1, "results": [{**_bruta(), "weather": {}}]}})
    dados = bsd.temporada(9)
    assert dados["temporada"] == "2026"
    assert bsd.temporadas_disponiveis(dados) == ["2026", "2025"]
    assert "weather" not in dados["jogos"][0]        # so o que se usa vai ao disco
    assert (pasta / "9_atual.json").exists()
    bsd.temporada(9)
    assert pedidos == ["/leagues/9/seasons/", "/events/"]     # a segunda e memoria


@pytest.mark.usefixtures("pasta")
def test_temporada_que_a_bsd_nao_tem_e_erro(monkeypatch):
    _rede(monkeypatch, {"/leagues/9/seasons/": _temporadas_da_bsd()})
    with pytest.raises(bsd.ErroDaBsd, match="1999"):
        bsd.temporada(9, "1999")


def test_temporada_encerrada_vem_do_cache_sem_rede(pasta):
    (pasta / "9_2025.json").write_text(
        json.dumps({"temporada": "2025", "temporadas": [], "jogos": [_bruta()]}),
        encoding="utf-8")
    assert bsd.temporada(9, "2025", encerrada=True)["temporada"] == "2025"


def test_temporada_atual_so_e_pedida_de_novo_se_algo_mudou():
    agora = datetime(2026, 9, 26, 18, 0, tzinfo=UTC)
    vale = temporadas.temporada_atual_ainda_vale
    dados = {"jogos": [_bruta()]}                       # comeca as 19h30
    guardada = agora - timedelta(hours=2)
    assert vale(dados, guardada, agora)
    assert not vale(dados, guardada, agora + timedelta(hours=2))   # comecou
    assert not vale(dados, agora - timedelta(hours=25), agora)     # velha demais
    encerrado = {"jogos": [_bruta("finished")]}
    assert vale(encerrado, guardada, agora + timedelta(hours=2))
    # Sem resultado ha dias: nao adianta pedir de novo a cada execucao.
    esquecido = {"jogos": [_bruta(event_date="2026-09-01T19:30:00+00:00")]}
    assert vale(esquecido, guardada, agora)


def test_lista_vem_pagina_a_pagina(monkeypatch):
    paginas = {0: [1, 2], 2: [3]}
    monkeypatch.setattr(rede, "buscar", lambda _c, f: {
        "count": 3, "results": paginas[f["offset"]]})
    assert rede.buscar_tudo("/events/") == [1, 2, 3]


# --------------------------------------------------------------------------
# O jogo: lances, numeros, escalacao
# --------------------------------------------------------------------------

# Da mais nova para a mais velha, como a BSD manda.
INCIDENTES = [
    {"type": "period", "text": "FT", "minute": 90},
    {"type": "card", "card_type": "red", "minute": 88, "is_home": True,
     "player": "C"},
    {"type": "card", "card_type": "yellowRed", "minute": 70, "is_home": False,
     "player": "B"},
    {"type": "goal", "goal_type": "ownGoal", "minute": 60, "is_home": False,
     "player": "D"},
    {"type": "card", "card_type": "yellow", "minute": 50, "is_home": True,
     "player": "Z", "rescinded": True},
    {"type": "period", "text": "HT", "minute": 45},
    {"type": "card", "card_type": "yellow", "minute": 45, "added_time": 2,
     "is_home": False, "player": "B"},
    {"type": "goal", "goal_type": "regular", "minute": 40, "is_home": True,
     "player": "Unknown"},
    {"type": "card", "card_type": "yellow", "minute": 29, "is_home": True,
     "player": "A"},
]


def _numeros(**extra):
    return {"corner_kicks": 3, "yellow_cards": 1, "red_cards": 1, "fouls": None,
            "total_saves": 4, "xg": {"actual": 1.234, "estimated": False}, **extra}


STATS = {"home": _numeros(), "away": _numeros(corner_kicks=7),
         "first_half": {"home": {"corner_kicks": 1}, "away": {"corner_kicks": 0}},
         "second_half": {}}
ESCALACAO = {
    "lineup_status": "predicted",
    "lineups": {
        "home": {"formation": "4-3-3", "players": [{"name": "A"}, {"name": "C"}]},
        "away": {"formation": "4-4-2", "players": [{"name": "B"}]}},
    "unavailable_players": {
        "home": [{"name": "X", "status": "injured", "reason": "Knee"},
                 {"name": "Y", "status": "suspended"}, {"name": "W", "status": "?"}],
        "away": []},
}


def test_lances_em_ordem_com_o_placar_depois_de_cada_um():
    lances = jogo_rolando.montar_lances(INCIDENTES)
    assert [(x["tipo"], x["lado"], x["minuto"], x["placar"]) for x in lances] == [
        ("amarelo", "casa", "29'", [0, 0]),
        ("gol", "casa", "40'", [1, 0]),
        ("amarelo", "fora", "45+2'", [1, 0]),
        # No gol contra, o lado e o de quem ganhou o gol.
        ("gol_contra", "fora", "60'", [1, 1]),
        ("vermelho", "fora", "70'", [1, 1]),
        ("vermelho", "casa", "88'", [1, 1]),
    ]
    assert lances[1]["jogador"] == ""          # "Unknown" nao e nome


def test_numeros_do_jogo_e_de_cada_tempo():
    r = jogo_rolando.resumir_estatisticas(STATS)
    assert r == {"escanteios": [3, 7], "amarelos": [1, 1], "vermelhos": [1, 1],
                 "defesas": [4, 4], "xg": [1.23, 1.23],
                 "por_tempo": {"1t": {"escanteios": [1, 0]}}}
    assert jogo_rolando.resumir_estatisticas(None) == {}


def test_xg_estimado_nao_conta():
    chute = {"xg": {"actual": None, "estimated": 1.1}}
    assert "xg" not in jogo_rolando.resumir_estatisticas({"home": chute, "away": chute})


def _respostas(id_=7, status="finished"):
    return {
        f"/events/{id_}/": {"status": status, "home_score_ht": 1, "away_score_ht": 0,
                            "referee_id": 5, "venue_id": 6},
        f"/events/{id_}/stats/": {"stats": STATS},
        f"/events/{id_}/incidents/": {"incidents": INCIDENTES},
        f"/events/{id_}/lineups/": ESCALACAO,
        "/referees/5/": {"name": "Fulano"},
        "/venues/6/": {"country": "Brazil"},
    }


def test_detalhe_traz_intervalo_cartoes_por_tempo_e_fica_guardado(pasta, monkeypatch):
    monkeypatch.setattr(nomes, "_guardados", {})
    pedidos = _rede(monkeypatch, _respostas())
    r = bsd.detalhes(7)
    assert r["intervalo"] == [1, 0]
    assert r["cartoes"]["casa"] == {"amarelos": 1, "vermelhos": 1,
                                    "amarelos_1t": 1, "vermelhos_1t": 0}
    # O amarelo dos 45+2 e do 1o tempo; o segundo amarelo conta como vermelho.
    assert r["cartoes"]["fora"] == {"amarelos": 1, "vermelhos": 1,
                                    "amarelos_1t": 1, "vermelhos_1t": 0}
    assert r["escanteios"] == [3, 7] and r["arbitro"] == "Fulano"
    assert r["versao"] == bsd.VERSAO_DO_RESUMO and len(r["lances"]) == 6
    assert r["escalacao"]["casa"] == {"formacao": "4-3-3", "titulares": ["A", "C"]}
    antes = len(pedidos)
    assert bsd.detalhes(7) == r and len(pedidos) == antes
    assert (pasta / "detalhes" / "7.json").exists()
    bsd.detalhes(7, refazer=True)              # o arbitro ja se sabe
    assert len(pedidos) == antes + 4


@pytest.mark.usefixtures("pasta")
def test_jogo_que_nao_acabou_nao_fica_guardado(monkeypatch):
    monkeypatch.setattr(nomes, "_guardados", {})
    _rede(monkeypatch, _respostas(status="inprogress"))
    bsd.detalhes(7)
    assert bsd.detalhes_em_cache(7) is None


@pytest.mark.usefixtures("pasta")
def test_historico_custa_um_pedido_e_traz_os_cartoes(monkeypatch):
    pedidos = _rede(monkeypatch, _respostas())
    r = bsd.numeros(7)
    assert pedidos == ["/events/7/stats/"]
    assert r["cartoes"] == {"casa": {"amarelos": 1, "vermelhos": 1},
                            "fora": {"amarelos": 1, "vermelhos": 1}}
    # Sem lances: quem quiser rever o jogo sabe que falta buscar o resto.
    assert "lances" not in r
    assert bsd.numeros(7) == r and len(pedidos) == 1


def test_sem_placar_do_intervalo_nao_inventa():
    r = pagina_do_jogo.resumir_detalhes({"home_score_ht": 1}, {}, [], {})
    assert r["intervalo"] is None and r["escalacao"] is None


def test_antes_do_jogo_traz_desfalques_escalacao_arbitro_e_estadio(pasta, monkeypatch):
    monkeypatch.setattr(nomes, "_guardados", {})
    pedidos = _rede(monkeypatch, _respostas())
    longe = (datetime.now(UTC) + timedelta(days=2)).isoformat()
    r = bsd.proximo_jogo(7, longe)
    assert (r["arbitro"], r["pais_do_estadio"]) == ("Fulano", "Brazil")
    assert r["escalacao"]["tipo"] == "provavel"
    assert [(d["jogador"], d["motivo"]) for d in r["desfalques"]["casa"]] == [
        ("X", "lesao"), ("Y", "suspensao"), ("W", "outro")]
    assert r["desfalques"]["fora"] == []
    assert bsd.proximo_jogo(7, longe) == r and len(pedidos) == 4
    assert json.loads((pasta / "referees.json").read_text("utf-8")) == {"5": "Fulano"}


def test_sem_os_dois_times_ou_sem_status_nao_ha_escalacao():
    so_um = {**ESCALACAO, "lineups": {"home": ESCALACAO["lineups"]["home"]}}
    assert antes_do_jogo.resumir_escalacao(so_um) is None
    assert antes_do_jogo.resumir_escalacao(
        {**ESCALACAO, "lineup_status": "unavailable"}) is None
    assert antes_do_jogo.resumir_escalacao({}) is None


# --------------------------------------------------------------------------
# O dia e o ao vivo
# --------------------------------------------------------------------------


def test_jogos_do_dia_so_das_competicoes_escolhidas(monkeypatch):
    brutas = [_bruta(), _bruta(id=2, league_id=64), _bruta(id=3, league_id=999),
              _bruta("unresolved", id=4)]
    monkeypatch.setattr(rede, "buscar_tudo", lambda _c, filtros: (
        brutas if filtros["date_from"] == filtros["date_to"] == "2026-09-26" else []))
    partidas = bsd.jogos_do_dia(date(2026, 9, 26), [(35, "Copa do Brasil")],
                                [(64, "Liga das Nações UEFA")])
    assert [(p["id"] - bsd.BASE_ID, p["competition"]["code"]) for p in partidas] == [
        (736, "BSD35"), (2, "BSDS64")]


def test_jogos_de_agora_le_o_dia_anterior_de_madrugada_em_utc(monkeypatch):
    lidos = []
    monkeypatch.setattr(bsd.jogos, "jogos_do_dia",
                        lambda dia, *_resto: lidos.append(dia) or [])
    bsd.jogos_de_agora(datetime(2026, 9, 28, 1, 30, tzinfo=UTC), [])
    assert lidos == [date(2026, 9, 27), date(2026, 9, 28)]   # 22h30 em Brasilia
    lidos.clear()
    bsd.jogos_de_agora(datetime(2026, 9, 28, 15, 0, tzinfo=UTC), [])
    assert lidos == [date(2026, 9, 28)]


def test_monitor_nao_pergunta_a_bsd_sem_ligas(monkeypatch, tmp_path):
    monkeypatch.setattr(opcoes, "ARQUIVO_LIGAS_BSD", tmp_path / "x.txt")
    monkeypatch.setattr(bsd, "jogos_do_dia", lambda *_a: pytest.fail("rede"))
    assert acompanhar._da_bsd(Acompanhamento(), None) == []


def test_monitor_para_de_perguntar_quando_os_jogos_da_bsd_acabaram(monkeypatch):
    monkeypatch.setattr(opcoes, "CHAVE_DA_BSD", "x")
    monkeypatch.setattr(bsd, "ler_ligas_escolhidas", lambda: [(34, "Série B")])
    monkeypatch.setattr(acompanhar.banco, "dias_com_jogo_a_conferir",
                        lambda *_a, **_k: [date(2026, 9, 26)])
    monkeypatch.setattr(bsd, "jogos_do_dia", lambda *_a: pytest.fail("rede"))
    a = Acompanhamento({str(bsd.BASE_ID + 1): {"fase": "fim"}})
    assert acompanhar._da_bsd(a, None) == []


def test_ao_vivo_pega_as_ligas_da_football_data_pelo_par(monkeypatch, tmp_path):
    import banco
    from coleta import da_bsd
    agora = datetime(2026, 10, 3, 19, 30, tzinfo=UTC)
    monkeypatch.setattr(bsd, "ler_ligas_escolhidas", lambda: [(34, "Copa do Brasil")])
    monkeypatch.setattr(bsd, "ler_competicoes_de_selecoes", lambda: [])
    monkeypatch.setattr(pares_bsd, "LIGAS", {"Premier League": 1})

    def jogos_de_agora(_agora, ligas, _selecoes=()):
        assert (1, "Premier League") in ligas and (34, "Copa do Brasil") in ligas
        return [
            {"id": bsd.BASE_ID + 900, "competition": {"name": "Premier League"},
             "status": "IN_PLAY", "minute": 30},
            {"id": bsd.BASE_ID + 901, "competition": {"name": "Copa do Brasil"},
             "status": "IN_PLAY", "minute": 60},
        ]

    monkeypatch.setattr(bsd, "jogos_de_agora", jogos_de_agora)
    monkeypatch.setattr(banco, "previsoes_entre", lambda *_a: {
        555: {"casa": "Arsenal FC", "fora": "Chelsea FC",
              "data": "2026-10-03T19:00:00Z", "liga": "Premier League"}})
    monkeypatch.setattr(pares_bsd, "ids_dos_jogos", lambda *_a: {555: 900})
    partidas = da_bsd.partidas_ao_vivo(agora, tmp_path / "h.db")
    por_id = {p["id"]: p["id_bsd"] for p in partidas}
    # O jogo da Premier League vira o nosso 555; o da Serie B fica com o dele.
    assert por_id == {555: 900, bsd.BASE_ID + 901: 901}


# --------------------------------------------------------------------------
# A coleta por cima dela
# --------------------------------------------------------------------------


def test_pipeline_completa_o_intervalo_so_de_quem_precisa(monkeypatch):
    from coleta import da_bsd

    pedido = []
    import banco

    monkeypatch.setattr(banco, "fixtures_com_mercados_pendentes",
                        lambda *_a, **_k: {bsd.BASE_ID + 7})

    def detalhes(id_bsd):
        pedido.append(id_bsd)
        return {"intervalo": [0, 1], "arbitro": "Sicrano"}

    monkeypatch.setattr(bsd, "detalhes", detalhes)
    linhas = [
        {"fixture_id": bsd.BASE_ID + 7, "home_goals_ht": None},
        {"fixture_id": bsd.BASE_ID + 8, "home_goals_ht": None},
    ]
    da_bsd.completar_com_detalhes_da_bsd(linhas)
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
    linha = bsd.linha_de_mercado(resultado, resumo)
    assert linha["liga"] == "Brasileirão Série B"
    assert linha["data"] == date(2026, 9, 20)
    assert (linha["amarelos_casa"], linha["amarelos_fora"]) == (6, 1)
    assert (linha["vermelhos_casa"], linha["vermelhos_fora"]) == (0, 1)
    assert (linha["escanteios_casa"], linha["escanteios_fora"]) == (3, 7)
    assert linha["arbitro"] == "Yuri"


def test_pipeline_busca_detalhe_so_do_que_falta_e_com_teto(monkeypatch):
    from coleta import da_bsd

    monkeypatch.setattr(bsd, "detalhes_em_cache",
                        lambda id_: {"cartoes": {}} if id_ == 1 else None)
    buscados = []

    def detalhes(id_, _acabou_de_jogar):
        buscados.append(id_)
        return {"cartoes": {}}

    monkeypatch.setattr(bsd, "numeros", detalhes)
    # Jogo recente de verdade (de 5 dias atras): com data fixa, o teste
    # quebraria sozinho um mes depois, quando o jogo virasse historico.
    recente = f"{date.today() - timedelta(days=5)}T14:00:00Z"
    resultados = [
        {"fixture_id": bsd.BASE_ID + i, "league": "Série B",
         "date": recente, "home": "A", "away": "B",
         "home_goals": 1, "away_goals": 0}
        for i in (1, 2, 3, 4)
    ] + [{"fixture_id": 555, "league": "PL", "date": recente,
          "home": "C", "away": "D", "home_goals": 0, "away_goals": 0}]
    linhas = da_bsd.linhas_de_mercado_da_bsd(resultados, buscar_ate=2)
    assert buscados == [2, 3]
    assert len(linhas) == 3


def test_xg_da_bsd_so_nas_ligas_medidas(monkeypatch):
    from coleta import da_bsd

    resumos = {10: {"xg": [1.4, 0.6]}, 20: {"xg": [2.1, 0.9]}, 30: {"xg": [0.5, 0.5]}}
    monkeypatch.setattr(bsd, "detalhes_em_cache", lambda i: resumos.get(i))
    monkeypatch.setattr(
        pares_bsd, "ids_dos_jogos",
        lambda jogos, _liga: {j["fixture_id"]: 20 for j in jogos},
    )
    base = bsd.BASE_ID
    resultados = [
        # Serie B, da propria BSD: o id ja e o de la.
        {"fixture_id": base + 10, "league": "Brasileirão Série B",
         "date": "2026-09-20T19:00:00Z", "home": "Náutico", "away": "Sport"},
        # Eredivisie, da football-data.org: o id vem do pareamento.
        {"fixture_id": 555, "league": "Eredivisie",
         "date": "2026-09-20T15:00:00Z", "home": "Ajax", "away": "PSV"},
        # Premier League tem o xG do Understat: fica de fora daqui.
        {"fixture_id": base + 30, "league": "Premier League",
         "date": "2026-09-20T15:00:00Z", "home": "A", "away": "B"},
    ]
    partidas = da_bsd.xg_da_bsd(resultados, buscar_ate=0)
    assert {(p["liga"], p["casa"], p["xg_casa"]) for p in partidas} == {
        ("Brasileirão Série B", "Náutico", 1.4), ("Eredivisie", "Ajax", 2.1),
    }


def test_historico_que_falta_e_completado_aos_poucos_do_mais_novo(monkeypatch):
    from coleta import da_bsd

    buscados = []

    def detalhes(id_bsd):
        buscados.append(id_bsd)
        return {"cartoes": {}}

    monkeypatch.setattr(bsd, "numeros", detalhes)
    monkeypatch.setattr(bsd, "detalhes_em_cache", lambda _id: None)
    resultados = [
        {"fixture_id": bsd.BASE_ID + i, "league": "Campeonato Peruano",
         "date": f"2024-0{i}-10T20:00:00Z", "home": "A", "away": "B",
         "home_goals": 1, "away_goals": 0}
        for i in (1, 2, 3, 4)
    ]
    linhas = da_bsd.linhas_de_mercado_da_bsd(resultados, historico_ate=2)
    assert buscados == [4, 3]          # os dois mais novos, nesta execucao
    assert len(linhas) == 2


def test_historico_pula_a_liga_em_que_a_bsd_nao_tem_numero(monkeypatch):
    from coleta import da_bsd

    buscados = []

    def detalhes(id_bsd):
        buscados.append(id_bsd)
        return {"cartoes": {}}          # so placar: nenhum numero

    monkeypatch.setattr(bsd, "numeros", detalhes)
    monkeypatch.setattr(bsd, "detalhes_em_cache", lambda _id: None)
    resultados = [
        {"fixture_id": bsd.BASE_ID + i, "league": "Liga Sem Reserva",
         "date": f"2024-05-{i:02d}T20:00:00Z", "home": "A", "away": "B",
         "home_goals": 1, "away_goals": 0}
        for i in range(1, 21)
    ]
    da_bsd.linhas_de_mercado_da_bsd(resultados, historico_ate=400)
    assert len(buscados) == da_bsd.SEM_NUMEROS_BASTA


def test_historico_nao_pula_a_liga_com_reserva_no_flashscore(monkeypatch):
    # A BSD so tem o placar da Georgia, mas o Flashscore tem os numeros:
    # o resumo vem, e a reserva completa nas execucoes seguintes.
    from coleta import da_bsd

    buscados = []

    def detalhes(id_bsd):
        buscados.append(id_bsd)
        return {"cartoes": {}}

    monkeypatch.setattr(bsd, "numeros", detalhes)
    monkeypatch.setattr(bsd, "detalhes_em_cache", lambda _id: None)
    resultados = [
        {"fixture_id": bsd.BASE_ID + i, "league": "Campeonato Georgiano",
         "date": f"2024-05-{i:02d}T20:00:00Z", "home": "A", "away": "B",
         "home_goals": 1, "away_goals": 0}
        for i in range(1, 21)
    ]
    da_bsd.linhas_de_mercado_da_bsd(resultados, historico_ate=400)
    assert len(buscados) == 20


def test_historico_para_quando_a_cota_do_dia_esta_no_fim(monkeypatch):
    from coleta import da_bsd

    monkeypatch.setattr(rede, "_restam", (datetime.now(UTC).date(), 2_000))
    monkeypatch.setattr(bsd, "detalhes_em_cache", lambda _id: None)
    monkeypatch.setattr(bsd, "numeros", lambda _id: pytest.fail("gastou a cota"))
    da_bsd.linhas_de_mercado_da_bsd([
        {"fixture_id": bsd.BASE_ID + 1, "league": "Campeonato Peruano",
         "date": "2024-01-10T20:00:00Z", "home": "A", "away": "B",
         "home_goals": 1, "away_goals": 0}])
