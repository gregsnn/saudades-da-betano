"""
Calendario pelo FotMob das ligas das planilhas (K em config/ligas_fotmob.txt):
08/10/2026, Turquia, Belgica e cia. sem jogo marcado na rodada seguinte.
"""

from datetime import UTC, datetime, timedelta

from coleta import do_fotmob
from coleta.do_fotmob import ligas as coleta_ligas
from fontes import fonte_football_data_uk as planilhas
from fontes import fonte_fotmob as fotmob
from fontes import pares_fotmob


def _bruta(id_, casa, fora, quando, id_casa, id_fora):
    return {
        "id": id_, "home": {"id": id_casa, "name": casa},
        "away": {"id": id_fora, "name": fora},
        "status": {"utcTime": quando.strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "started": False, "finished": False, "cancelled": False},
    }


def test_arquivo_le_as_ligas_k_separadas_das_ligas(tmp_path):
    arquivo = tmp_path / "ligas.txt"
    arquivo.write_text("8814 Serie B\nK71 Campeonato Turco\nC73 Europa League\n",
                       encoding="utf-8")
    assert fotmob.ler_calendarios(arquivo) == [(71, "Campeonato Turco")]
    assert fotmob.ler_ligas_escolhidas(arquivo) == [
        (8814, "Serie B"), (73, "Europa League")]


def test_liga_k_do_arquivo_de_producao_existe_na_planilha_e_no_par():
    for _, nome in fotmob.ler_calendarios():
        assert planilhas.codigo_da_liga(nome), nome
        assert nome in pares_fotmob.LIGAS, nome


def test_jogo_marcado_leva_o_id_e_os_nomes_da_planilha(monkeypatch):
    amanha = datetime.now(UTC) + timedelta(days=1)
    dados = {"details": {"country": "TUR"}, "fixtures": {"allMatches": [
        _bruta(1, "Galatasaray", "Kasımpaşa", amanha, 10, 11),
        # time sem par nosso: fica de fora e vai para o aviso
        _bruta(2, "Amed Sportif", "Galatasaray", amanha, 99, 10),
    ]}}
    monkeypatch.setattr(fotmob, "ler_calendarios", lambda: [(71, "Campeonato Turco")])
    monkeypatch.setattr(fotmob, "temporada", lambda *_a, **_k: dados)
    monkeypatch.setattr(coleta_ligas, "escalar_arbitros", lambda *_a, **_k: None)
    monkeypatch.setattr(pares_fotmob, "nossos_por_id", lambda _n: {
        10: "Galatasaray", 11: "Kasimpasa"})

    jogos = do_fotmob.coletar_calendarios(
        {"Campeonato Turco": {"Galatasaray", "Kasimpasa"}}, [])

    assert len(jogos) == 1
    jogo = jogos[0]
    assert jogo["homeTeam"]["name"] == "Galatasaray"
    assert jogo["awayTeam"]["name"] == "Kasimpasa"
    assert jogo["competition"]["code"] == "T1"
    # O mesmo id que a planilha da: e ele que acha esta previsao no resultado.
    assert jogo["id"] == planilhas.id_do_jogo(
        "T1", amanha.date().isoformat(), "Galatasaray", "Kasimpasa")


def test_o_que_a_planilha_ja_marcou_nao_repete(monkeypatch):
    amanha = datetime.now(UTC) + timedelta(days=1)
    dados = {"details": {"country": "TUR"}, "fixtures": {"allMatches": [
        _bruta(1, "Galatasaray", "Kasımpaşa", amanha, 10, 11)]}}
    monkeypatch.setattr(fotmob, "ler_calendarios", lambda: [(71, "Campeonato Turco")])
    monkeypatch.setattr(fotmob, "temporada", lambda *_a, **_k: dados)
    monkeypatch.setattr(coleta_ligas, "escalar_arbitros", lambda *_a, **_k: None)
    monkeypatch.setattr(pares_fotmob, "nossos_por_id", lambda _n: {
        10: "Galatasaray", 11: "Kasimpasa"})
    da_planilha = {
        "competition": {"name": "Campeonato Turco"}, "utcDate": amanha.isoformat(),
        "homeTeam": {"name": "Galatasaray"}, "awayTeam": {"name": "Kasimpasa"},
    }
    assert do_fotmob.coletar_calendarios(
        {"Campeonato Turco": {"Galatasaray", "Kasimpasa"}}, [da_planilha]) == []


def test_sem_liga_k_nao_pergunta_nada(monkeypatch):
    monkeypatch.setattr(fotmob, "ler_calendarios", lambda: [])
    monkeypatch.setattr(fotmob, "temporada", lambda *_a, **_k: (_ for _ in ()).throw(
        AssertionError("rede")))
    assert do_fotmob.coletar_calendarios({"x": {"y"}}, []) == []


def test_resumo_diz_o_que_achou_e_de_onde_olhou(monkeypatch, caplog):
    monkeypatch.setattr(fotmob, "ler_calendarios", lambda: [(71, "Campeonato Turco")])
    marcados = [{"competition": {"name": "Campeonato Turco"}},
                {"competition": {"name": "Campeonato Turco"}},
                {"competition": {"name": "Premier League"}}]
    with caplog.at_level("INFO"):
        do_fotmob.resumir_calendarios(marcados)
    texto = caplog.text
    assert "Campeonato Turco 2" in texto
    assert "Premier League" not in texto
    # sem jogo: diz se so a planilha olhou ou se o FotMob tambem
    assert "Campeonato Belga (só a planilha)" in texto
    assert "Campeonato Turco (" not in texto
