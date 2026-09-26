"""
O preco do mercado: casar jogo, anexar odd e medir lucro.

Nada aqui toca a rede de verdade - `requests.get` e sempre substituido. O que
se testa e a parte que costuma falhar em silencio: nome que nao casa, entrada
sem preco, a odd guardada no banco nao ser sobrescrita por um preco mais
novo, e - desde que o bug apareceu - o cache da temporada em andamento nao
ficar velho para sempre.
"""
import os
import sqlite3
import time
from datetime import date

import pytest

from fontes import fonte_football_data_uk as mercado
from modelo import banco


def _linha(**kw):
    padrao = {
        "liga": "Premier League", "data": date(2026, 10, 10),
        "casa": "Man City", "fora": "Arsenal",
        "odd_casa": 1.85, "odd_empate": 3.60, "odd_fora": 4.20,
        "odd_over_2_5": 1.70, "odd_under_2_5": 2.10,
    }
    return {**padrao, **kw}


def _previsao(**kw):
    padrao = {
        "fixture_id": 1, "league": "Premier League",
        "home": "Manchester City FC", "away": "Arsenal FC",
        "utc_date": "2026-10-10T14:00:00Z",
    }
    return {**padrao, **kw}


def test_casa_apesar_do_nome_abreviado():
    achados = mercado.casar_com_previsoes([_previsao()], [_linha()])
    assert achados[1]["odd_casa"] == 1.85


def test_jogo_que_vira_a_noite_ainda_casa():
    """Fusos diferentes movem a data em um dia; isso nao pode perder o jogo."""
    prev = _previsao(utc_date="2026-10-11T02:00:00Z")
    assert mercado.casar_com_previsoes([prev], [_linha()])


def test_nao_casa_entre_competicoes_diferentes():
    prev = _previsao(league="Championship")
    assert mercado.casar_com_previsoes([prev], [_linha()]) == {}


def test_mercado_sem_preco_publicado_fica_vazio():
    achados = mercado.casar_com_previsoes([_previsao()], [_linha()])
    entradas = [{"fixture_id": 1, "chave": "home_or_draw", "prob": 0.80}]
    mercado.anexar_odds(entradas, achados)
    assert entradas[0]["odd_mercado"] is None
    assert entradas[0]["valor"] is None


def test_valor_segue_a_conta_da_aposta():
    assert mercado.valor(0.60, 2.00) == pytest.approx(0.20)
    assert mercado.valor(0.50, 1.80) == pytest.approx(-0.10)
    assert mercado.valor(0.50, None) is None


def test_sem_linhas_devolve_vazio_em_vez_de_quebrar():
    assert mercado.casar_com_previsoes([_previsao()], []) == {}


def _entrada(**kw):
    padrao = {
        "fixture_id": 1, "chave": "home_win", "mercado": "Casa vence",
        "familia": "Resultado", "prob": 0.58, "base": 0.45, "delta": 0.13,
        "odd_mercado": 2.00,
    }
    return {**padrao, **kw}


def test_primeira_odd_resiste_a_execucao_seguinte(tmp_path):
    """
    O preco que vale e o de quando a entrada apareceu.

    A odd muda ate o jogo comecar. Se cada execucao sobrescrevesse, o lucro
    medido seria o de uma aposta que ninguem chegou a fazer.
    """
    db = tmp_path / "t.db"
    banco.guardar_entradas(db, [_entrada(odd_mercado=2.00)])
    banco.guardar_entradas(db, [_entrada(odd_mercado=1.50)])
    guardada = sqlite3.connect(db).execute("SELECT odd FROM entradas").fetchone()
    assert guardada[0] == 2.00


def test_entrada_sem_preco_recebe_preco_depois(tmp_path):
    db = tmp_path / "t.db"
    banco.guardar_entradas(db, [_entrada(odd_mercado=None)])
    banco.guardar_entradas(db, [_entrada(odd_mercado=1.90)])
    guardada = sqlite3.connect(db).execute("SELECT odd FROM entradas").fetchone()
    assert guardada[0] == 1.90


def test_banco_antigo_ganha_a_coluna_sem_perder_historico(tmp_path):
    db = tmp_path / "velho.db"
    sqlite3.connect(db).executescript("""
        CREATE TABLE entradas (
            fixture_id INTEGER, chave TEXT, mercado TEXT, familia TEXT,
            criado_em TEXT, prob REAL, base REAL, delta REAL, versao TEXT,
            bateu INTEGER, PRIMARY KEY (fixture_id, chave));
        INSERT INTO entradas
        VALUES (9,'x','m','f','2026-01-01',0.8,0.7,0.1,'v',1);
    """)
    banco.guardar_entradas(db, [_entrada()])
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT COUNT(*) FROM entradas").fetchone()[0] == 2
    assert conn.execute(
        "SELECT odd FROM entradas WHERE fixture_id=9").fetchone()[0] is None


def test_lucro_soma_so_o_que_tinha_preco(tmp_path):
    db = tmp_path / "t.db"
    banco.guardar_entradas(db, [
        _entrada(fixture_id=1, odd_mercado=2.00),
        _entrada(fixture_id=2, odd_mercado=2.00),
        _entrada(fixture_id=3, odd_mercado=None),
    ])
    conn = sqlite3.connect(db)
    with conn:
        conn.execute("UPDATE entradas SET bateu=1 WHERE fixture_id=1")
        conn.execute("UPDATE entradas SET bateu=0 WHERE fixture_id=2")
        conn.execute("UPDATE entradas SET bateu=1 WHERE fixture_id=3")

    r = banco.lucro_das_entradas(db)
    assert r["entradas"] == 2          # a sem preco fica de fora
    assert r["lucro"] == 0.0           # ganhou 2.00, apostou 2.00
    assert r["retorno"] == 0.0


def test_lucro_sem_nada_conferido_nao_inventa_numero(tmp_path):
    db = tmp_path / "t.db"
    banco.guardar_entradas(db, [_entrada()])
    assert banco.lucro_das_entradas(db)["entradas"] == 0


# --------------------------------------------------------------------------
# As divisoes que so existem nesta fonte
# --------------------------------------------------------------------------


def _bruta(**kw):
    padrao = {
        "Div": "SC0", "Date": "15/09/2026", "Time": "15:00",
        "HomeTeam": "Celtic", "AwayTeam": "Rangers", "Referee": "J Beaton",
        "FTHG": "2", "FTAG": "1", "HTHG": "1", "HTAG": "0",
    }
    return {**padrao, **kw}


def test_traduz_para_o_formato_que_o_resto_do_projeto_fala():
    """
    O projeto inteiro fala o formato da football-data.org.

    Traduzir na entrada custa uma funcao; nao traduzir custaria um caminho
    paralelo na tabela de times, na previsao, no painel e no banco.
    """
    p = mercado._como_partida(_bruta(), "SC0", encerrada=True)
    assert p["homeTeam"]["name"] == "Celtic"
    assert p["score"]["fullTime"] == {"home": 2, "away": 1}
    assert p["score"]["halfTime"] == {"home": 1, "away": 0}
    assert p["competition"] == {"name": "Campeonato Escocês", "code": "SC0"}
    assert p["area"]["name"] == "Escócia"
    assert p["status"] == "FINISHED"


def test_arbitro_vem_antes_do_jogo_nesta_fonte():
    """Ao contrario da football-data.org, que so publica depois do apito."""
    p = mercado._como_partida(_bruta(), "SC0", encerrada=False)
    assert p["referees"] == [{"type": "REFEREE", "name": "J Beaton"}]
    assert p["status"] == "TIMED"


def test_sem_arbitro_a_lista_fica_vazia_e_nao_com_nome_em_branco():
    p = mercado._como_partida(_bruta(Referee=""), "SC0", encerrada=True)
    assert p["referees"] == []


def test_jogo_encerrado_sem_placar_e_descartado():
    assert mercado._como_partida(
        _bruta(FTHG="", FTAG=""), "SC0", encerrada=True
    ) is None


def test_jogo_marcado_sem_placar_continua_valendo():
    p = mercado._como_partida(_bruta(FTHG="", FTAG=""), "SC0", encerrada=False)
    assert p is not None
    assert p["score"]["fullTime"]["home"] is None


def test_linha_sem_time_e_descartada():
    assert mercado._como_partida(
        _bruta(HomeTeam=""), "SC0", encerrada=True
    ) is None


def test_identificador_nao_muda_entre_execucoes():
    """
    E o que liga a previsao de hoje ao resultado de amanha no banco.

    hash() do Python nao serviria: ele muda a cada processo, e a previsao
    de ontem nunca reencontraria o jogo dela.
    """
    a = mercado._identificador("SC0", "2026-09-15", "Celtic", "Rangers")
    b = mercado._identificador("SC0", "2026-09-15", "Celtic", "Rangers")
    assert a == b
    assert a != mercado._identificador("SC0", "2026-09-15", "Rangers", "Celtic")


def test_identificador_nao_invade_a_faixa_da_outra_fonte():
    """Os ids da football-data.org sao da ordem de centenas de milhares."""
    for partes in (("SC0", "Celtic"), ("T1", "2026-01-01", "A", "B")):
        assert mercado._identificador(*partes) > 900_000_000


def test_mandante_e_visitante_sao_times_diferentes():
    p = mercado._como_partida(_bruta(), "SC0", encerrada=True)
    assert p["homeTeam"]["id"] != p["awayTeam"]["id"]


def test_mesmo_time_em_divisoes_diferentes_nao_se_confunde():
    """Ha "Celtic" na Escocia e times homonimos em outras divisoes."""
    assert (mercado._identificador("SC0", "Celtic")
            != mercado._identificador("SC1", "Celtic"))


# --------------------------------------------------------------------------
# _baixar: cache eterno so serve para temporada encerrada
# --------------------------------------------------------------------------
#
# O bug real: o cache nao distinguia temporada encerrada (nao muda mais) de
# temporada em andamento (ganha jogo toda semana) - uma vez escrito, o
# arquivo da temporada atual nunca era buscado de novo, mesmo rodando o
# pipeline todo dia.


def _tornar_velho(caminho, horas):
    marca = time.time() - horas * 3600
    os.utime(caminho, (marca, marca))


def test_sem_revalidar_usa_cache_por_mais_velho_que_esteja(tmp_path, monkeypatch):
    destino = tmp_path / "arquivo.csv"
    destino.write_text("dado antigo", encoding="latin-1")
    _tornar_velho(destino, horas=1000)

    monkeypatch.setattr(
        mercado.requests, "get",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("bateu na rede")),
    )

    texto, do_cache = mercado._baixar("http://x", destino, revalidar=False)
    assert texto == "dado antigo"
    assert do_cache is True


def test_revalidar_com_cache_fresco_nao_bate_na_rede(tmp_path, monkeypatch):
    destino = tmp_path / "arquivo.csv"
    destino.write_text("dado de agora", encoding="latin-1")  # mtime = agora

    monkeypatch.setattr(
        mercado.requests, "get",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("bateu na rede")),
    )

    texto, do_cache = mercado._baixar("http://x", destino, revalidar=True)
    assert texto == "dado de agora"
    assert do_cache is True


def test_revalidar_com_cache_velho_busca_de_novo(tmp_path, monkeypatch):
    monkeypatch.setattr(mercado, "CACHE", tmp_path)
    destino = tmp_path / "arquivo.csv"
    destino.write_text("dado antigo", encoding="latin-1")
    # Uma hora alem da validade (que vem do intervalo entre execucoes).
    validade = mercado.IDADE_MAXIMA_TEMPORADA_ATUAL.total_seconds() / 3600
    _tornar_velho(destino, horas=validade + 1)

    class RespostaFalsa:
        content = b"dado novo"

        def raise_for_status(self):
            pass

    monkeypatch.setattr(mercado.requests, "get", lambda *_a, **_k: RespostaFalsa())

    texto, do_cache = mercado._baixar("http://x", destino, revalidar=True)
    assert texto == "dado novo"
    assert do_cache is False
    assert destino.read_text(encoding="latin-1") == "dado novo"


def test_revalidar_com_cache_dentro_da_validade_ainda_nao_busca(tmp_path, monkeypatch):
    """Abaixo da idade maxima - quem roda o pipeline a mao logo depois de
    uma execucao nao baixa tudo de novo."""
    destino = tmp_path / "arquivo.csv"
    destino.write_text("dado ainda valido", encoding="latin-1")
    validade = mercado.IDADE_MAXIMA_TEMPORADA_ATUAL.total_seconds() / 3600
    _tornar_velho(destino, horas=validade - 0.5)

    monkeypatch.setattr(
        mercado.requests, "get",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("bateu na rede")),
    )

    texto, do_cache = mercado._baixar("http://x", destino, revalidar=True)
    assert texto == "dado ainda valido"
    assert do_cache is True
