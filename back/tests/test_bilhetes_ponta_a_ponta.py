"""
O bilhete de ponta a ponta, com o que o gerador monta de verdade: 16 jogos
de producao (amostras_jogos_do_dia.json, previsoes de 02/10/2026) passam por
gerador -> banco -> conferencia -> bilhetes.json -> ao vivo, conferindo o
contrato da tela em cada saida.

Por que (01/10/2026): os testes de cada peca usavam bilhetes escritos a mao,
e o roteiro que so o gerador poe barrou a gravacao de todos os bilhetes em
producao. A amostra tem um roteiro de proposito (o teste confere).
"""

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import TypeAdapter

import banco
from casos import bilhetes as casos_bilhetes
from casos.ao_vivo import para_a_tela
from modelo import bilhetes_automaticos as automaticos
from saida.contrato import AoVivo, Bilhetes

AMOSTRA = Path(__file__).with_name("amostras_jogos_do_dia.json")
AGORA = datetime(2026, 10, 2, 9, 30, tzinfo=UTC)
DIA = "2026-10-02"
DEPOIS = datetime(2026, 10, 3, 12, 0, tzinfo=UTC)


@pytest.fixture
def montados(tmp_path):
    previsoes = json.loads(AMOSTRA.read_text(encoding="utf-8"))
    db = tmp_path / "h.db"
    # Roteiros na frente do rodizio: a amostra foi escolhida para ter um.
    novos = automaticos.montar(previsoes, AGORA, {"Roteiros": "acima"}, [], Counter())
    casos_bilhetes.gravar_no_banco(db, DIA, novos)
    return previsoes, db, novos


def test_o_que_o_gerador_monta_volta_igual_do_banco(montados):
    _, db, novos = montados
    assert any(s.get("roteiro") for b in novos for s in b["selecoes"])
    lidos = [b for _, b in banco.bilhetes_gravados(db, DIA)]
    assert json.dumps(lidos, sort_keys=True) == json.dumps(novos, sort_keys=True)


def _conferir_tudo(db, previsoes, caiu):
    """Todo mercado da amostra conferido: bateu, menos os do jogo `caiu`."""
    banco.guardar_mercados(db, previsoes)
    conn = banco._abrir(db)
    with conn:
        conn.execute("UPDATE mercados SET bateu = (fixture_id != ?)", (caiu,))
    conn.close()


def test_conferido_vira_arquivo_e_ao_vivo_no_contrato(montados, tmp_path):
    previsoes, db, novos = montados
    caiu = novos[0]["selecoes"][0]["fixture_id"]
    _conferir_tudo(db, previsoes, caiu)

    arquivo = casos_bilhetes.montar_arquivo(db, tmp_path / "sem_a_mao", DEPOIS)
    TypeAdapter(Bilhetes).validate_python(arquivo)
    situacoes = Counter(b["situacao"] for b in arquivo["bilhetes"])
    assert situacoes["nao_bateu"] >= 1 and situacoes["bateu"] >= 1

    resposta = para_a_tela({"jogos": []}, arquivo["bilhetes"], DEPOIS)
    TypeAdapter(AoVivo).validate_python(resposta)
    # Todo bilhete do dia tem o estado de agora, e o mesmo do arquivo.
    assert set(resposta["bilhetes"]) == {b["id"] for b in arquivo["bilhetes"]}
    for b in arquivo["bilhetes"]:
        assert resposta["bilhetes"][b["id"]]["resultado"] == b["estado"]["resultado"]
