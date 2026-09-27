"""
Os bilhetes: a conferencia pelo banco, a selecao anulada e os pontos.

O que mais importa: bilhete que bate vale 1/chance, entao a media dos
pontos e 1 quando as chances estao certas - e o que faz os pontos medirem
o modelo.
"""

import json
import math

import pytest

from modelo import banco, bilhetes


def _selecao(fixture_id, chave, prob, inicio="2026-09-27T16:00:00Z"):
    return {"fixture_id": fixture_id, "chave": chave, "jogo": "A x B", "liga": "L",
            "inicio": inicio, "mercado": chave, "prob": prob}


@pytest.fixture
def db(tmp_path):
    caminho = tmp_path / "h.db"
    banco.guardar_mercados(caminho, [
        {"fixture_id": 1, "over_1_5": 0.8}, {"fixture_id": 2, "btts": 0.5},
        {"fixture_id": 3, "home_win": 0.6},
    ])
    conn = banco._abrir(caminho)
    conn.execute("UPDATE mercados SET bateu = 1 WHERE fixture_id IN (1, 2)")
    conn.execute("UPDATE mercados SET bateu = 0 WHERE fixture_id = 3")
    conn.commit()
    conn.close()
    return caminho


def _bilhete(*selecoes, criado_em="2026-09-27T10:00:00Z"):
    return {"nome": "M", "dia": "2026-09-27", "criado_em": criado_em,
            "selecoes": list(selecoes)}


def test_multipla_que_bate_vale_um_sobre_a_chance(db):
    [b] = bilhetes.conferir([_bilhete(_selecao(1, "over_1_5", 0.8),
                                      _selecao(2, "btts", 0.5))], db)
    assert b["situacao"] == "bateu"
    assert b["chance"] == pytest.approx(0.4)
    assert b["pontos"] == pytest.approx(2.5)


def test_uma_selecao_errada_zera_o_bilhete(db):
    [b] = bilhetes.conferir([_bilhete(_selecao(1, "over_1_5", 0.8),
                                      _selecao(3, "home_win", 0.6))], db)
    assert b["situacao"] == "nao_bateu" and b["pontos"] == 0


def test_selecao_sem_resultado_espera(db):
    [b] = bilhetes.conferir([_bilhete(_selecao(1, "over_1_5", 0.8),
                                      _selecao(9, "btts", 0.5))], db)
    assert b["situacao"] == "aguardando" and b["pontos"] is None


def test_selecao_montada_depois_do_inicio_e_anulada(db):
    [b] = bilhetes.conferir([_bilhete(
        _selecao(1, "over_1_5", 0.8),
        _selecao(2, "btts", 0.5, inicio="2026-09-27T09:00:00.000Z"),
    )], db)
    assert [s["situacao"] for s in b["selecoes"]] == ["bateu", "anulada"]
    assert b["chance"] == pytest.approx(0.8)
    assert b["pontos"] == pytest.approx(1.25)


def test_resumo_espera_um_ponto_por_bilhete(db):
    conferidos = bilhetes.conferir([
        _bilhete(_selecao(1, "over_1_5", 0.8)),
        _bilhete(_selecao(3, "home_win", 0.6)),
    ], db)
    r = bilhetes.resumo(conferidos)
    assert r["conferidos"] == 2 and r["bateram"] == 1
    assert r["pontos"] == pytest.approx(1.25)
    assert r["pontos_esperados"] == 2
    assert r["bateram_esperado"] == pytest.approx(1.4)
    assert r["desvio"] == pytest.approx(math.sqrt(0.2 / 0.8 + 0.4 / 0.6))


def test_valor_multiplica_o_retorno_e_o_esperado(db):
    b = {**_bilhete(_selecao(1, "over_1_5", 0.8), _selecao(2, "btts", 0.5)),
         "valor": 10}
    conferidos = bilhetes.conferir([b], db)
    assert conferidos[0]["pontos"] == pytest.approx(25)
    r = bilhetes.resumo(conferidos)
    assert r["pontos_esperados"] == 10
    assert r["desvio"] == pytest.approx(10 * math.sqrt(0.6 / 0.4))


def test_le_os_arquivos_de_cada_dia(tmp_path):
    (tmp_path / "2026-09-27.json").write_text(json.dumps([
        {"nome": "Simples", "criado_em": "x", "selecoes": []},
    ]), encoding="utf-8")
    assert bilhetes.ler(tmp_path)[0]["dia"] == "2026-09-27"


# --------------------------------------------------------------------------
# Os automaticos e o porque de cada falha
# --------------------------------------------------------------------------

from datetime import UTC, datetime, timedelta  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

from modelo import bilhetes_automaticos as auto  # noqa: E402

BRASILIA = ZoneInfo("America/Sao_Paulo")


def _jogo(fid, hora="18:00", confianca="alta", **chances):
    return {"fixture_id": fid, "utc_date": f"2026-09-27T{hora}:00Z", "league": "L",
            "home": f"Casa{fid}", "away": f"Fora{fid}", "confidence": confianca,
            **chances}


def test_cada_bilhete_fica_na_faixa_e_nenhum_jogo_se_repete():
    # Chances variadas, como nos jogos de verdade: com todas iguais (0,6),
    # nenhuma combinacao cai na faixa (0,6^4 = 13%, 0,6^5 = 7,8%).
    jogos = [_jogo(i, home_win=0.52 + i / 50, under_2_5=0.55 + i / 60,
                   btts=0.45 + i / 80, home_or_draw=0.64 + i / 60, away_win=0.2,
                   under_4_5=0.76 + i / 100, lambda_home=1.3, lambda_away=1.0)
             for i in range(20)]
    agora = datetime(2026, 9, 27, 6, 10, tzinfo=BRASILIA)
    montados = auto.montar(jogos, agora)
    assert 3 <= len(montados) <= 5
    vistos = [s["fixture_id"] for b in montados for s in b["selecoes"]]
    assert len(vistos) == len(set(vistos))
    faixas = {"segura": auto.SEGURA, "arriscada": auto.ARRISCADA}
    for b in montados:
        chance = math.prod(s["prob"] for s in b["selecoes"])
        faixa = faixas[b["tipo"]]
        assert faixa.minima <= chance <= faixa.maxima
        assert b["valor"] == auto.VALOR and b["origem"] == "automatico"
    assert {b["tipo"] for b in montados} == {"segura", "arriscada"}


def test_fica_de_fora_jogo_que_ja_vai_comecar_e_confianca_baixa():
    agora = datetime(2026, 9, 27, 6, 10, tzinfo=BRASILIA)  # 09:10 UTC
    jogos = [_jogo(1, hora="09:20", home_win=0.6), _jogo(2, confianca="baixa",
                                                          home_win=0.6)]
    assert auto._jogos_do_dia(jogos, agora.date(), agora) == []


def test_monta_uma_vez_por_dia_e_so_depois_das_seis(tmp_path):
    db = tmp_path / "h.db"
    jogos = [_jogo(i, home_win=0.58, under_2_5=0.6) for i in range(8)]
    cedo = datetime(2026, 9, 27, 5, 0, tzinfo=BRASILIA)
    assert auto.montar_se_for_a_hora(jogos, db, cedo, pasta=tmp_path) == []
    hora = datetime(2026, 9, 27, 6, 10, tzinfo=BRASILIA)
    primeira = auto.montar_se_for_a_hora(jogos, db, hora, pasta=tmp_path)
    assert primeira
    assert auto.montar_se_for_a_hora(jogos, db, hora, pasta=tmp_path) == []
    assert len(bilhetes.ler_do_banco(db, "2026-09-27")) == len(primeira)


def test_dia_com_bilhete_feito_a_mao_nao_ganha_automatico(tmp_path):
    (tmp_path / "2026-09-27.json").write_text("[]", encoding="utf-8")
    jogos = [_jogo(i, home_win=0.58) for i in range(8)]
    hora = datetime(2026, 9, 27, 6, 10, tzinfo=BRASILIA)
    assert auto.montar_se_for_a_hora(jogos, tmp_path / "h.db", hora,
                                     pasta=tmp_path) == []


@pytest.mark.parametrize("chave, xg, tipo", [
    ("home_win", (2.1, 0.6), "azar"),
    ("home_win", (0.5, 1.8), "leitura"),
    ("home_win", (1.2, 1.0), "indefinido"),
    ("under_2_5", (0.8, 0.9), "azar"),
    ("under_2_5", (1.9, 1.4), "leitura"),
    ("btts", (1.5, 0.2), "leitura"),
])
def test_o_porque_da_falha_vem_do_xg(chave, xg, tipo):
    s = _selecao(1, chave, 0.6)
    assert bilhetes.por_que_falhou(s, (0, 1), xg)[0] == tipo


def test_sem_xg_so_diz_se_foi_surpresa():
    tipo, texto = bilhetes.por_que_falhou(_selecao(1, "over_1_5", 0.8), (0, 0), None)
    assert tipo == "sem_xg" and texto.startswith("Surpresa")


def test_selecao_que_falhou_leva_o_porque(db):
    banco.guardar_depois_do_jogo(db, {3: {"estatisticas": {"xg": [2.0, 0.4]}}})
    [b] = bilhetes.conferir([_bilhete(_selecao(3, "home_win", 0.6))], db)
    assert b["selecoes"][0]["motivo_tipo"] == "azar"
    r = bilhetes.resumo([b])
    assert r["falhas"]["azar"] == 1


# --------------------------------------------------------------------------
# Cartoes e selecoes do mesmo jogo
# --------------------------------------------------------------------------

from modelo import escanteios_e_cartoes as ec  # noqa: E402


def test_linhas_de_cartao_saem_das_medias():
    c = ec.chances_dos_extras({"cartoes": {"total": 4.5, "casa": 2.0, "fora": 2.5}})
    assert c["cartoes_over_4_5"] + c["cartoes_under_4_5"] == pytest.approx(1)
    assert c["cartoes_over_1_5"] > c["cartoes_over_3_5"] > c["cartoes_over_5_5"]
    assert c["cartoes_fora_over_1_5"] > c["cartoes_casa_over_1_5"]
    assert ec.extra_bateu("cartoes_over_4_5", {"cartoes": (3, 2)})
    assert not ec.extra_bateu("cartoes_casa_over_1_5", {"cartoes": (1, 4)})
    assert ec.extra_bateu("escanteios_over_9_5", {"cartoes": (1, 1)}) is None


def test_conjunta_de_gols_nao_e_multiplicada():
    jogo = {"lambda_home": 1.6, "lambda_away": 1.3}
    juntas = bilhetes.chance_conjunta(jogo, ["over_2_5", "btts"])
    so_mais = bilhetes.chance_conjunta(jogo, ["over_2_5"])
    so_ambas = bilhetes.chance_conjunta(jogo, ["btts"])
    # Andam juntas: a conjunta passa do produto.
    assert juntas > so_mais * so_ambas
    assert bilhetes.chance_conjunta(jogo, ["home_win", "away_clean_sheet"]) == 0


def test_cartao_na_composta_multiplica_e_fica_marcado():
    jogo = {"fixture_id": 1, "home": "A", "away": "B", "league": "L",
            "utc_date": "2026-09-27T18:00:00Z", "lambda_home": 1.6,
            "lambda_away": 1.3, "cartoes_over_1_5": 0.9}
    s = bilhetes.selecao_de(jogo, "over_2_5+btts+cartoes_over_1_5")
    gols = bilhetes.chance_conjunta(jogo, ["over_2_5", "btts"])
    # O fator medido mais forte entre as partes de gol e o cartao entra junto.
    fator = max(
        (bilhetes.fator_do_par(g, "cartoes_over_1_5") for g in ("over_2_5", "btts")),
        key=lambda f: abs(math.log(f)),
    )
    assert s["prob"] == pytest.approx(gols * 0.9 * fator, abs=1e-4)
    assert s["aproximada"] is True
    assert s["mercado"].endswith("2 ou mais cartões amarelos")


def test_composta_cai_quando_uma_parte_cai(db):
    banco.guardar_mercados(db, [{"fixture_id": 5, "over_2_5": 0.5,
                                 "cartoes_over_1_5": 0.9}])
    conn = banco._abrir(db)
    conn.execute(
        "UPDATE mercados SET bateu = 1 WHERE fixture_id = 5 AND chave = 'over_2_5'"
    )
    conn.commit()
    conn.close()
    s = {**_selecao(5, "over_2_5+cartoes_over_1_5", 0.45),
         "partes": [{"chave": "over_2_5", "mercado": "Mais de 2.5"},
                    {"chave": "cartoes_over_1_5", "mercado": "2+ cartões"}]}
    [b] = bilhetes.conferir([_bilhete(s)], db)
    assert b["situacao"] == "aguardando"
    banco.conferir_extras(db, {5: {"cartoes": (1, 0)}})
    [b] = bilhetes.conferir([_bilhete(s)], db)
    assert b["situacao"] == "nao_bateu"
    assert "Caiu em «2+ cartões»" in b["selecoes"][0]["motivo"]


def test_amarelos_dos_lances_so_quando_os_gols_conferem(tmp_path):
    db = tmp_path / "h.db"
    conn = banco._abrir(db)
    for fid, gc in ((1, 1), (2, 2)):
        conn.execute(
            "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo,"
            " gols_casa, gols_fora) VALUES (?, 'x', 'x', 'x', ?, 0)", (fid, gc),
        )
    conn.commit()
    conn.close()
    gol = {"tipo": "gol", "lado": "casa", "minuto": "1'", "jogador": "",
           "placar": [1, 0]}
    amarelo = {**gol, "tipo": "amarelo", "lado": "fora"}
    banco.guardar_depois_do_jogo(db, {1: {"lances": [gol, amarelo, amarelo]},
                                      2: {"lances": [gol, amarelo]}})
    # O jogo 2 teve 2 gols e so 1 esta nos lances: a lista esta incompleta.
    assert banco.contagens_do_fotmob(db, [1, 2]) == {1: {"cartoes": (0, 2)}}


# --------------------------------------------------------------------------
# A banca
# --------------------------------------------------------------------------


def _conferido(dia, situacao, chance=0.1, valor=10.0, hora="10"):
    pontos = valor / chance if situacao == "bateu" else (
        0.0 if situacao == "nao_bateu" else None)
    return {"dia": dia, "criado_em": f"{dia}T{hora}:00:00Z", "valor": valor,
            "chance": chance, "situacao": situacao, "pontos": pontos}


def test_no_piso_o_bilhete_vai_de_graca_e_a_perda_nao_passa_do_piso():
    bs = [_conferido("2026-09-27", "nao_bateu") for _ in range(5)]
    banca = bilhetes.aplicar_banca(bs)
    assert banca["atual"] == bilhetes.PISO
    assert not any(b["da_banca"] for b in bs)


def test_ganho_soma_o_retorno_e_depois_os_bilhetes_saem_da_banca():
    dia1 = [_conferido("2026-09-27", "bateu", chance=0.1)]  # +100
    dia2 = [_conferido("2026-09-28", "nao_bateu", hora=h) for h in ("10", "11")]
    banca = bilhetes.aplicar_banca(dia1 + dia2)
    # Dia 1: 10 + 100 = 110. Dia 2: tira 10 + 10 (90); cada perda custa o
    # dobro, entao mais 10 de cada: 70.
    assert banca["historico"] == [{"dia": "2026-09-27", "banca": 110.0},
                                  {"dia": "2026-09-28", "banca": 70.0}]
    assert all(b["da_banca"] for b in dia2)
    assert dia2[0]["movimento"] == -20
    assert banca["maior"] == 110


def test_aguardando_deixa_o_valor_fora_da_banca():
    bs = [_conferido("2026-09-27", "bateu", chance=0.2),   # 10 + 50 = 60
          _conferido("2026-09-28", "aguardando")]
    assert bilhetes.aplicar_banca(bs)["atual"] == 50


def test_mercados_de_margem_fecham_com_o_1x2():
    from modelo import modelo_de_gols as m

    p = m.probabilities(1.7, 1.0)
    assert p["home_win_by_1"] + p["home_win_by_2"] == pytest.approx(p["home_win"])
    assert p["home_not_lose_by_2"] == pytest.approx(1 - p["away_win_by_2"])
    assert p["draw_with_goals"] < p["draw"]


def test_escanteios_viram_mercado_e_conferem():
    c = ec.chances_dos_extras({"escanteios": {"total": 10.0, "casa": 6.0, "fora": 4.0}})
    assert c["escanteios_over_9_5"] + c["escanteios_under_9_5"] == pytest.approx(1)
    assert ec.extra_bateu("escanteios_casa_over_5_5", {"escanteios": (6, 3)})
    assert not ec.extra_bateu("escanteios_over_9_5", {"escanteios": (6, 3)})


def test_busca_prefere_mercados_diferentes():
    jogos = [_jogo(i, total_2_or_3=0.47, decided_by_1=0.44 + i / 200,
                   home_win_by_2=0.5 - i / 200, home_not_lose_by_2=0.8,
                   lambda_home=1.3, lambda_away=1.0) for i in range(8)]
    agora = datetime(2026, 9, 27, 6, 10, tzinfo=BRASILIA)
    margem = next(e for e in auto.ESTRATEGIAS_ARRISCADAS if e[0] == "Margem e handicap")
    elegiveis = auto._jogos_do_dia(jogos, agora.date(), agora)
    b = auto._um_bilhete(elegiveis, auto.Usos(), margem,
                         auto.ARRISCADA, "arriscada", "M", agora)
    chaves = [s["chave"] for s in b["selecoes"]]
    assert len(set(chaves)) == len(chaves)


def test_fator_medido_corrige_a_multiplicacao(monkeypatch):
    # Vitoria por 2 ou mais com muitos amarelos: jogo decidido esfria.
    monkeypatch.setattr(bilhetes, "FATORES", {"home_win_by_2|cartoes_over_4_5": 0.8})
    jogo = {"lambda_home": 2.0, "lambda_away": 0.8, "cartoes_over_4_5": 0.5}
    so_gol = bilhetes.chance_conjunta(jogo, ["home_win_by_2"])
    juntos = bilhetes.chance_conjunta(jogo, ["home_win_by_2", "cartoes_over_4_5"])
    assert juntos == pytest.approx(so_gol * 0.5 * 0.8)
    assert bilhetes.fator_do_par("cartoes_over_4_5", "home_win_by_2") == 0.8


def test_roteiro_espelha_para_o_favorito_visitante_e_so_entra_com_perfil():
    assert auto._do_lado("fora", "home_win_by_2") == "away_win_by_2"
    fora = auto._do_lado("fora", "escanteios_casa_over_4_5")
    assert fora == "escanteios_fora_over_4_5"
    assert auto._do_lado("fora", "draw_or_away") == "home_or_draw"
    assert auto._do_lado("fora", "under_2_5") == "under_2_5"
    roteiros = next(e for e in auto.ESTRATEGIAS_ARRISCADAS if e[0] == "Roteiros")[2]
    sem_favorito = {"lambda_home": 1.2, "lambda_away": 1.2, "home_win": 0.36,
                    "away_win": 0.36, "btts": 0.5, "escanteios_over_9_5": 0.5,
                    "escanteios_casa_over_4_5": 0.5, "cartoes_over_3_5": 0.6}
    nomes = {auto.NOME_DO_ROTEIRO[c] for c, _ in roteiros(sem_favorito)}
    assert "Massacre" not in nomes and "Jogo aberto" in nomes


def _rolando(fid, minuto, casa=0, fora=0, status="IN_PLAY"):
    return {"id": fid, "status": status, "minute": minuto,
            "score": {"fullTime": {"home": casa, "away": fora}}}


def test_ao_vivo_usa_o_minuto_e_o_placar_e_nao_se_anula(tmp_path):
    db = tmp_path / "h.db"
    conn = banco._abrir(db)
    for fid in (1, 2, 3):
        conn.execute(
            "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo,"
            " liga, casa, fora, lambda_casa, lambda_fora)"
            " VALUES (?, 'x', 'x', '2026-09-27T18:00:00Z', 'L', ?, ?, 1.5, 1.1)",
            (fid, f"Casa{fid}", f"Fora{fid}"))
    conn.commit()
    conn.close()
    agora = datetime(2026, 9, 27, 15, 40, tzinfo=BRASILIA)  # 18:40 UTC
    partidas = [_rolando(1, 40, 1, 0), _rolando(2, 35), _rolando(3, 85)]
    b = auto.montar_ao_vivo_se_der(partidas, db, agora, pasta=tmp_path)
    assert b and b["tipo"] == "ao_vivo"
    assert {s["fixture_id"] for s in b["selecoes"]} <= {1, 2}  # 85' fica fora
    chance = math.prod(s["prob"] for s in b["selecoes"])
    assert auto.AO_VIVO.minima <= chance <= auto.AO_VIVO.maxima
    assert all("aos " in s["mercado"] for s in b["selecoes"])
    # Um por dia, e montado depois do inicio sem ser anulado.
    assert auto.montar_ao_vivo_se_der(partidas, db, agora, pasta=tmp_path) is None
    [conferido] = bilhetes.conferir(bilhetes.ler_do_banco(db, "2026-09-27"), db)
    assert all(s["situacao"] == "aguardando" for s in conferido["selecoes"])
    # E nao impede os bilhetes do dia (jogos da noite, ainda por comecar).
    jogos = [_jogo(i + 10, hora="23:00", home_win=0.52 + i / 50,
                   under_2_5=0.55 + i / 60, home_or_draw=0.64 + i / 60)
             for i in range(12)]
    assert auto.montar_se_for_a_hora(jogos, db, agora, pasta=tmp_path)


# --------------------------------------------------------------------------
# Aprender
# --------------------------------------------------------------------------


def test_estrategia_so_e_julgada_depois_de_30_e_fora_de_dois_desvios():
    poucos = [_conferido("2026-09-27", "nao_bateu") for _ in range(10)]
    for b in poucos:
        b.update(estrategia="Favoritos", valor=10.0)
    [e] = bilhetes.por_estrategia(poucos)
    assert e["veredito"] == "aprendendo"
    # 40 bilhetes de 50%, so 5 bateram: bem abaixo do esperado.
    muitos = [{**_conferido("2026-09-27", "bateu" if i < 5 else "nao_bateu",
                            chance=0.5), "estrategia": "Segura"} for i in range(40)]
    [e] = bilhetes.por_estrategia(muitos)
    assert e["veredito"] == "abaixo"


def test_rodizio_poe_quem_esta_abaixo_no_fim_sem_tirar():
    dia = datetime(2026, 9, 27).date()
    sem = [e[0] for e in auto._em_rodizio(dia)]
    com = [e[0] for e in auto._em_rodizio(dia, {sem[0]: "abaixo", sem[-1]: "acima"})]
    assert com[0] == sem[-1] and com[-1] == sem[0]
    assert sorted(com) == sorted(sem)


def test_familia_de_cada_mercado():
    assert bilhetes.familia_de("cartoes_over_4_5") == "Cartões"
    assert bilhetes.familia_de("escanteios_casa_over_4_5") == "Escanteios"
    assert bilhetes.familia_de("home_win_by_2") == "Margem e handicap"
    assert bilhetes.familia_de("away_over_1_5") == "Gols de cada time"
    assert bilhetes.familia_de("draw_or_away") == "Resultado"
    assert bilhetes.familia_de("over_2_5") == "Gols"
    assert bilhetes.familia_de("{casa} vence e mais de 2.5 gols") == "Combinadas"


# --------------------------------------------------------------------------
# Estatisticas novas e as simples do dia
# --------------------------------------------------------------------------

from nucleo import poisson  # noqa: E402


def test_dispersao_alarga_as_pontas():
    simples = poisson.chance_de_passar(24, 30.5)
    larga = poisson.chance_de_passar_dispersa(24, 30.5, 1.6)
    assert larga > simples
    # Ate 1,05 e o Poisson de sempre.
    assert poisson.chance_de_passar_dispersa(4.5, 4.5, 1.02) == pytest.approx(
        poisson.chance_de_passar(4.5, 4.5))


def test_defesas_derivadas_dos_chutes_no_gol():
    linha = ec.defesas_derivadas({"chutes_gol_casa": 6, "chutes_gol_fora": 4,
                                  "gols_casa": 2, "gols_fora": 1})
    assert (linha["defesas_casa"], linha["defesas_fora"]) == (3, 4)


def test_estatisticas_novas_viram_mercado():
    extras = {"chutes": {"total": 24.0, "casa": 13.0, "fora": 11.0,
                         "dispersao": {"total": 1.35, "time": 1.77}},
              "faltas": {"total": 24.0, "casa": 12.0, "fora": 12.0}}
    c = ec.chances_dos_extras(extras)
    assert "chutes_over_25_5" in c and "faltas_casa_over_11_5" in c
    assert c["chutes_over_25_5"] + c["chutes_under_25_5"] == pytest.approx(1)
    rotulo = ec.ROTULOS_DOS_EXTRAS["faltas_casa_over_11_5"]
    assert rotulo == "{casa} faz 12 ou mais faltas"


def test_simples_do_dia_um_jogo_varios_grupos():
    jogos = [_jogo(i, hora="23:00", over_1_5=0.8, under_2_5=0.55, over_2_5=0.45,
                   home_win=0.5, lambda_home=1.4, lambda_away=1.1,
                   cartoes_over_3_5=0.6 + i / 100, cartoes_over_5_5=0.3,
                   escanteios_over_9_5=0.5, escanteios_over_11_5=0.25,
                   chutes_over_25_5=0.4) for i in range(6)]
    agora = datetime(2026, 9, 27, 6, 10, tzinfo=BRASILIA)
    simples = auto.montar_simples(jogos, agora)
    assert [b["nome"] for b in simples] == ["Simples segura", "Simples de borda"]
    segura, borda = (b["selecoes"][0] for b in simples)
    assert segura["fixture_id"] != borda["fixture_id"]
    assert auto.SIMPLES_SEGURA.minima <= segura["prob"] <= auto.SIMPLES_SEGURA.maxima
    assert auto.SIMPLES_DE_BORDA.minima <= borda["prob"] <= auto.SIMPLES_DE_BORDA.maxima
    for s in (segura, borda):
        grupos = [auto._grupo(c) for c in bilhetes.partes(s["chave"])]
        assert len(grupos) == len(set(grupos))  # uma por grupo
    assert any(p <= auto.BORDA for p in (
        jogos[0].get(c) for c in bilhetes.partes(borda["chave"])))


def test_ao_vivo_sai_com_um_jogo_so(tmp_path):
    db = tmp_path / "h.db"
    conn = banco._abrir(db)
    conn.execute(
        "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo,"
        " liga, casa, fora, lambda_casa, lambda_fora)"
        " VALUES (1, 'x', 'x', '2026-09-27T18:00:00Z', 'L', 'A', 'B', 1.5, 1.1)")
    conn.commit()
    conn.close()
    agora = datetime(2026, 9, 27, 15, 45, tzinfo=BRASILIA)
    # Aos 20' ainda nao: o jogo contou quase nada.
    assert auto.montar_ao_vivo_se_der([_rolando(1, 20)], db, agora,
                                      pasta=tmp_path) is None
    b = auto.montar_ao_vivo_se_der([_rolando(1, 45)], db, agora, pasta=tmp_path)
    assert b and len(b["selecoes"]) == 1
    # Empate so depois dos 60'.
    assert b["selecoes"][0]["chave"] != "draw"


def test_ja_tem_ao_vivo_so_com_biblioteca_padrao(tmp_path):
    from ferramentas import ja_tem_ao_vivo

    db = tmp_path / "h.db"
    agora = datetime(2026, 9, 27, 16, 0, tzinfo=BRASILIA)
    assert not ja_tem_ao_vivo.ja_tem(db, agora)
    bilhetes.gravar_no_banco(db, "2026-09-27", [{"tipo": "arriscada", "selecoes": []}])
    assert not ja_tem_ao_vivo.ja_tem(db, agora)
    bilhetes.gravar_no_banco(db, "2026-09-27", [{"tipo": "ao_vivo", "selecoes": []}],
                             acrescentar=True)
    assert not ja_tem_ao_vivo.ja_tem(db, agora)  # 1 de 3
    mais_dois = [{"tipo": "ao_vivo", "selecoes": []}] * 2
    bilhetes.gravar_no_banco(db, "2026-09-27", mais_dois, acrescentar=True)
    assert ja_tem_ao_vivo.ja_tem(db, agora)
    # 23h de Brasilia ja e o dia seguinte em UTC: o dia continua o de Brasilia.
    assert ja_tem_ao_vivo.ja_tem(db, datetime(2026, 9, 28, 2, 0, tzinfo=UTC))


def test_ao_vivo_com_estatisticas_e_ate_tres_no_dia(tmp_path):
    import json as _json

    db = tmp_path / "h.db"
    extras = _json.dumps({"cartoes": [2.2, 2.4, 1.0], "escanteios": [5.5, 4.5, 1.4]})
    conn = banco._abrir(db)
    for fid in (1, 2, 3, 4):
        conn.execute(
            "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo,"
            " liga, casa, fora, lambda_casa, lambda_fora, extras)"
            " VALUES (?, 'x', 'x', '2026-09-27T18:00:00Z', 'L', 'A', 'B', 1.5, 1.1, ?)",
            (fid, extras))
    conn.commit()
    conn.close()
    lance = {"tipo": "amarelo", "lado": "casa", "minuto": "1'", "jogador": "",
             "placar": [0, 0]}
    detalhe = {"lances": [lance] * 3, "estatisticas": {"escanteios": [4, 3]}}
    agora = datetime(2026, 9, 27, 16, 0, tzinfo=BRASILIA)
    feitos = []
    for rodada, fid in enumerate((1, 2, 3, 4)):
        momento = agora + timedelta(hours=rodada)
        b = auto.montar_ao_vivo_se_der([_rolando(fid, 60)], db, momento,
                                       pasta=tmp_path, detalhar=lambda _f: detalhe)
        feitos.append(b)
    # Tres no dia, cada um num jogo; o quarto ja nao sai.
    assert [b is not None for b in feitos] == [True, True, True, False]
    assert feitos[1]["nome"] == "Ao vivo 2"
    mercados = [s["mercado"] for b in feitos[:3] for s in b["selecoes"]]
    assert all("aos 60'" in m for m in mercados)
    # Logo depois de um, o proximo espera o intervalo.
    assert auto.montar_ao_vivo_se_der([_rolando(9, 60)], db, agora + timedelta(hours=2,
                                      minutes=10), pasta=tmp_path) is None


def test_faixas_das_selecoes_comparam_o_dito_com_o_que_bateu(db):
    conferidos = bilhetes.conferir([
        _bilhete(_selecao(1, "over_1_5", 0.8)),   # bateu
        _bilhete(_selecao(2, "btts", 0.5)),       # bateu
        _bilhete(_selecao(3, "home_win", 0.6)),   # nao bateu
    ], db)
    faixas = {f["faixa"]: f for f in bilhetes.resumo(conferidos)["faixas"]}
    assert faixas["80% a 90%"]["bateu"] == 1.0
    assert faixas["60% a 70%"] == {"faixa": "60% a 70%", "selecoes": 1,
                                   "previsto": 0.6, "bateu": 0.0}
