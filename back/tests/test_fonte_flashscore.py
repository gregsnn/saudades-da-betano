"""O leitor do feed do Flashscore e o par de cada jogo, sem rede."""

from fontes import fonte_flashscore as flashscore

# O formato do feed de numeros de um jogo (df_st_1_<id>), resumido.
FEED = (
    "SE÷Match¬~SG÷Ball possession¬SH÷59%¬SI÷41%¬~SG÷Corner kicks¬SH÷12¬SI÷4¬~"
    "SG÷Yellow cards¬SH÷2¬SI÷3¬~SE÷1st Half¬~SG÷Corner kicks¬SH÷7¬SI÷2¬~"
    "SE÷2nd Half¬~SG÷Corner kicks¬SH÷5¬SI÷2¬~"
)


def test_numeros_do_jogo_com_cada_tempo(monkeypatch):
    monkeypatch.setattr(flashscore, "_buscar", lambda _caminho: FEED)
    numeros = flashscore.numeros_do_jogo("46iV3Arg")
    assert numeros["escanteios"] == [12, 4]
    assert numeros["posse"] == [59, 41]
    assert numeros["amarelos"] == [2, 3]
    assert numeros["por_tempo"]["1t"]["escanteios"] == [7, 2]
    assert numeros["por_tempo"]["2t"]["escanteios"] == [5, 2]


def test_par_pelo_placar_horario_e_nome_abreviado():
    jogos = [
        {"id": "a", "inicio": "2026-09-27T18:00:00+00:00", "casa": "Central Esp.",
         "fora": "Liverpool M.", "gols": [1, 2]},
        {"id": "b", "inicio": "2026-09-27T18:00:00+00:00", "casa": "Penarol",
         "fora": "Boston River", "gols": [1, 2]},
    ]
    par = flashscore.par_do_jogo(jogos, "2026-09-27T18:00:00Z", "Central Español",
                                 "Liverpool FC", [1, 2])
    assert par["id"] == "a"
    # Outro placar, ou outro dia: sem par.
    assert flashscore.par_do_jogo(jogos, "2026-09-27T18:00:00Z", "Central Español",
                                  "Liverpool FC", [0, 0]) is None
    assert flashscore.par_do_jogo(jogos, "2026-09-20T18:00:00Z", "Central Español",
                                  "Liverpool FC", [1, 2]) is None


def test_nome_igual_vence_o_nome_que_so_contem_o_outro():
    """Dundee x Hearts e Dundee United x Hearts: o primeiro da lista nao ganha."""
    jogos = [
        {"id": "decoy", "inicio": "2026-10-10T14:00:00+00:00",
         "casa": "Dundee United", "fora": "Hearts of Midlothian", "gols": [1, 0]},
        {"id": "certo", "inicio": "2026-10-10T14:00:00+00:00",
         "casa": "Dundee", "fora": "Hearts", "gols": [1, 0]},
    ]
    par = flashscore.par_do_jogo(jogos, "2026-10-10T14:00:00Z", "Dundee",
                                 "Hearts", [1, 0])
    assert par["id"] == "certo"
    assert flashscore._parecido("Dundee", "Dundee") == 1.0
    assert 0.5 < flashscore._parecido("Dundee", "Dundee United") < 1.0


def test_um_nome_dentro_do_outro_e_por_palavra_e_nao_por_pedaco_de_texto():
    """Niger nao esta em Nigeria; FC Barcelona nao e o Espanyol de Barcelona."""
    assert flashscore._parecido("Niger", "Niger") == 1.0
    # So parecem no texto, sem contencao de palavra:
    assert flashscore._parecido("Niger", "Nigeria") < 0.9
    assert flashscore._parecido("Paris FC", "Paris Saint-Germain") < 1.0
    assert flashscore._parecido("Barcelona", "Barcelona") > flashscore._parecido(
        "Barcelona", "Espanyol de Barcelona")
    # Continua valendo o que ja valia: o curto dentro do longo, por palavra.
    assert flashscore._parecido("Central Esp.", "Central Espanol") > 0.5


def test_par_so_dentro_de_tres_horas_e_com_nomes_parecidos():
    """Os limites do par: a janela de 3 h e o minimo de semelhanca dos nomes."""
    def jogo(inicio, casa, fora):
        return [{"id": "a", "inicio": inicio, "casa": casa, "fora": fora,
                 "gols": [2, 1]}]

    chamar = lambda jogos, casa, fora: flashscore.par_do_jogo(  # noqa: E731
        jogos, "2026-10-10T14:00:00Z", casa, fora, [2, 1])
    # 2 h depois: serve; 4 h depois: outro jogo.
    assert chamar(jogo("2026-10-10T16:00:00+00:00", "Dundee", "Hearts"),
                  "Dundee", "Hearts")
    assert chamar(jogo("2026-10-10T18:00:00+00:00", "Dundee", "Hearts"),
                  "Dundee", "Hearts") is None
    # Mesmo horario e placar, mas times que nada tem a ver: nao serve.
    assert chamar(jogo("2026-10-10T14:00:00+00:00", "Brann", "Rosenborg"),
                  "Dundee", "Hearts") is None


def _reserva_falsa(monkeypatch, par, numeros):
    from coleta.do_fotmob import historico
    from fontes import fonte_flashscore, fonte_fotmob

    idas = []
    monkeypatch.setattr(fonte_flashscore, "jogos_da_temporada",
                        lambda liga, _ano: idas.append(liga) or [])
    monkeypatch.setattr(fonte_flashscore, "par_do_jogo", lambda *_a: par)
    monkeypatch.setattr(fonte_flashscore, "numeros_do_jogo", lambda _id: numeros)
    monkeypatch.setattr(fonte_fotmob, "guardar_resumo", lambda *_a: None)
    return historico, idas


def _uruguaio(dias_atras):
    from datetime import date, timedelta

    dia = date.today() - timedelta(days=dias_atras)
    return {"league": "Campeonato Uruguaio", "date": f"{dia.isoformat()}T23:00:00Z",
            "home": "Montevideo Wanderers", "away": "Albion",
            "home_goals": 2, "away_goals": 1}


def test_reserva_tenta_de_novo_o_jogo_recente_sem_par(monkeypatch):
    # 28/09/2026: o jogo acabou minutos antes da execucao, o Flashscore ainda
    # nao tinha o par, e o jogo ficou sem numeros para sempre.
    historico, idas = _reserva_falsa(monkeypatch, None, {})
    resumo = {}
    assert historico.completar_com_flashscore(_uruguaio(0), resumo, 7)
    assert resumo["flashscore"] is None                        # tentado, sem par
    assert historico.completar_com_flashscore(_uruguaio(0), resumo, 7)
    assert len(idas) == 2                                       # tentou de novo


def test_reserva_nao_insiste_no_jogo_antigo_sem_par(monkeypatch):
    historico, idas = _reserva_falsa(monkeypatch, None, {})
    resumo = {"flashscore": None, "flashscore_leitura": historico.LEITURA_DO_FLASHSCORE}
    assert not historico.completar_com_flashscore(_uruguaio(10), resumo, 7)
    assert idas == []


def test_reserva_tenta_de_novo_o_antigo_tentado_com_a_leitura_velha(monkeypatch):
    historico, idas = _reserva_falsa(monkeypatch, None, {})
    resumo = {"flashscore": None}                      # tentado antes de 29/09
    assert historico.completar_com_flashscore(_uruguaio(10), resumo, 7)
    assert resumo["flashscore_leitura"] == historico.LEITURA_DO_FLASHSCORE
    assert not historico.completar_com_flashscore(_uruguaio(10), resumo, 7)
    assert len(idas) == 1


def test_reserva_com_par_mas_sem_numeros_ainda_fica_para_depois(monkeypatch):
    historico, _ = _reserva_falsa(monkeypatch, {"id": "abc"}, {})
    resumo = {}
    historico.completar_com_flashscore(_uruguaio(0), resumo, 7)
    assert resumo["flashscore"] is None
    historico, _ = _reserva_falsa(monkeypatch, {"id": "abc"},
                                  {"escanteios": [5, 3], "chutes": [12, 9]})
    historico.completar_com_flashscore(_uruguaio(0), resumo, 7)
    assert resumo["flashscore"] == "abc" and resumo["escanteios"] == [5, 3]
    assert resumo["estatisticas"]["chutes"] == [12, 9]
    # Feito: nao vai de novo.
    assert not historico.completar_com_flashscore(_uruguaio(0), resumo, 7)


def test_temporada_atual_le_os_jogos_embutidos_na_pagina(monkeypatch):
    # 29/09/2026: os recentes (Clausura) vem so na propria pagina; os feeds
    # traziam o Apertura, e Wanderers x Albion de 28/09 nunca achava par.
    pagina = ('country_id = 201; tournament_id = "r9s6zO6P"; seasonId: 185 '
              "~AA÷hAdgb6CU¬AD÷1790636400¬AE÷Wanderers¬AF÷Albion¬AG÷2¬AH÷1¬"
              "~AA÷futuro¬AD÷1791241200¬AE÷CA Cerro¬AF÷Wanderers¬")
    feed_1 = ("~AA÷hAdgb6CU¬AD÷1790636400¬AE÷Wanderers¬AF÷Albion¬AG÷2¬AH÷1¬"
              "~AA÷antigo¬AD÷1780000000¬AE÷Albion¬AF÷Juventud¬AG÷1¬AH÷0¬")

    def buscar(caminho):
        if caminho.endswith("/results/"):
            return pagina
        return feed_1 if "_1_2_en_1" in caminho else ""

    monkeypatch.setattr(flashscore, "_buscar", buscar)
    monkeypatch.setattr(flashscore, "_nesta_execucao", {})
    jogos = flashscore.jogos_da_temporada("Campeonato Uruguaio", None)
    # O embutido e o do feed, sem repetir; o marcado (sem placar) fica fora.
    assert [j["id"] for j in jogos] == ["antigo", "hAdgb6CU"]
    par = flashscore.par_do_jogo(jogos, "2026-09-28T23:00:00Z", "Montevideo Wanderers",
                                 "Albion", [2, 1])
    assert par["id"] == "hAdgb6CU"


def test_temporada_do_jogo_anual_e_dupla():
    from datetime import date

    hoje = date(2026, 9, 30)
    # Anual (Uruguai, Georgia): o ano da data; o ano de hoje e a pagina atual.
    assert flashscore.temporada_do_jogo(
        "Campeonato Georgiano", date(2026, 3, 1), hoje) is None
    assert flashscore.temporada_do_jogo(
        "Campeonato Georgiano", date(2025, 11, 1), hoje) == 2025
    # Dupla (Eslovenia): marco de 2026 e da 2025/2026, nao da atual (2026/2027).
    assert flashscore.temporada_do_jogo(
        "Campeonato Esloveno", date(2026, 3, 1), hoje) == 2025
    assert flashscore.temporada_do_jogo(
        "Campeonato Esloveno", date(2026, 8, 20), hoje) is None
    assert flashscore.temporada_do_jogo(
        "Campeonato Esloveno", date(2024, 9, 1), hoje) == 2024
    # Em maio, a temporada dupla de agora ainda e a que comecou no ano passado.
    assert flashscore.temporada_do_jogo(
        "Campeonato Esloveno", date(2026, 4, 1), date(2026, 5, 10)) is None


def test_endereco_da_temporada_dupla():
    assert flashscore._endereco_da_temporada("Campeonato Esloveno", 2025) == \
        "/football/slovenia/prva-liga-2025-2026/results/"
    assert flashscore._endereco_da_temporada("Campeonato Lituano", 2025) == \
        "/football/lithuania/toplyga-2025/results/"


# A pagina da liga, resumida: um jogo marcado (AB 1) e um rolando (AB 2).
PAGINA_DA_LIGA = (
    "~AA÷jogoMarcado¬AB÷1¬AD÷1790700000¬AE÷Nacional¬AF÷Penarol¬~"
    "AA÷jogoRolando¬AB÷2¬AD÷1790690400¬AE÷Wanderers¬AF÷Albion¬AG÷1¬AH÷0¬~"
)


def _flashscore_de_mentira(monkeypatch):
    pedidos = []

    def buscar(caminho):
        pedidos.append(caminho)
        return FEED if caminho.startswith("/x/feed/df_st_1_") else PAGINA_DA_LIGA

    monkeypatch.setattr(flashscore, "_buscar", buscar)
    monkeypatch.setattr(flashscore, "_paginas_da_liga", {})
    return pedidos


def test_ao_vivo_sem_numero_no_fotmob_ganha_os_do_flashscore(monkeypatch):
    pedidos = _flashscore_de_mentira(monkeypatch)
    # 1790690400 = 2026-09-29T13:20:00Z; o horario do FotMob bate com folga.
    detalhe = flashscore.completar_ao_vivo(
        {"lances": [{"tipo": "gol"}], "estatisticas": {}}, "Campeonato Uruguaio",
        "2026-09-29T13:30:00Z", "Montevideo Wanderers", "Albion")
    assert detalhe["estatisticas"]["escanteios"] == [12, 4]
    assert detalhe["lances"] == [{"tipo": "gol"}]
    assert pedidos[-1] == "/x/feed/df_st_1_jogoRolando"
    # A pagina da liga vale meia hora: o segundo jogo nao pede de novo.
    flashscore.completar_ao_vivo({}, "Campeonato Uruguaio", "2026-09-29T13:30:00Z",
                                 "Montevideo Wanderers", "Albion")
    assert sum(p.startswith("/football/") for p in pedidos) == 1


def test_ao_vivo_com_numero_do_fotmob_ou_liga_sem_reserva_fica_como_veio(monkeypatch):
    pedidos = _flashscore_de_mentira(monkeypatch)
    com = {"estatisticas": {"escanteios": [3, 2]}}
    uruguaio = ("Campeonato Uruguaio", "2026-09-29T13:30:00Z", "Wanderers", "Albion")
    assert flashscore.completar_ao_vivo(com, *uruguaio) is com
    sem_reserva = {"estatisticas": {}}
    assert flashscore.completar_ao_vivo(
        sem_reserva, "Premier League", "2026-09-29T13:30:00Z", "A", "B") is sem_reserva
    # Sem par (outro horario): como veio, sem pedir os numeros.
    outro_dia = ("Campeonato Uruguaio", "2026-10-05T13:30:00Z", "X", "Y")
    assert flashscore.completar_ao_vivo(sem_reserva, *outro_dia) is sem_reserva
    assert not any(p.startswith("/x/feed/df_st") for p in pedidos)
