"""
A revisao da rodada - separar azar de erro do modelo.

O que mais importa testar aqui:

  * um modelo honesto (placares sorteados das proprias chances dele) sai
    "dentro do esperado" - senao a aba acusaria o modelo por puro sorteio
  * um modelo que erra sempre para o mesmo lado vira "erro sistematico"
    com amostra grande, e so com amostra grande
  * com poucos jogos, nenhum veredito
  * a zebra aparece primeiro na lista da rodada
"""
import random
from datetime import date, timedelta

from modelo import revisao
from nucleo import poisson
from saida import painel_html


def _jogo(i, lc, lf, gc, gf, liga="Liga X", dia=None):
    from modelo import modelo_de_gols as previsao
    p = previsao.probabilities(lc, lf)
    return {
        "fixture_id": i, "data_jogo": (dia or date(2026, 10, 3)).isoformat(),
        "liga": liga, "casa": f"Casa {i}", "fora": f"Fora {i}",
        "lambda_casa": lc, "lambda_fora": lf,
        "p_casa": p["home_win"], "p_empate": p["draw"], "p_fora": p["away_win"],
        "p_over_1_5": p["over_1_5"], "p_over_2_5": p["over_2_5"],
        "p_over_3_5": p["over_3_5"], "p_btts": p["btts"],
        "gols_casa": gc, "gols_fora": gf, "versao": "teste",
    }


def _sorteio(rng, media):
    """Um placar de Poisson, sorteado da propria distribuicao."""
    d = poisson.distribuicao(media)
    x, acumulado = rng.random(), 0.0
    for gols, p in enumerate(d):
        acumulado += p
        if x <= acumulado:
            return gols
    return len(d) - 1


def test_modelo_honesto_fica_dentro_do_esperado():
    rng = random.Random(7)
    jogos = []
    for i in range(400):
        lc, lf = rng.uniform(0.8, 2.2), rng.uniform(0.6, 1.8)
        jogos.append(_jogo(i, lc, lf, _sorteio(rng, lc), _sorteio(rng, lf),
                           dia=date(2026, 1, 1) + timedelta(days=i // 10)))
    r = revisao.resumir(jogos, sistematico=True)
    assert r["gols"]["veredito"] == "dentro do esperado"
    assert r["surpresa_1x2"]["veredito"] == "dentro do esperado"
    fora = [m for m in r["mercados"] if m["veredito"] != "dentro do esperado"]
    # Sete mercados a dois desvios: um fora por acaso e possivel, mais nao.
    assert len(fora) <= 1


def test_modelo_que_sempre_subestima_gols_vira_erro_sistematico():
    rng = random.Random(3)
    jogos = []
    for i in range(80):
        # O modelo diz 1.0 x 0.8; o jogo de verdade tem o dobro.
        jogos.append(_jogo(i, 1.0, 0.8, _sorteio(rng, 2.0), _sorteio(rng, 1.6)))
    r = revisao.resumir(jogos, sistematico=True)
    assert r["gols"]["veredito"] == "erro sistemático"
    assert r["gols"]["por_jogo_saiu"] > r["gols"]["por_jogo_esperado"]
    over = next(m for m in r["mercados"] if m["mercado"] == "Mais de 2.5 gols")
    assert over["veredito"] == "erro sistemático"


def test_rodada_curta_nao_ganha_veredito_nem_vira_sistematico():
    jogos = [_jogo(i, 1.0, 0.8, 4, 3) for i in range(4)]
    r = revisao.resumir(jogos, sistematico=True)
    assert r["gols"]["veredito"] == "poucos jogos"
    # Com amostra de rodada (sem sistematico), desvio grande e so "fora".
    muitos = [_jogo(i, 1.0, 0.8, 4, 3) for i in range(12)]
    assert revisao.resumir(muitos)["gols"]["veredito"] == "fora do esperado"


def test_zebra_aparece_primeiro_na_rodada():
    favorito_perde = _jogo(1, 2.4, 0.5, 0, 2)
    favorito_vence = _jogo(2, 2.4, 0.5, 3, 0)
    r = revisao.montar([favorito_vence, favorito_perde])
    jogos = r["ligas"][0]["rodadas"][0]["jogos"]
    assert jogos[0]["casa"] == "Casa 1"
    assert jogos[0]["rotulo"] == "zebra"
    assert jogos[1]["rotulo"] == "confirmou o favorito"


def test_ligas_separadas_e_rodadas_da_mais_recente():
    jogos = [
        _jogo(1, 1.5, 1.0, 1, 0, liga="A", dia=date(2026, 10, 3)),
        _jogo(2, 1.5, 1.0, 2, 2, liga="A", dia=date(2026, 10, 17)),
        _jogo(3, 1.5, 1.0, 0, 0, liga="B", dia=date(2026, 10, 10)),
    ]
    r = revisao.montar(jogos)
    assert [liga["liga"] for liga in r["ligas"]] == ["A", "B"]
    rodadas = r["ligas"][0]["rodadas"]
    assert rodadas[0]["de"] == "2026-10-17"
    assert r["jogos"] == 3


def test_sem_jogo_conferido_devolve_vazio():
    assert revisao.montar([]) == {"ligas": [], "jogos": 0}


def test_painel_tem_a_aba_revisao(tmp_path):
    r = revisao.montar([_jogo(1, 1.5, 1.0, 1, 0)])
    html = painel_html.render(tmp_path / "jogos.html", [], revisao=r).read_text(
        encoding="utf-8"
    )
    assert 'data-tela="revisao"' in html
    assert 'id="tela-revisao"' in html
    assert "const REVISAO = {" in html
    assert "__REVISAO__" not in html


def test_balanco_mostra_a_rodada_recente_e_so_o_que_fugiu():
    rng = random.Random(3)
    jogos = [
        # Modelo diz 1.0 x 0.8; saem bem mais gols - a rodada foge.
        _jogo(i, 1.0, 0.8, _sorteio(rng, 2.4), _sorteio(rng, 2.0),
              dia=date(2026, 10, 3))
        for i in range(12)
    ] + [_jogo(99, 1.4, 1.1, 1, 1, liga="Antiga", dia=date(2026, 8, 1))]
    r = revisao.montar(jogos)
    linhas = revisao.balanco(r, None, hoje=date(2026, 10, 4))
    texto = "\n".join(linhas)
    assert "Liga X - 12 jogos" in texto
    assert "gols por jogo: previsto 1.80" in texto
    assert "fora do esperado" in texto
    # Liga sem jogo nos ultimos dias fica de fora do balanco.
    assert "Antiga" not in texto


def test_balanco_vazio_sem_nada_conferido():
    vazio = revisao.balanco({"ligas": []}, {"conferidos": 0}, hoje=date(2026, 10, 4))
    assert vazio == []


def test_grupo_junta_competicoes_do_mesmo_modelo_e_vem_primeiro():
    jogos = [
        _jogo(1, 1.2, 1.0, 1, 0, liga="Amistosos", dia=date(2026, 9, 25)),
        _jogo(2, 1.2, 1.0, 2, 2, liga="Liga das Nações A", dia=date(2026, 9, 26)),
        _jogo(3, 1.4, 1.1, 0, 0, liga="Premier League", dia=date(2026, 9, 27)),
    ]
    r = revisao.montar(jogos, grupos={
        "Seleções (todas as competições)": {"Amistosos", "Liga das Nações A"},
    })
    primeiro = r["ligas"][0]
    assert primeiro["liga"] == "Seleções (todas as competições)"
    assert primeiro["acumulado"]["jogos"] == 2
    assert primeiro["competicoes"] == ["Amistosos", "Liga das Nações A"]
    # As competicoes seguem com o bloco delas.
    assert {"Amistosos", "Liga das Nações A", "Premier League"} <= {
        liga["liga"] for liga in r["ligas"]
    }


def test_grupo_sem_jogo_conferido_nao_aparece():
    r = revisao.montar([_jogo(1, 1.4, 1.1, 1, 0)], grupos={"Seleções": {"Amistosos"}})
    assert all(liga["liga"] != "Seleções" for liga in r["ligas"])
