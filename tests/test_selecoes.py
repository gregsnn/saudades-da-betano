"""
Seleções pelo Elo: da linha do eloratings até a previsão no painel.

O que mais importa testar aqui:

  * o Elo de ANTES do jogo sai certo da linha (que traz o de depois), com o
    sinal de menos tipográfico e o campo neutro
  * o ajuste recupera parâmetros conhecidos de dados sintéticos
  * o nome do FotMob casa com a seleção certa - inclusive "Korea Republic",
    que casaria com a Coreia de antes de 1948
  * o mapa de nomes usa o nome inteiro (bug real: pegava a primeira letra,
    e nenhuma seleção casava)
  * a previsão sai pelo caminho do Elo, sem as frases de estatística de clube
"""
import math
import random
from datetime import date, timedelta

import pandas as pd
import pytest

from fontes import fonte_eloratings as eloratings
from modelo import modelo_de_gols as previsao
from modelo import selecoes
from nucleo import poisson


def test_linha_do_eloratings_vira_elo_de_antes_do_jogo():
    linha = "2025\t10\t10\tKR\tBR\t0\t5\tF\t\t-14\t1760\t1989\t−5\t+1\t34\t6"
    jogo = eloratings.interpretar_linha(linha)
    assert jogo["data"] == date(2025, 10, 10)
    assert (jogo["casa"], jogo["fora"]) == ("KR", "BR")
    assert (jogo["gols_casa"], jogo["gols_fora"]) == (0, 5)
    assert jogo["local"] == "casa"
    # Depois: 1760 e 1989, com 14 pontos passando da Coreia para o Brasil.
    assert (jogo["elo_casa"], jogo["elo_fora"]) == (1774, 1975)


@pytest.mark.parametrize("onde, esperado", [("", "casa"), ("KR", "casa"),
                                            ("BR", "fora"), ("QA", "neutro")])
def test_onde_foi_jogado(onde, esperado):
    linha = f"2025\t10\t10\tKR\tBR\t0\t5\tF\t{onde}\t−14\t1760\t1989\t0\t0\t34\t6"
    assert eloratings.interpretar_linha(linha)["local"] == esperado


def test_linha_que_nao_e_jogo_e_ignorada():
    assert eloratings.interpretar_linha("cabecalho qualquer") is None


def _sorteio(rng, media):
    d = poisson.distribuicao(media)
    x, acumulado = rng.random(), 0.0
    for gols, p in enumerate(d):
        acumulado += p
        if x <= acumulado:
            return gols
    return len(d) - 1


def test_ajuste_recupera_parametros_conhecidos():
    rng = random.Random(5)
    a, b, h, f = 0.15, 0.70, 0.18, -0.10
    jogos = []
    for i in range(6000):
        ec, ef = rng.gauss(1700, 200), rng.gauss(1700, 200)
        local = rng.choice(["casa", "casa", "neutro"])
        amistoso = rng.random() < 0.4
        base = a + (f if amistoso else 0)
        mando = 1 if local == "casa" else 0
        d = (ec - ef) / 400
        jogos.append({
            "data": date(2020, 1, 1) + timedelta(days=i % 1500),
            "elo_casa": ec, "elo_fora": ef, "local": local,
            "torneio": "F" if amistoso else "WQ",
            "gols_casa": _sorteio(rng, math.exp(base + b * d + h * mando)),
            "gols_fora": _sorteio(rng, math.exp(base - b * d - h * mando)),
        })
    modelo = selecoes.ModeloDeSelecoes()
    assert modelo.ajustar(jogos)
    for achado, real in zip(modelo.parametros, (a, b, h, f), strict=True):
        assert achado == pytest.approx(real, abs=0.05)


def test_poucos_jogos_nao_ajusta():
    assert selecoes.ModeloDeSelecoes().ajustar([]) is False


def test_mapa_de_nomes_usa_o_nome_inteiro():
    nomes = {"BR": "Brazil", "KR": "South Korea", "KP": "North Korea",
             "KO": "Korea", "US": "United States"}
    elo = {"BR": 1990, "KR": 1760, "KP": 1500, "US": 1746}
    por_nome = selecoes.codigos_por_nome(nomes, elo)
    # "Korea" (extinta, sem Elo hoje) fica de fora do mapa.
    assert por_nome == {"Brazil": "BR", "South Korea": "KR",
                        "North Korea": "KP", "United States": "US"}


@pytest.mark.parametrize("nome, codigo", [
    ("Brazil", "BR"), ("Korea Republic", "KR"), ("USA", "US"),
    ("Türkiye", "TR"), ("Selecao Inexistente", None),
])
def test_nome_do_fotmob_casa_com_a_selecao_certa(nome, codigo):
    por_nome = {"Brazil": "BR", "South Korea": "KR", "North Korea": "KP",
                "United States": "US", "Turkey": "TR"}
    assert selecoes.codigo_da_selecao(nome, por_nome) == codigo


class _ModeloFixo:
    def lambdas(self, elo_casa, elo_fora, _local="casa", amistoso=False):
        d = (elo_casa - elo_fora) / 400
        fator = 0.95 if amistoso else 1.0
        return 1.2 * math.exp(0.7 * d) * fator, 1.0 * math.exp(-0.7 * d) * fator


def _partida(i, casa, fora, codigo="FMS9806"):
    return {"id": i, "utcDate": "2026-10-10T18:45:00Z",
            "homeTeam": {"name": casa}, "awayTeam": {"name": fora},
            "competition": {"code": codigo, "name": "Liga das Nações UEFA A"}}


def test_gols_esperados_favorecem_o_elo_maior_e_pulam_desconhecidos():
    por_nome = {"England": "EN", "Spain": "ES"}
    elo = {"EN": 2125, "ES": 2259}
    saida = selecoes.gols_esperados_dos_jogos(
        [_partida(1, "England", "Spain"), _partida(2, "England", "Atlantida")],
        _ModeloFixo(), elo, por_nome, amistosos={"FMS114"},
    )
    assert set(saida) == {1}
    casa, fora = saida[1]["lambdas"]
    assert fora > casa * 0.9  # Espanha com Elo bem maior encosta ou passa
    assert "2125 x 2259" in saida[1]["texto"]


def test_previsao_de_selecao_sai_pelo_caminho_do_elo():
    externo = selecoes.gols_esperados_dos_jogos(
        [_partida(7, "England", "Spain")], _ModeloFixo(),
        {"EN": 2125, "ES": 2259}, {"England": "EN", "Spain": "ES"}, set(),
    )
    previsoes, ignorados = previsao.build_predictions(
        pd.DataFrame(columns=["team", "league"]), [_partida(7, "England", "Spain")],
        {}, lambdas_externos=externo,
    )
    assert not ignorados
    p = previsoes[0]
    assert (p["lambda_home"], p["lambda_away"]) == pytest.approx(externo[7]["lambdas"])
    assert p["away_win"] > p["home_win"]
    assert p["confidence_text"].startswith("gols esperados pelo Elo")
    assert p["competicao_mista"] is False


@pytest.mark.parametrize("codigo, casa, fora, esperado", [
    ("FMS114", "Mexico", "Colombia", "casa"),
    ("WC", "Brazil", "Morocco", "neutro"),
    ("WC", "Mexico", "South Africa", "casa"),
    ("WC", "Ghana", "USA", "fora"),
])
def test_copa_e_em_campo_neutro_menos_para_o_anfitriao(codigo, casa, fora, esperado):
    partida = {"competition": {"code": codigo},
               "season": {"startDate": "2026-06-11"},
               "homeTeam": {"name": casa}, "awayTeam": {"name": fora}}
    assert selecoes.local_do_jogo(partida) == esperado


def test_copa_da_football_data_vai_pelo_elo(monkeypatch):
    from coleta import do_fotmob

    class Modelo:
        def ajustar(self, _jogos):
            return True

        def lambdas(self, *_a):
            return 1.3, 0.9

    monkeypatch.setattr(do_fotmob.eloratings, "resultados", lambda **_k: [])
    monkeypatch.setattr(do_fotmob.eloratings, "elo_atual",
                        lambda: {"BR": 2000, "MA": 1900})
    monkeypatch.setattr(do_fotmob.eloratings, "nomes_das_selecoes",
                        lambda: {"BR": "Brazil", "MA": "Morocco"})
    monkeypatch.setattr(do_fotmob.selecoes, "ModeloDeSelecoes", Modelo)
    copa = {"id": 99, "competition": {"code": "WC"},
            "season": {"startDate": "2030-06-01"},
            "homeTeam": {"name": "Brazil"}, "awayTeam": {"name": "Morocco"}}
    clube = {"id": 100, "competition": {"code": "PL"},
             "homeTeam": {"name": "Arsenal"}, "awayTeam": {"name": "Chelsea"}}
    assert set(do_fotmob.gols_esperados_das_selecoes([copa, clube])) == {99}


@pytest.mark.parametrize("pais, esperado", [
    ("United States", "neutro"), ("Mexico", "casa"), ("Colombia", "fora"),
])
def test_pais_do_estadio_decide_o_mando(pais, esperado):
    por_nome = {"Mexico": "MX", "Colombia": "CO", "United States": "US"}
    partida = {"competition": {"code": "FMS114"}, "pais_do_estadio": pais,
               "homeTeam": {"name": "Mexico"}, "awayTeam": {"name": "Colombia"}}
    assert selecoes.local_do_jogo(partida, por_nome) == esperado


def test_sem_pais_do_estadio_vale_a_regra_de_antes():
    partida = {"competition": {"code": "FMS114"},
               "homeTeam": {"name": "Mexico"}, "awayTeam": {"name": "Colombia"}}
    assert selecoes.local_do_jogo(partida, {"Mexico": "MX"}) == "casa"


def test_cache_do_elo_que_nao_e_tabela_e_baixado_de_novo(tmp_path, monkeypatch):
    # O que aconteceu no GitHub: um arquivo que nao e tabela ficou no cache.
    from fontes import fonte_eloratings as elo
    from nucleo import opcoes

    monkeypatch.setattr(opcoes, "CACHE_DO_ELO", tmp_path)
    monkeypatch.setattr(elo, "PAUSA", 0)
    (tmp_path / "2019_results.tsv").write_text("<html>calma</html>", encoding="utf-8")

    class Resposta:
        status_code = 200
        text = "2019\t6\t1\tBR\tAR\t1\t0"
        content = text.encode()
        headers = {}
        encoding = None

    monkeypatch.setattr(elo.sessao, "get", lambda *_a, **_k: Resposta())
    assert "\t" in elo._baixar("2019_results.tsv", pode_ficar_velho=True)
    assert "\t" in (tmp_path / "2019_results.tsv").read_text(encoding="utf-8")


def test_resposta_do_elo_que_nao_e_tabela_nao_vai_para_o_cache(tmp_path, monkeypatch):
    import pytest

    from fontes import fonte_eloratings as elo
    from nucleo import opcoes

    monkeypatch.setattr(opcoes, "CACHE_DO_ELO", tmp_path)
    monkeypatch.setattr(elo, "PAUSA", 0)

    class Resposta:
        status_code = 200
        text = "<html>muitos pedidos</html>"
        content = text.encode()
        headers = {"Content-Type": "text/html"}
        encoding = None

    monkeypatch.setattr(elo.sessao, "get", lambda *_a, **_k: Resposta())
    with pytest.raises(elo.ErroDoEloratings):
        elo._baixar("World.tsv", pode_ficar_velho=False)
    assert not (tmp_path / "World.tsv").exists()
