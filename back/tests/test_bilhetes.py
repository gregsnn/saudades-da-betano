"""
Os bilhetes: a conferencia pelo banco, a selecao anulada e os pontos.

O que mais importa: bilhete que bate vale 1/chance, entao a media dos
pontos e 1 quando as chances estao certas - e o que faz os pontos medirem
o modelo.
"""

import json
import math

import pytest

import banco
from casos import bilhetes as guardados
from casos import bilhetes_automaticos as casos_auto
from modelo import bilhetes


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
    [b] = guardados.conferir([_bilhete(_selecao(1, "over_1_5", 0.8),
                                      _selecao(2, "btts", 0.5))], db)
    assert b["situacao"] == "bateu"
    assert b["chance"] == pytest.approx(0.4)
    assert b["pontos"] == pytest.approx(2.5)


def test_uma_selecao_errada_zera_o_bilhete(db):
    [b] = guardados.conferir([_bilhete(_selecao(1, "over_1_5", 0.8),
                                      _selecao(3, "home_win", 0.6))], db)
    assert b["situacao"] == "nao_bateu" and b["pontos"] == 0


def test_selecao_sem_resultado_espera(db):
    [b] = guardados.conferir([_bilhete(_selecao(1, "over_1_5", 0.8),
                                      _selecao(9, "btts", 0.5))], db)
    assert b["situacao"] == "aguardando" and b["pontos"] is None


def test_selecao_montada_depois_do_inicio_e_anulada(db):
    [b] = guardados.conferir([_bilhete(
        _selecao(1, "over_1_5", 0.8),
        _selecao(2, "btts", 0.5, inicio="2026-09-27T09:00:00.000Z"),
    )], db)
    assert [s["situacao"] for s in b["selecoes"]] == ["bateu", "anulada"]
    assert b["chance"] == pytest.approx(0.8)
    assert b["pontos"] == pytest.approx(1.25)


def test_resumo_espera_um_ponto_por_bilhete(db):
    conferidos = guardados.conferir([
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
    conferidos = guardados.conferir([b], db)
    assert conferidos[0]["pontos"] == pytest.approx(25)
    r = bilhetes.resumo(conferidos)
    assert r["pontos_esperados"] == 10
    assert r["desvio"] == pytest.approx(10 * math.sqrt(0.6 / 0.4))


def test_le_os_arquivos_de_cada_dia(tmp_path):
    (tmp_path / "2026-09-27.json").write_text(json.dumps([
        {"nome": "Simples", "criado_em": "x", "selecoes": []},
    ]), encoding="utf-8")
    assert guardados.ler(tmp_path)[0]["dia"] == "2026-09-27"


# --------------------------------------------------------------------------
# Os automaticos e o porque de cada falha
# --------------------------------------------------------------------------

from datetime import UTC, datetime, timedelta  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

from modelo import bilhetes_automaticos as auto  # noqa: E402
from modelo.bilhetes_automaticos import ao_vivo as gerador_ao_vivo  # noqa: E402
from modelo.bilhetes_automaticos import comum, multiplas, simples  # noqa: E402

BRASILIA = ZoneInfo("America/Sao_Paulo")


def _jogo(fid, hora="18:00", confianca="alta", **chances):
    return {"fixture_id": fid, "utc_date": f"2026-09-27T{hora}:00Z", "league": "L",
            "home": f"Casa{fid}", "away": f"Fora{fid}", "confidence": confianca,
            **chances}


def test_fica_de_fora_jogo_que_ja_vai_comecar_e_confianca_baixa():
    agora = datetime(2026, 9, 27, 6, 10, tzinfo=BRASILIA)  # 09:10 UTC
    jogos = [_jogo(1, hora="09:20", home_win=0.6), _jogo(2, confianca="baixa",
                                                          home_win=0.6)]
    assert comum._jogos_do_dia(jogos, agora.date(), agora) == []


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
    [b] = guardados.conferir([_bilhete(_selecao(3, "home_win", 0.6))], db)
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
    [b] = guardados.conferir([_bilhete(s)], db)
    assert b["situacao"] == "aguardando"
    banco.conferir_extras(db, {5: {"cartoes": (1, 0)}})
    [b] = guardados.conferir([_bilhete(s)], db)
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
    assert banco.contagens_da_bsd(db, [1, 2]) == {1: {"cartoes": (0, 2)}}


def test_estatistica_so_por_tempo_soma_os_dois_tempos(tmp_path):
    db = tmp_path / "h.db"
    conn = banco._abrir(db)
    for fid in (1, 2):
        conn.execute(
            "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo,"
            " gols_casa, gols_fora) VALUES (?, 'x', 'x', 'x', 0, 0)", (fid,))
    conn.commit()
    conn.close()
    por_tempo = {"1t": {"escanteios": [3, 0], "faltas": [3, 5]},
                 "2t": {"escanteios": [3, 3]}}
    banco.guardar_depois_do_jogo(db, {
        1: {"lances": [], "estatisticas": {"por_tempo": por_tempo, "versao": 2}},
        2: {"lances": [], "estatisticas": {"escanteios": [9, 9], "versao": 2,
                                           "por_tempo": por_tempo}}})
    contagens = banco.contagens_da_bsd(db, [1, 2])
    # Falta um tempo das faltas: nada. O bloco do jogo todo, quando existe, manda.
    assert contagens[1]["escanteios"] == (6, 3) and "faltas" not in contagens[1]
    assert contagens[2]["escanteios"] == (9, 9)


# --------------------------------------------------------------------------
# A banca
# --------------------------------------------------------------------------


def _conferido(dia, situacao, chance=0.1, valor=10.0, hora="10"):
    pontos = valor / chance if situacao == "bateu" else (
        0.0 if situacao == "nao_bateu" else None)
    return {"dia": dia, "criado_em": f"{dia}T{hora}:00:00Z", "valor": valor,
            "chance": chance, "situacao": situacao, "pontos": pontos}


def test_banca_aposta_a_fracao_do_dia_e_paga_a_odd_justa():
    dia1 = [_conferido("2026-09-27", "bateu", chance=0.25),        # +3 (4 - 1)
            _conferido("2026-09-27", "nao_bateu", hora="11")]      # -1
    dia2 = [_conferido("2026-09-28", "nao_bateu")]
    banca = bilhetes.aplicar_banca(dia1 + dia2)
    # Dia 1: aposta 1 (0,1% de 1.000): 1.000 + 3 - 1 = 1.002.
    assert dia1[0]["aposta"] == 1.0 and dia1[0]["movimento"] == pytest.approx(3.0)
    assert banca["historico"][0] == {"dia": "2026-09-27", "banca": 1002.0}
    # Dia 2: a aposta ja e 0,1% de 1.002.
    assert dia2[0]["aposta"] == pytest.approx(1.002)
    assert banca["atual"] == pytest.approx(1000.998, abs=0.01)
    assert banca["maior"] == 1002.0 and banca["menor"] == 1000.0


def test_banca_nao_quebra_nem_com_um_dia_inteiro_perdido():
    bs = [_conferido(f"2026-09-{d:02d}", "nao_bateu", hora=f"{h:02d}")
          for d in range(1, 31) for h in range(24)]
    banca = bilhetes.aplicar_banca(bs)
    assert 0 < banca["atual"] < 1000


def test_aposta_sai_da_banca_na_entrada_e_anulado_devolve():
    # 1.000: um bilhete em jogo (1 apostado) e um anulado (a aposta volta).
    bs = [_conferido("2026-09-27", "aguardando"), _conferido("2026-09-27", "anulado")]
    banca = bilhetes.aplicar_banca(bs)
    assert banca["atual"] == 999.0
    assert banca["em_jogo"] == 1.0
    assert bs[0]["movimento"] is None and bs[1]["movimento"] == 0.0


def test_exemplo_do_dono_coloca_1_ganha_2_fica_1001():
    em_jogo = [_conferido("2026-09-27", "aguardando", chance=0.5)]
    assert bilhetes.aplicar_banca(em_jogo)["atual"] == 999.0
    bateu = [_conferido("2026-09-27", "bateu", chance=0.5)]
    banca = bilhetes.aplicar_banca(bateu)
    assert banca["atual"] == 1001.0 and banca["em_jogo"] == 0.0
    caiu = [_conferido("2026-09-27", "nao_bateu", chance=0.5)]
    assert bilhetes.aplicar_banca(caiu)["atual"] == 999.0


def test_placar_em_dinheiro_da_banca():
    bs = [_conferido("2026-09-27", "bateu", chance=0.5),
          _conferido("2026-09-27", "nao_bateu", chance=0.5)]
    bilhetes.aplicar_banca(bs)
    from modelo.bilhetes.placar import _placar

    placar = _placar(bs)
    assert placar["apostado"] == pytest.approx(2.0)
    assert placar["voltou"] == pytest.approx(2.0)
    assert placar["pontos_esperados"] == 20.0      # os pontos seguem em 10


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
    jogos = [_jogo(i, total_2_or_3=0.47, home_win_by_1=0.44 + i / 200,
                   home_win_by_2=0.5 - i / 200, home_not_lose_by_2=0.8,
                   lambda_home=1.3, lambda_away=1.0) for i in range(8)]
    agora = datetime(2026, 9, 27, 6, 10, tzinfo=BRASILIA)
    margem = next(e for e in multiplas.ESTRATEGIAS_ARRISCADAS
                  if e[0] == "Margem e handicap")
    elegiveis = comum._jogos_do_dia(jogos, agora.date(), agora)
    b = multiplas._um_bilhete(elegiveis, comum.Usos(), margem,
                         multiplas.ARRISCADA, "arriscada", "M", agora)
    chaves = [s["chave"] for s in b["selecoes"]]
    assert len(set(chaves)) == len(chaves)


def test_multipla_deixa_a_linha_exagerada_fora_das_pernas():
    # 62% com a liga em 50%: a linha que o modelo exagera nao entra na perna.
    jogos = [_jogo(i, over_2_5=0.62, base_completa={"over_2_5": 0.50})
             for i in range(8)]
    agora = datetime(2026, 9, 27, 6, 10, tzinfo=BRASILIA)
    estrategia = ("T", "d", multiplas._entre(0.5, 0.7, "over_2_5", preferida=0.6))
    elegiveis = comum._jogos_do_dia(jogos, agora.date(), agora)
    assert multiplas._um_bilhete(elegiveis, comum.Usos(), estrategia,
                                 multiplas.ARRISCADA, "arriscada", "M", agora) is None


def test_fator_medido_corrige_a_multiplicacao(monkeypatch):
    # Vitoria por 2 ou mais com muitos amarelos: jogo decidido esfria.
    monkeypatch.setattr(bilhetes.selecoes, "FATORES",
                        {"home_win_by_2|cartoes_over_4_5": 0.8})
    jogo = {"lambda_home": 2.0, "lambda_away": 0.8, "cartoes_over_4_5": 0.5}
    so_gol = bilhetes.chance_conjunta(jogo, ["home_win_by_2"])
    juntos = bilhetes.chance_conjunta(jogo, ["home_win_by_2", "cartoes_over_4_5"])
    assert juntos == pytest.approx(so_gol * 0.5 * 0.8)
    assert bilhetes.fator_do_par("cartoes_over_4_5", "home_win_by_2") == 0.8


def test_roteiro_espelha_para_o_favorito_visitante_e_so_entra_com_perfil():
    assert multiplas._do_lado("fora", "home_win_by_2") == "away_win_by_2"
    fora = multiplas._do_lado("fora", "escanteios_casa_over_4_5")
    assert fora == "escanteios_fora_over_4_5"
    assert multiplas._do_lado("fora", "draw_or_away") == "home_or_draw"
    assert multiplas._do_lado("fora", "under_2_5") == "under_2_5"
    roteiros = next(e for e in multiplas.ESTRATEGIAS_ARRISCADAS
                    if e[0] == "Roteiros")[2]
    sem_favorito = {"lambda_home": 1.2, "lambda_away": 1.2, "home_win": 0.36,
                    "away_win": 0.36, "btts": 0.5, "escanteios_over_9_5": 0.5,
                    "escanteios_casa_over_4_5": 0.5, "cartoes_over_3_5": 0.6}
    nomes = {multiplas.NOME_DO_ROTEIRO[c] for c, _ in roteiros(sem_favorito)}
    assert "Massacre" not in nomes and "Jogo aberto" in nomes


def _rolando(fid, minuto, casa=0, fora=0, status="IN_PLAY"):
    return {"id": fid, "status": status, "minute": minuto,
            "score": {"fullTime": {"home": casa, "away": fora}}}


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
    sem = [e[0] for e in multiplas._em_rodizio(dia)]
    vereditos = {sem[0]: "abaixo", sem[-1]: "acima"}
    com = [e[0] for e in multiplas._em_rodizio(dia, vereditos)]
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


def test_faixas_das_selecoes_comparam_o_dito_com_o_que_bateu(db):
    conferidos = guardados.conferir([
        _bilhete(_selecao(1, "over_1_5", 0.8)),   # bateu
        _bilhete(_selecao(2, "btts", 0.5)),       # bateu
        _bilhete(_selecao(3, "home_win", 0.6)),   # nao bateu
    ], db)
    faixas = {f["faixa"]: f for f in bilhetes.resumo(conferidos)["faixas"]}
    assert faixas["80% a 90%"]["bateu"] == 1.0
    assert faixas["60% a 70%"] == {"faixa": "60% a 70%", "selecoes": 1,
                                   "previsto": 0.6, "bateu": 0.0}



# --------------------------------------------------------------------------
# O volume do dia: uma simples por jogo, multiplas, ao vivo
# --------------------------------------------------------------------------


def _dia_de_jogos(n=18, hora="23:00"):
    return [
        _jogo(i, hora=hora, home_win=0.5 + i / 60, away_win=0.2,
              home_or_draw=0.7 + i / 100, draw_or_away=0.5, under_2_5=0.55 + i / 70,
              under_3_5=0.78, over_1_5=0.76 + i / 200, over_2_5=0.45 - i / 100,
              btts=0.45 + i / 90, home_scores=0.8, away_scores=0.66,
              home_clean_sheet=0.34, away_clean_sheet=0.2,
              lambda_home=1.4 + i / 50, lambda_away=1.0,
              cartoes_over_3_5=0.6 + i / 100, cartoes_over_5_5=0.3,
              escanteios_over_9_5=0.5, escanteios_over_11_5=0.25)
        for i in range(n)
    ]


def _sem_contradicao(bilhetes_do_dia):
    por_jogo = {}
    for b in bilhetes_do_dia:
        for s in b["selecoes"]:
            por_jogo.setdefault(s["fixture_id"], []).append(s["chave"])
    for fid, chaves in por_jogo.items():
        assert len(chaves) <= comum.MAXIMO_POR_JOGO
        for i, chave in enumerate(chaves):
            assert not comum._contradiz((1.5, 1.0), chaves[:i], chave), (fid, chaves)


def test_todo_jogo_ganha_uma_simples_e_cada_multipla_cai_no_degrau_do_nome():
    jogos = _dia_de_jogos()
    agora = datetime(2026, 9, 27, 6, 10, tzinfo=BRASILIA)
    montados = auto.montar(jogos, agora)
    simples = [b for b in montados if b["tipo"] == "simples"]
    com_simples = {b["selecoes"][0]["fixture_id"] for b in simples}
    assert com_simples == {j["fixture_id"] for j in jogos}
    niveis = [b for b in montados if b["tipo"] == "segura"]
    bingos = [b for b in montados if b["tipo"] == "arriscada"]
    assert niveis and bingos
    for b in niveis + simples:
        chance = math.prod(s["prob"] for s in b["selecoes"])
        # O nome e o selo contam o mesmo nivel.
        assert b["estrategia"].endswith(bilhetes.nivel_de(chance)), b["nome"]
    for b in niveis:
        assert len(b["selecoes"]) >= 2
    for b in bingos:
        chance = math.prod(s["prob"] for s in b["selecoes"])
        assert multiplas.ARRISCADA.minima <= chance <= multiplas.ARRISCADA.maxima
        assert bilhetes.nivel_de(chance) == "bingo"
    _sem_contradicao(montados)


def test_as_faixas_ficam_dentro_do_degrau_do_nome():
    faixas = [(n, f) for n, _, _, f in multiplas.MULTIPLAS_POR_FAIXA]
    faixas += [(n, f) for n, f, _, _ in simples.NIVEIS_DA_SIMPLES]
    faixas += list(gerador_ao_vivo.NIVEIS_AO_VIVO)
    for nome, faixa in faixas:
        nivel = nome.split()[-1]
        assert bilhetes.nivel_de(faixa.minima) == nivel, nome
        assert bilhetes.nivel_de(faixa.maxima) == nivel, nome


def test_nome_de_nivel_segue_a_chance_gravada(tmp_path):
    db = tmp_path / "h.db"
    guardados.gravar_no_banco(db, "2026-09-27", [
        # Da escada antiga: "segura" de 62% e barbada; "bingo" de 25%, zebra.
        {"nome": "Ao vivo 1 · 2º tempo · A x B", "estrategia": "Ao vivo segura",
         "tipo": "ao_vivo", "selecoes": [{"fixture_id": 1, "chave": "over_0_5",
                                          "prob": 0.62}]},
        {"nome": "Ao vivo 2 · 2º tempo · A x B", "estrategia": "Ao vivo bingo",
         "tipo": "ao_vivo", "selecoes": [{"fixture_id": 1, "chave": "draw",
                                          "prob": 0.25}]},
        {"nome": "Ao vivo 3 · A x B + C x D", "estrategia": "Ao vivo bingo",
         "tipo": "ao_vivo", "selecoes": [
             {"fixture_id": 1, "chave": "draw", "prob": 0.3},
             {"fixture_id": 2, "chave": "draw", "prob": 0.3}]},
        {"nome": "Múltipla equilibrada 1", "estrategia": "Múltipla equilibrada",
         "tipo": "segura", "selecoes": [
             {"fixture_id": 1, "chave": "over_0_5", "prob": 0.8},
             {"fixture_id": 2, "chave": "over_0_5", "prob": 0.76}]},
    ])
    lidos = guardados.ler_do_banco(db, "2026-09-27")
    assert [b["estrategia"] for b in lidos] == [
        "Ao vivo barbada", "Ao vivo zebra", "Ao vivo bingo", "Múltipla barbada"]
    assert lidos[3]["nome"] == "Múltipla barbada 1"


def test_contradicao_pela_tabela_de_placares_e_pelas_linhas():
    lambdas = (1.5, 1.0)
    assert comum._contradiz(lambdas, ["home_win"], "draw_or_away")
    assert comum._contradiz(lambdas, ["under_1_5"], "over_2_5+cartoes_over_3_5")
    assert comum._contradiz(lambdas, ["cartoes_over_4_5"], "cartoes_under_3_5")
    assert comum._contradiz(lambdas, ["btts"], "btts")  # o mesmo mercado de novo
    assert not comum._contradiz(lambdas, ["home_win"], "over_1_5")
    assert not comum._contradiz(lambdas, ["cartoes_over_2_5"], "cartoes_under_4_5")


def test_monta_uma_vez_por_dia_e_convive_com_os_feitos_a_mao(tmp_path):
    db = tmp_path / "h.db"
    jogos = _dia_de_jogos(8)
    # Feito a mao: Casa0 vence. O automatico nao pode torcer contra.
    (tmp_path / "2026-09-27.json").write_text(json.dumps([
        _bilhete(_selecao(0, "home_win", 0.5, inicio="2026-09-27T23:00:00Z"))
    ]), encoding="utf-8")
    cedo = datetime(2026, 9, 27, 5, 0, tzinfo=BRASILIA)
    assert casos_auto.montar_se_for_a_hora(jogos, db, cedo, pasta=tmp_path) == []
    hora = datetime(2026, 9, 27, 6, 10, tzinfo=BRASILIA)
    primeira = casos_auto.montar_se_for_a_hora(jogos, db, hora, pasta=tmp_path)
    assert primeira
    assert casos_auto.montar_se_for_a_hora(jogos, db, hora, pasta=tmp_path) == []
    do_jogo_0 = [s["chave"] for b in primeira for s in b["selecoes"]
                 if s["fixture_id"] == 0]
    for chave in do_jogo_0:
        assert not comum._contradiz((1.4, 1.0), ["home_win"], chave)


def _com_previsao(db, fixture_ids, extras=None):
    """extras: {familia: [media da casa, do visitante, dispersao]}."""
    from banco import detalhes_do_jogo

    conn = banco._abrir(db)
    for fid in fixture_ids:
        conn.execute(
            "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo,"
            " liga, casa, fora, lambda_casa, lambda_fora)"
            " VALUES (?, 'x', 'x', '2026-09-27T18:00:00Z', 'L', ?, ?, 1.5, 1.1)",
            (fid, f"Casa{fid}", f"Fora{fid}"))
        detalhes_do_jogo.gravar_extras(conn, fid, extras)
    conn.commit()
    conn.close()


def test_ao_vivo_uma_simples_por_momento_de_cada_jogo_e_nao_se_anula(tmp_path):
    db = tmp_path / "h.db"
    _com_previsao(db, (1, 2, 3, 4))
    agora = datetime(2026, 9, 27, 16, 0, tzinfo=BRASILIA)
    partidas = [_rolando(1, 35), _rolando(2, 62), _rolando(3, 8),
                _rolando(4, 89)]
    todos = casos_auto.montar_ao_vivo_se_der(partidas, db, agora, pasta=tmp_path)
    novos = [b for b in todos if len(b["selecoes"]) == 1]
    # Os de 8' e 89' ficam fora dos momentos.
    assert sorted(b["selecoes"][0]["fixture_id"] for b in novos) == [1, 2]
    momentos = {b["selecoes"][0]["fixture_id"]: b["selecoes"][0]["ao_vivo"]["momento"]
                for b in novos}
    assert momentos == {1: "1º tempo", 2: "2º tempo"}
    # No 1o tempo entram os gols ate o intervalo e os do jogo inteiro: cedo,
    # 0x0, ha opcao barbada (60%+), e nao so zebra.
    previsto = banco.previsoes_dos_jogos(db, [1])[1]
    chances, _ = gerador_ao_vivo._chances_ao_vivo(_rolando(1, 15), previsto, {}, None)
    assert any(k.startswith("ht_") for k in chances)
    assert any(0.60 <= v <= 0.85 for v in chances.values())
    assert len({b["estrategia"] for b in novos}) == 2          # niveis diferentes
    # O mesmo momento do mesmo jogo nao ganha outra simples...
    de_novo = casos_auto.montar_ao_vivo_se_der(partidas, db, agora, pasta=tmp_path)
    assert all(len(b["selecoes"]) > 1 for b in de_novo)
    # ...mas o momento seguinte ganha, com outro mercado.
    [reta] = casos_auto.montar_ao_vivo_se_der([_rolando(2, 80)], db, agora,
                                              pasta=tmp_path)
    assert reta["selecoes"][0]["ao_vivo"]["momento"] == "Reta final"
    assert reta["selecoes"][0]["chave"] != next(
        b for b in novos if b["selecoes"][0]["fixture_id"] == 2)["selecoes"][0]["chave"]
    conferidos = guardados.conferir(guardados.ler_do_banco(db, "2026-09-27"), db)
    assert all(s["situacao"] == "aguardando" for b in conferidos for s in b["selecoes"])


def test_ao_vivo_cabe_mesmo_com_o_jogo_cheio_de_bilhetes_de_antes(tmp_path):
    # O jogo ja esta na simples e em duas multiplas (as tres vagas de antes
    # do jogo): o ao vivo tem as vagas dele.
    db = tmp_path / "h.db"
    _com_previsao(db, (1,))
    agora = datetime(2026, 9, 27, 16, 0, tzinfo=BRASILIA)
    de_antes = [_bilhete(_selecao(1, chave, 0.5, inicio="2026-09-27T18:00:00Z"))
                for chave in ("over_1_5", "btts", "home_win")]
    guardados.gravar_no_banco(db, "2026-09-27", de_antes)
    assert casos_auto.montar_ao_vivo_se_der([_rolando(1, 62)], db, agora,
                                            pasta=tmp_path)


def test_ao_vivo_com_estatisticas_do_detalhe(tmp_path):
    db = tmp_path / "h.db"
    _com_previsao(db, (1,), {"cartoes": [2.2, 2.4, 1.0],
                             "escanteios": [5.5, 4.5, 1.4]})
    lance = {"tipo": "amarelo", "lado": "casa", "minuto": "1'", "jogador": "",
             "placar": [0, 0]}
    detalhe = {"lances": [lance] * 3, "estatisticas": {"escanteios": [4, 3]}}
    agora = datetime(2026, 9, 27, 16, 0, tzinfo=BRASILIA)
    [b] = casos_auto.montar_ao_vivo_se_der([_rolando(1, 60)], db, agora, pasta=tmp_path,
                                     detalhar=lambda _p: detalhe)
    chances, _ = gerador_ao_vivo._chances_ao_vivo(
        _rolando(1, 60), banco.previsoes_dos_jogos(db, [1])[1], {}, detalhe)
    assert "cartoes_over_4_5" in chances and "escanteios_over_9_5" in chances
    assert b["selecoes"][0]["prob"] == pytest.approx(chances[b["selecoes"][0]["chave"]],
                                                     abs=1e-4)


def test_simples_nao_tem_parte_redundante():
    jogo = {"lambda_home": 1.4, "lambda_away": 1.1}
    assert simples._redundante(jogo, ["under_2_5", "under_3_5"],
                            bilhetes.chance_conjunta(jogo, ["under_2_5", "under_3_5"]))
    assert simples._redundante(jogo, ["over_1_5", "over_2_5"],
                            bilhetes.chance_conjunta(jogo, ["over_1_5", "over_2_5"]))
    chance = bilhetes.chance_conjunta(jogo, ["home_win", "over_2_5"])
    assert not simples._redundante(jogo, ["home_win", "over_2_5"], chance)


def test_simples_deixa_de_fora_a_linha_exagerada_acima_do_normal():
    jogo = {"over_2_5": 0.62, "btts": 0.58, "under_3_5": 0.80,
            "base_completa": {"over_2_5": 0.50, "btts": 0.56, "under_3_5": 0.70}}
    # 62% com a liga em 50%: 12 pontos acima, na faixa em que o modelo exagera.
    assert simples._exagerada(jogo, "over_2_5", 0.62)
    assert not simples._exagerada(jogo, "btts", 0.58)          # 2 pontos: no normal
    assert not simples._exagerada(jogo, "under_3_5", 0.80)     # acima de 75%: vale
    assert not simples._exagerada(jogo, "home_win", 0.62)      # familia nao medida
    partes = [c for lista in simples._partes_do_jogo(jogo).values() for c, _ in lista]
    assert "over_2_5" not in partes and "btts" in partes


def test_exagero_tambem_com_a_base_resumida_do_jogos_json():
    # jogos.json nao leva base_completa, so a base dos mercados principais:
    # "menos de" e "nao leva gol" saem dos contrarios.
    jogo = {"base": {"over_2_5": 0.52, "away_scores": 0.70}}
    assert simples._exagerada(jogo, "under_2_5", 0.60)          # 12 pts acima de 48%
    assert simples._exagerada(jogo, "home_clean_sheet", 0.40) is False  # fora da faixa
    assert not simples._exagerada(jogo, "over_2_5", 0.54)       # 2 pts: no normal


def test_pipeline_leve_monta_os_do_dia_com_o_jogos_json(tmp_path, monkeypatch):
    import atualizar_ao_vivo
    from nucleo import opcoes

    monkeypatch.setattr(opcoes, "PASTA_DADOS", tmp_path)
    monkeypatch.setattr(opcoes, "BANCO", tmp_path / "h.db")
    (tmp_path / "jogos.json").write_text(json.dumps(_dia_de_jogos(8)), encoding="utf-8")
    hora = datetime(2026, 9, 27, 6, 20, tzinfo=BRASILIA)
    monkeypatch.setattr(casos_auto, "montar_se_for_a_hora",
                        lambda previsoes, *_resto: previsoes[:2])
    assert len(atualizar_ao_vivo.os_do_dia_se_faltarem(hora)) == 2


def test_bilhete_gravado_com_nome_velho_e_lido_com_o_novo(tmp_path):
    db = tmp_path / "h.db"
    guardados.gravar_no_banco(db, "2026-09-27", [
        {"nome": "Segura 2", "estrategia": "Segura", "tipo": "segura", "selecoes": []},
        {"nome": "Simples segura · A x B", "estrategia": "Simples segura",
         "tipo": "simples", "selecoes": []},
        {"nome": "Ao vivo 3 · 2º tempo · A x B", "estrategia": "Ao vivo bingo",
         "tipo": "ao_vivo", "selecoes": []},
    ])
    lidos = guardados.ler_do_banco(db, "2026-09-27")
    assert [(b["nome"], b["estrategia"]) for b in lidos] == [
        ("Múltipla equilibrada 2", "Múltipla equilibrada"),
        ("Simples equilibrada · A x B", "Simples equilibrada"),
        ("Ao vivo 3 · 2º tempo · A x B", "Ao vivo zebra"),
    ]


def test_simples_os_quatro_niveis_andam_juntos(monkeypatch):
    # Todo nivel cabe em todo jogo: a divisao sai igual (o com menos primeiro).
    def uma_por_nivel(_jogo, faixa, _borda):
        return [(f"chave_{faixa.alvo:.3f}", faixa.alvo)]

    monkeypatch.setattr(simples, "_simples_do_jogo", uma_por_nivel)
    jogos = [{"fixture_id": i, "utc_date": f"2026-09-28T{10 + i:02d}:00:00Z",
              "home": f"C{i}", "away": f"F{i}", "league": "L"} for i in range(8)]
    monkeypatch.setattr(bilhetes, "selecao_de", lambda _jogo, chave: {"chave": chave})
    agora = datetime(2026, 9, 28, 6, 10, tzinfo=BRASILIA)
    feitas = simples.montar_simples(jogos, agora, comum.Usos(maximo=1))
    contagem = {n: sum(b["estrategia"] == n for b in feitas)
                for n, *_ in simples.NIVEIS_DA_SIMPLES}
    assert set(contagem.values()) == {2}
    # Com vaga nos jogos, a segunda volta leva cada nivel a cota do dia.
    feitas = simples.montar_simples(jogos, agora, comum.Usos())
    contagem = {n: sum(b["estrategia"] == n for b in feitas)
                for n, *_ in simples.NIVEIS_DA_SIMPLES}
    assert set(contagem.values()) == {comum.POR_DIA_ATRASADO}


def test_selo_que_ja_tem_os_30_da_a_vez_aos_atrasados(monkeypatch):
    def uma_por_nivel(_jogo, faixa, _borda):
        return [(f"chave_{faixa.alvo:.3f}", faixa.alvo)]

    monkeypatch.setattr(simples, "_simples_do_jogo", uma_por_nivel)
    monkeypatch.setattr(bilhetes, "selecao_de", lambda _jogo, chave: {"chave": chave})
    jogos = [{"fixture_id": i, "utc_date": f"2026-09-28T{10 + i // 6:02d}:{i % 6}0:00Z",
              "home": f"C{i}", "away": f"F{i}", "league": "L"} for i in range(12)]
    agora = datetime(2026, 9, 28, 6, 10, tzinfo=BRASILIA)
    ja_tem = {"simples · equilibrada": 32, "simples · barbada": 9}
    feitas = simples.montar_simples(jogos, agora, comum.Usos(maximo=1), ja_tem)
    por_nivel = {n: sum(b["estrategia"] == n for b in feitas)
                 for n, *_ in simples.NIVEIS_DA_SIMPLES}
    # Um jogo, uma simples: a equilibrada (ja julgavel) fica so com a cota
    # dela e os atrasados levam o resto.
    assert por_nivel["Simples equilibrada"] == comum.POR_DIA_EM_DIA
    assert sum(por_nivel.values()) == 12
    assert comum.selo_do_nome("Múltipla barbada") == "múltipla · barbada"
    assert comum.cota_do_selo("múltipla · barbada", {"múltipla · barbada": 4}) == \
        comum.POR_DIA_ATRASADO


def test_defesas_so_por_goleiro_nas_escolhas_mas_conferidas_no_total():
    from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS, MERCADOS_OFERECIDOS

    # O total dos dois goleiros quase nao existe nas casas: fora das escolhas...
    assert "defesas_over_7_5" not in MERCADOS_OFERECIDOS
    assert "defesas_casa_over_2_5" in MERCADOS_OFERECIDOS
    # ...mas segue no modelo, para o que ja foi gravado ser conferido.
    assert "defesas_over_7_5" in MERCADOS_DOS_EXTRAS
    # Os outros totais continuam (as casas vendem).
    assert "escanteios_over_9_5" in MERCADOS_OFERECIDOS
    assert "chutes_no_gol_over_8_5" in MERCADOS_OFERECIDOS


def test_ao_vivo_varia_o_mercado_entre_jogos_parecidos(tmp_path):
    # Quatro jogos iguais no mesmo minuto: nao saem quatro vezes o mesmo mercado.
    db = tmp_path / "h.db"
    _com_previsao(db, (1, 2, 3, 4))
    agora = datetime(2026, 9, 27, 16, 0, tzinfo=BRASILIA)
    partidas = [_rolando(i, 15) for i in (1, 2, 3, 4)]
    todos = casos_auto.montar_ao_vivo_se_der(partidas, db, agora, pasta=tmp_path)
    novos = [b for b in todos if len(b["selecoes"]) == 1]
    chaves = [b["selecoes"][0]["chave"] for b in novos]
    assert len(novos) == 4 and len(set(chaves)) >= 3
    # Os tres niveis andando juntos: nenhum repete antes dos tres saírem.
    assert len({b["estrategia"] for b in novos[:3]}) == 3


def test_ao_vivo_de_varios_jogos_um_mercado_de_cada(tmp_path):
    db = tmp_path / "h.db"
    _com_previsao(db, (1, 2, 3, 4))
    agora = datetime(2026, 9, 27, 16, 0, tzinfo=BRASILIA)
    partidas = [_rolando(1, 20), _rolando(2, 55), _rolando(3, 60), _rolando(4, 75)]
    todos = casos_auto.montar_ao_vivo_se_der(partidas, db, agora, pasta=tmp_path)
    varios = [b for b in todos if len(b["selecoes"]) > 1]
    assert 1 <= len(varios) <= gerador_ao_vivo.MULTIPLAS_AO_VIVO_POR_LEITURA
    for b in varios:
        jogos = [s["fixture_id"] for s in b["selecoes"]]
        assert len(set(jogos)) == len(jogos)                 # um mercado por jogo
        assert b["tipo"] == "ao_vivo" and b["estrategia"].startswith("Ao vivo")
    # Cada jogo em um so de varios por leitura.
    jogos = [s["fixture_id"] for b in varios for s in b["selecoes"]]
    assert len(set(jogos)) == len(jogos)
    # Os jogos que entraram num de varios ainda tem a sua simples.
    simples = {b["selecoes"][0]["fixture_id"] for b in todos if len(b["selecoes"]) == 1}
    assert set(jogos) <= simples


def test_ao_vivo_de_varios_jogos_sai_de_meia_em_meia_hora(tmp_path):
    db = tmp_path / "h.db"
    _com_previsao(db, (1, 2, 3, 4))
    agora = datetime(2026, 9, 27, 16, 0, tzinfo=BRASILIA)
    partidas = [_rolando(1, 20), _rolando(2, 55), _rolando(3, 60), _rolando(4, 75)]

    def de_varios(minutos):
        return [b for b in casos_auto.montar_ao_vivo_se_der(
            partidas, db, agora + timedelta(minutes=minutos), pasta=tmp_path)
            if len(b["selecoes"]) > 1]

    assert de_varios(0)
    assert not de_varios(10) and not de_varios(20)
    assert de_varios(31)


def test_ao_vivo_com_o_mesmo_jogo_duas_vezes_na_lista_nao_repete_entrada(tmp_path):
    # 28/09/2026: o FotMob devolveu Libertad x Olimpia duas vezes, e um
    # bilhete de varios jogos saiu com "menos de 8.5 escanteios" dele duas
    # vezes (e uma simples a mais do mesmo jogo no mesmo momento).
    db = tmp_path / "h.db"
    _com_previsao(db, (1, 2, 3))
    agora = datetime(2026, 9, 27, 16, 0, tzinfo=BRASILIA)
    partidas = [_rolando(1, 80), _rolando(1, 80), _rolando(2, 75), _rolando(3, 60)]
    todos = casos_auto.montar_ao_vivo_se_der(partidas, db, agora, pasta=tmp_path)
    for b in todos:
        jogos = [s["fixture_id"] for s in b["selecoes"]]
        assert len(set(jogos)) == len(jogos), b["nome"]
    simples = [(b["selecoes"][0]["fixture_id"], b["selecoes"][0]["ao_vivo"]["momento"])
               for b in todos if len(b["selecoes"]) == 1]
    assert len(set(simples)) == len(simples)


def test_multipla_ao_vivo_nunca_junta_o_mesmo_jogo():
    jogo = ({"id": 1, "minute": 80, "status": "IN_PLAY",
             "score": {"fullTime": {"home": 0, "away": 1}}},
            {"casa": "A", "fora": "B", "liga": "L", "lambda_casa": 1.2,
             "lambda_fora": 1.0},
            {"under_2_5": 0.9, "draw": 0.3}, {})
    agora = datetime(2026, 9, 27, 16, 0, tzinfo=BRASILIA)
    niveis = gerador_ao_vivo.NIVEIS_AO_VIVO
    assert gerador_ao_vivo.montar_multipla_ao_vivo(
        [jogo, jogo], agora, 1, niveis, comum.Usos(), {}) is None


def test_placar_da_tela_por_selo_forma_e_nivel():
    def b(tipo, chance, n=1, situacao="bateu"):
        return {"tipo": tipo, "chance": chance, "valor": 10.0, "situacao": situacao,
                "pontos": 10.0 / chance if situacao == "bateu" else 0.0,
                "selecoes": [{}] * n, "dia": "2026-09-28", "criado_em": "x",
                "estrategia": "qualquer"}
    tags = [linha["estrategia"] for linha in bilhetes.por_tag([
        b("ao_vivo", 0.7), b("arriscada", 0.11, 4), b("arriscada", 0.12, 4),
        b("simples", 0.5), b(None, 0.3, 2)])]
    # Duas estrategias bingo somam numa linha; o feito a mao entra pelo nivel.
    assert tags == ["simples · equilibrada", "múltipla · zebra",
                    "múltipla · bingo", "ao vivo · barbada"]


def test_veredito_do_selo_vai_pela_contagem_e_nao_pelos_pontos():
    def b(bateu):
        chance = 0.2
        return {"tipo": "arriscada", "chance": chance, "valor": 10.0,
                "situacao": "bateu" if bateu else "nao_bateu",
                "pontos": 10.0 / chance if bateu else 0.0,
                "selecoes": [{}] * 4, "dia": "2026-09-28", "criado_em": "x",
                "estrategia": "qualquer"}
    # 40 bilhetes de 20%: esperados 8, desvio 2,5; bateram 2 (2,4 desvios abaixo).
    linha = bilhetes.por_tag([b(i < 2) for i in range(40)])[0]
    assert linha["veredito"] == "abaixo"
    # 7 de 40 e sorte.
    assert bilhetes.por_tag([b(i < 7) for i in range(40)])[0]["veredito"] == (
        "dentro do esperado")

def test_nomes_de_ontem_firme_e_ousada_viram_barbada_e_zebra(tmp_path):
    db = tmp_path / "h.db"
    guardados.gravar_no_banco(db, "2026-09-28", [
        {"nome": "Ao vivo 1 · 1º tempo · A x B", "estrategia": "Ao vivo firme",
         "tipo": "ao_vivo", "selecoes": []},
        {"nome": "Simples ousada · A x B", "estrategia": "Simples ousada",
         "tipo": "simples", "selecoes": []},
    ])
    lidos = guardados.ler_do_banco(db, "2026-09-28")
    assert [b["estrategia"] for b in lidos] == ["Ao vivo barbada", "Simples zebra"]
    assert lidos[1]["nome"] == "Simples zebra · A x B"


def test_jogo_cancelado_anula_a_selecao_e_a_multipla_segue_sem_ela():
    from modelo.bilhetes import conferencia

    multipla = _bilhete(_selecao(1, "over_1_5", 0.8), _selecao(2, "btts", 0.5))
    simples = _bilhete(_selecao(2, "btts", 0.5))
    fora = {2: ("CANCELLED", "2026-09-27T20:00:00Z")}
    m, s = conferencia.conferir([multipla, simples], {(1, "over_1_5"): True}, {}, fora)
    # Na multipla, a selecao sai da conta: vale so a outra.
    assert [x["situacao"] for x in m["selecoes"]] == ["bateu", "anulada"]
    assert "cancelado" in m["selecoes"][1]["motivo"]
    assert m["situacao"] == "bateu"
    assert m["chance"] == pytest.approx(0.8)
    # Sozinha, o bilhete vira anulado: nem green nem red, fora dos pontos.
    assert s["situacao"] == "anulado"
    assert s["pontos"] is None


def test_bilhete_montado_depois_do_jogo_remarcado_vale():
    from modelo.bilhetes import conferencia

    # Adiado em 27/09, remarcado para 30/09; o bilhete novo e do dia 29.
    depois = _bilhete(_selecao(2, "btts", 0.5, inicio="2026-09-30T16:00:00Z"),
                      criado_em="2026-09-29T10:00:00Z")
    fora = {2: ("POSTPONED", "2026-09-27T20:00:00Z")}
    [b] = conferencia.conferir([depois], {(2, "btts"): True}, {}, fora)
    assert b["situacao"] == "bateu"


def test_fora_de_jogo_guarda_a_primeira_vez_e_a_coleta_separa(tmp_path, monkeypatch):
    from datetime import UTC, datetime, timedelta

    from fontes import fonte_football_data_org as api
    from nucleo import opcoes
    from pipeline import coleta

    db = tmp_path / "h.db"
    cancelado = [(7, "CANCELLED", "2026-09-30T02:00:00Z")]
    assert banco.guardar_fora_de_jogo(db, cancelado) == 1
    primeiro = banco.fora_de_jogo(db, [7])[7]
    adiado = [(7, "POSTPONED", "2026-10-02T02:00:00Z")]
    assert banco.guardar_fora_de_jogo(db, adiado) == 0
    assert banco.fora_de_jogo(db, [7, 8]) == {7: primeiro}

    agora = datetime.now(UTC)
    def partida(id_, status, dias):
        quando = agora + timedelta(days=dias)
        return {"id": id_, "status": status,
                "utcDate": quando.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "homeTeam": {"name": "A"}, "awayTeam": {"name": "B"}}
    assert api.fora_de_jogo_recente(partida(1, "CANCELLED", -1))
    assert not api.fora_de_jogo_recente(partida(1, "CANCELLED", -30))
    assert not api.fora_de_jogo_recente(partida(1, "TIMED", 1))

    monkeypatch.setattr(opcoes, "BANCO", db)
    marcados = [partida(1, "TIMED", 1), partida(2, "POSTPONED", 0)]
    assert [p["id"] for p in coleta.separar_fora_de_jogo(marcados)] == [1]
    assert 2 in banco.fora_de_jogo(db, [2])


def test_jogo_remarcado_vira_adiado_e_anula_o_bilhete_de_antes(tmp_path, monkeypatch):
    from modelo.bilhetes import conferencia
    from nucleo import opcoes
    from pipeline import coleta

    # Internacional de Bogota x Once Caldas: marcado para 02/10 01h (UTC), o
    # FotMob passou para 04/10 sem dizer "adiado".
    db = tmp_path / "h.db"
    conn = banco._abrir(db)
    with conn:
        conn.executemany(
            "INSERT INTO previsoes (fixture_id, criado_em, atualizado_em, data_jogo) "
            "VALUES (?, 'x', 'x', ?)",
            [(1, "2026-10-02T01:00:00Z"), (2, "2026-10-02T18:00:00Z")])
    conn.close()
    monkeypatch.setattr(opcoes, "BANCO", db)

    def partida(id_, quando):
        return {"id": id_, "status": "TIMED", "utcDate": quando,
                "homeTeam": {"name": "A"}, "awayTeam": {"name": "B"}}
    marcados = [partida(1, "2026-10-04T21:05:00Z"),   # remarcado
                partida(2, "2026-10-02T20:30:00Z")]   # so trocou o horario
    assert [p["id"] for p in coleta.separar_fora_de_jogo(marcados)] == [1, 2]
    fora = banco.fora_de_jogo(db, [1, 2])
    assert set(fora) == {1} and fora[1][0] == "POSTPONED"

    # O bilhete de antes da remarcacao: anulado. O de depois: vale.
    antes = _bilhete(_selecao(1, "btts", 0.5), criado_em="2026-10-01T09:00:00Z")
    depois = _bilhete(_selecao(1, "btts", 0.5, inicio="2099-01-02T21:05:00Z"),
                      criado_em="2099-01-01T09:00:00Z")
    [a, d] = conferencia.conferir([antes, depois], {(1, "btts"): True}, {}, fora)
    assert a["situacao"] == "anulado"
    assert d["situacao"] == "bateu"


def test_familia_com_mercados_que_se_completam_nao_vira_alarme():
    from modelo.bilhetes.placar import calibracao_por_familia

    # 02/10/2026: vitoria, empate e derrota do mesmo jogo somam o que
    # aconteceu, o desvio ia a zero e um resto de arredondamento virava
    # "acima". Com o modelo certo: dentro do esperado.
    linhas = []
    for jogo in range(40):
        resultado = jogo % 3  # casa, empate, fora, em rodizio
        for i, (chave, p) in enumerate((("home_win", 0.33335), ("draw", 0.33333),
                                        ("away_win", 0.33333))):
            linhas.append((jogo, chave, p, int(i == resultado)))
    [resultado] = calibracao_por_familia((linhas, {}))
    assert resultado["veredito"] == "dentro do esperado"
    # O que e erro de verdade continua acusado: os 10% saem metade das vezes.
    zebras = [(j, "home_win", 0.1, j % 2) for j in range(40)]
    assert calibracao_por_familia((zebras, {}))[0]["veredito"] == "acima"


def test_remarcado_duas_vezes_fica_a_ultima_mudanca(tmp_path):
    db = tmp_path / "h.db"
    banco.guardar_fora_de_jogo(db, [(5, "POSTPONED", "2026-10-02T01:00:00Z")],
                               remarcados=True)
    primeira = banco.fora_de_jogo(db, [5])[5][1]
    import time
    time.sleep(1.1)
    banco.guardar_fora_de_jogo(db, [(5, "POSTPONED", "2026-10-04T21:05:00Z")],
                               remarcados=True)
    assert banco.fora_de_jogo(db, [5])[5][1] > primeira
    # O cancelado comum guarda a primeira vez, como antes.
    banco.guardar_fora_de_jogo(db, [(5, "CANCELLED", None)])
    assert banco.fora_de_jogo(db, [5])[5][0] == "POSTPONED"


def test_xg_julga_margem_e_gols_de_cada_time():
    from modelo.bilhetes.conferencia import por_que_falhou

    def tipo(chave, placar, xg):
        return por_que_falhou({"chave": chave, "prob": 0.4}, placar, xg)[0]
    # xG 2,6 x 0,6: goleada de xG; "vence por 2 ou mais" que nao bateu foi azar.
    assert tipo("home_win_by_2", (1, 0), (2.6, 0.6)) == "azar"
    assert tipo("away_over_1_5", (3, 0), (2.6, 0.6)) == "leitura"
    assert tipo("total_2_or_3", (0, 0), (1.0, 0.9)) == "indefinido"


def test_mercado_que_o_xg_nao_mede_diz_isso_com_ou_sem_xg():
    from modelo.bilhetes import conferencia

    for xg in (None, (1.4, 1.1)):
        tipo, texto = conferencia.por_que_falhou(
            {"chave": "cartoes_over_4_5", "prob": 0.5}, (1, 1), xg)
        assert tipo == "sem_xg" and "O xG não mede este mercado" in texto


def test_selecao_sem_numero_tres_dias_depois_do_jogo_e_anulada():
    from modelo.bilhetes.conferencia import conferir

    def bilhete(chave):
        sel = {"fixture_id": 9, "chave": chave, "jogo": "A x B", "liga": "L",
               "inicio": "2026-10-10T16:30:00Z", "mercado": chave, "prob": 0.5}
        return {"nome": "M", "dia": "2026-10-10", "criado_em": "2026-10-10T10:00:00Z",
                "selecoes": [sel]}
    jogos = {9: ((2, 1), None)}
    antes = datetime(2026, 10, 12, 12, 0, tzinfo=UTC)
    depois = datetime(2026, 10, 13, 17, 0, tzinfo=UTC)
    [b] = conferir([bilhete("escanteios_over_9_5")], {}, jogos, None, antes)
    assert b["situacao"] == "aguardando"
    [b] = conferir([bilhete("escanteios_over_9_5")], {}, jogos, None, depois)
    assert b["situacao"] == "anulado"
    assert "Sem os números" in b["selecoes"][0]["motivo"]
    # Sem placar (o jogo nem terminou) ou sem relogio: segue esperando.
    [b] = conferir([bilhete("escanteios_over_9_5")], {}, {}, None, depois)
    assert b["situacao"] == "aguardando"
    [b] = conferir([bilhete("escanteios_over_9_5")], {}, jogos)
    assert b["situacao"] == "aguardando"


def test_multipla_curta_e_com_odd_das_casas_vem_antes():
    odds = {"mercado": {"casas": 3}}
    jogos = [
        _jogo(1, over_1_5=0.82, home_or_draw=0.80, **odds),
        _jogo(2, under_4_5=0.82, no_draw=0.80, **odds),
        _jogo(3, over_0_5=0.90, home_scores=0.90, **odds),
    ]
    candidatos = [(j, c, j[c]) for j in jogos
                  for c in ("over_1_5", "home_or_draw", "under_4_5", "no_draw",
                            "over_0_5", "home_scores") if isinstance(j.get(c), float)]
    combo = multiplas._melhor_combinacao(candidatos, multiplas.BARBADA)
    assert [c[1] for c in combo] == ["home_or_draw", "no_draw"]
    # Sem odds no jogo, os mesmos mercados nao tem preferencia: vale o alvo.
    sem = [({**j, "mercado": None}, c, p) for j, c, p in candidatos]
    combo = multiplas._melhor_combinacao(sem, multiplas.BARBADA)
    assert len(combo) == 2
    assert [c[1] for c in combo] != ["home_or_draw", "no_draw"]


def test_por_fase_separa_antes_e_depois_da_mudanca():
    from modelo.bilhetes import placar

    antes = _conferido("2026-12-23", "bateu")
    depois = _conferido("2026-12-24", "nao_bateu")
    agora, velha = bilhetes.por_fase(
        [{**b, "tipo": "simples"} for b in (antes, depois, depois)])
    assert placar.DIA_DA_MUDANCA == "2026-12-24"
    assert (agora["conferidos"], agora["bateram"]) == (2, 0)
    assert (velha["conferidos"], velha["bateram"]) == (1, 1)
    assert "24/12/2026" in agora["titulo"] and "24/12/2026" in velha["titulo"]
    assert sum(e["conferidos"] for e in agora["estrategias"]) == 2


def _com_odd(b):
    return all(s["chave"] in comum.MERCADOS_COM_ODD for s in b["selecoes"])


def test_a_maioria_dos_bilhetes_do_dia_so_tem_mercado_com_odd_das_casas():
    """23/12/2026: so 15 de 67 davam para comparar com o que a casa paga."""
    agora = datetime(2026, 9, 27, 6, 10, tzinfo=BRASILIA)
    jogos = [{**j, "draw": 0.25, "no_draw": 0.75, "mercado": {"casas": 9}}
             for j in _dia_de_jogos()]
    montados = auto.montar(jogos, agora)
    assert sum(map(_com_odd, montados)) > len(montados) / 2
    _sem_contradicao(montados)
    feitas = [b for b in montados if b["tipo"] == "simples"]
    da_casa = [b for b in feitas if _com_odd(b) and len(b["selecoes"]) == 1]
    # Os dois tipos seguem saindo, e sem o mesmo mercado em toda simples.
    assert 0 < len(da_casa) < len(feitas)
    assert len({b["selecoes"][0]["chave"] for b in da_casa}) >= 3
    # Sem odds nos jogos, nada muda: a simples e a de sempre.
    assert not simples._simples_com_odd(_dia_de_jogos()[0], simples.SIMPLES_ZEBRA, {})


def test_multipla_troca_a_mais_curta_pela_que_tem_odd_em_tudo():
    odds = {"mercado": {"casas": 3}}
    jogos = [_jogo(i, over_0_5=0.82, home_or_draw=0.88, **odds) for i in (1, 2, 3)]
    estrategia = ("M", "", multiplas._entre(0.8, 0.93, "over_0_5", "home_or_draw",
                                            preferida=0.85))
    agora = datetime(2026, 9, 27, 6, 10, tzinfo=BRASILIA)

    def montar(jogos, **mais):
        b = multiplas._um_bilhete(jogos, comum.Usos(), estrategia, multiplas.BARBADA,
                                  "segura", "M 1", agora, **mais)
        return b and {s["chave"] for s in b["selecoes"]}

    assert montar(jogos) != {"home_or_draw"}
    assert montar(jogos, so_com_odd=True) == {"home_or_draw"}
    assert montar([{**j, "mercado": None} for j in jogos], so_com_odd=True) is None
