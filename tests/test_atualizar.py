"""
Fumaca: o pipeline inteiro, do fio de rede simulado ate os arquivos finais.

Nao testa se os numeros batem - isso e trabalho dos testes unitarios de cada
modulo. Testa se a fiacao aguenta: import certo, funcao chamada com o
argumento certo, chave que existe onde alguem assume que existe.

Toda vez que um bug de fiacao apareceu neste projeto - import quebrado,
KeyError num dicionario de teste que nao acompanhou o schema, uma chave de
mercado corrompida por um replace cego durante a reorganizacao em pastas -
so apareceu rodando `atualizar.py` de verdade, gastando requisicao real da
API. Este teste pega a mesma classe de erro sem gastar nada: as tres fontes
de rede sao substituidas no nivel mais alto de cada modulo - a funcao que
`atualizar.py` chama, nao o `requests.get` por baixo dela - entao a fiacao
inteira roda, so a rede que nunca sai da maquina.

Confirmado por inspecao (nao por esperanca): as tres chamadas de rede do
projeto sao `fonte_football_data_org.sessao.get`,
`fonte_football_data_uk.requests.get` (tres pontos) e
`fonte_understat.requests.get`. As funcoes trocadas aqui embrulham todas
elas - nenhum `requests.get` real e alcancavel a partir deste teste.
"""

from datetime import date, timedelta

import pytest

import atualizar
from fontes import fonte_football_data_org as api
from fontes import fonte_football_data_uk as planilhas_publicas
from fontes import fonte_understat
from nucleo import opcoes

# Poucos times, poucas rodadas: o bastante para passar dos minimos do
# modelo, pouco o bastante para o teste rodar em milissegundos.
TIMES = ["Time A", "Time B", "Time C", "Time D", "Time E", "Time F"]


def _partidas_encerradas(inicio, rodadas=3):
    """Round-robin simples: cada time joga em casa e fora contra os outros."""
    partidas, identificador, dia = [], 1, inicio
    for _ in range(rodadas):
        for casa in TIMES:
            for fora in TIMES:
                if casa == fora:
                    continue
                partidas.append({
                    "id": identificador,
                    "utcDate": f"{dia.isoformat()}T15:00:00Z",
                    "status": "FINISHED",
                    "matchday": identificador,
                    "competition": {"name": "Liga de Teste", "code": "PL"},
                    "area": {"name": "Testelandia"},
                    "homeTeam": {
                        "id": 100 + TIMES.index(casa), "name": casa,
                    },
                    "awayTeam": {
                        "id": 100 + TIMES.index(fora), "name": fora,
                    },
                    "score": {
                        "fullTime": {"home": 1, "away": 1},
                        "halfTime": {"home": 0, "away": 1},
                    },
                    "referees": [],
                })
                identificador += 1
                dia += timedelta(days=1)
    return partidas


def _partida_marcada(daqui_a_dias):
    quando = date.today() + timedelta(days=daqui_a_dias)
    return {
        "id": 9999,
        "utcDate": f"{quando.isoformat()}T15:00:00Z",
        "status": "TIMED",
        "matchday": 999,
        "competition": {"name": "Liga de Teste", "code": "PL"},
        "area": {"name": "Testelandia"},
        "homeTeam": {"id": 100, "name": "Time A"},
        "awayTeam": {"id": 101, "name": "Time B"},
        "score": {
            "fullTime": {"home": None, "away": None},
            "halfTime": {"home": None, "away": None},
        },
        "referees": [],
    }


@pytest.fixture
def sem_rede(monkeypatch, tmp_path):
    """
    Substitui as tres fontes por dados sinteticos e os caminhos de saida
    por uma pasta temporaria. Nenhuma chamada sai da maquina, e nada deste
    teste toca os arquivos reais do projeto.
    """
    encerradas = _partidas_encerradas(date.today() - timedelta(days=90))
    marcada = _partida_marcada(2)

    def buscar_temporada_falso(_codigo, temporada, _pode_ficar_em_cache):
        # So a temporada atual traz jogos - as anteriores voltam vazias,
        # senao os mesmos ids apareceriam tres vezes na lista final.
        if temporada != opcoes.TEMPORADA_ATUAL:
            return {"competition": {"name": "Liga de Teste"}, "matches": []}, True
        return (
            {
                "competition": {"name": "Liga de Teste", "code": "PL"},
                "matches": encerradas + [marcada],
            },
            False,
        )

    monkeypatch.setattr(opcoes, "CHAVE_DA_API", "chave-falsa-para-teste")
    monkeypatch.setattr(api, "buscar_temporada", buscar_temporada_falso)
    monkeypatch.setattr(
        api, "ler_competicoes_escolhidas",
        lambda: [("PL", opcoes.TEMPORADA_ATUAL)],
    )

    # As outras duas fontes voltam vazias. O pipeline tem que absorver isso
    # sem quebrar - e essa e a propria garantia que este teste verifica:
    # cada chamador ja trata fonte fora do ar, entao "sem dado" nao pode
    # virar excecao nao tratada.
    monkeypatch.setattr(planilhas_publicas, "carregar", lambda *_a, **_k: [])
    monkeypatch.setattr(planilhas_publicas, "temporadas_novas", lambda *_a, **_k: [])
    monkeypatch.setattr(planilhas_publicas, "proximos_novos", lambda: [])
    monkeypatch.setattr(fonte_understat, "carregar", lambda *_a, **_k: [])

    # A fixture tem poucos jogos por time; o teste nao pode depender do
    # .env de quem roda a suite para passar dos minimos do relatorio.
    monkeypatch.setattr(opcoes, "JOGOS_MINIMOS", 5)
    monkeypatch.setattr(opcoes, "JOGOS_MINIMOS_POR_MANDO", 3)

    monkeypatch.setattr(opcoes, "PASTA_DADOS", tmp_path / "dados")
    monkeypatch.setattr(opcoes, "BANCO", tmp_path / "historico.db")
    monkeypatch.setattr(
        opcoes, "ARQUIVO_CALIBRACAO", tmp_path / "calibracao_ajustada.json"
    )
    # Sem arquivo de ligas, a terceira fonte fica desligada: o teste nao
    # pode depender das ligas que quem roda a suite escolheu, nem da rede.
    monkeypatch.setattr(
        opcoes, "ARQUIVO_LIGAS_FOTMOB", tmp_path / "sem_ligas_fotmob.txt"
    )
    monkeypatch.setattr(opcoes, "PASTA_EXPORTACOES", tmp_path / "exportacoes")
    monkeypatch.setattr(opcoes, "CACHE_DA_API", tmp_path / "cache")

    return tmp_path


def test_pipeline_inteiro_nao_quebra(sem_rede):
    """
    De ponta a ponta, com dado sintetico: se a fiacao estiver certa, saem
    os dados do painel e o banco - sem gastar uma requisicao sequer.
    """
    # O arquivo de uma aba que saiu, vindo do ramo dados: tem que sumir.
    (sem_rede / "dados").mkdir(exist_ok=True)
    (sem_rede / "dados" / "destaques.json").write_text("{}", encoding="utf-8")
    atualizar.main()
    assert not (sem_rede / "dados" / "destaques.json").exists()

    assert (sem_rede / "historico.db").exists()
    # Nem pagina HTML nem CSV: desde 26/09/2026 so os JSON do painel.
    assert not (sem_rede / "jogos.html").exists()
    assert not (sem_rede / "exportacoes").exists()

    import json

    dados = sem_rede / "dados"
    meta = json.loads((dados / "meta.json").read_text(encoding="utf-8"))
    jogos = json.loads((dados / "jogos.json").read_text(encoding="utf-8"))
    assert meta["jogos"] == len(jogos) > 0
    for nome in ("resultados", "revisao", "desempenho"):
        assert json.loads((dados / f"{nome}.json").read_text(encoding="utf-8"))


def test_pipeline_roda_duas_vezes_sem_quebrar(sem_rede):
    """
    A segunda execucao e a que costuma expor o bug que a primeira nao
    revela: previsao ja conferida sendo reescrita, UNIQUE constraint do
    banco, coluna que so a migracao da segunda chamada acrescenta.
    """
    atualizar.main()
    atualizar.main()

    assert (sem_rede / "dados" / "jogos.json").exists()


def test_arquivo_fora_do_contrato_nao_e_gravado(tmp_path):
    import pytest

    from saida import dados_json

    # meta.json sem "jogos": a tela quebraria. A gravacao para antes.
    with pytest.raises(dados_json.ForaDoContrato, match="jogos"):
        dados_json._escrever(tmp_path, "meta.json", {
            "formato": 1, "atualizado_em": "2026-09-26T18:00-03:00",
            "ligas": 3, "ignorados": 0,
        })
    assert not (tmp_path / "meta.json").exists()


def test_contrato_da_tela_em_dia():
    # O JSON Schema que a tela usa (painel/src/api) saiu do contrato atual.
    import importlib.util
    from pathlib import Path

    caminho = Path(__file__).resolve().parent.parent / "ferramentas" / "contrato.py"
    especificacao = importlib.util.spec_from_file_location("contrato", caminho)
    ferramenta = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(ferramenta)
    assert ferramenta.main(["--conferir"]) == 0


def test_contrato_confere_o_json_e_nao_o_dict(tmp_path):
    # No Python a linha de escanteio e a chave 8.5 (numero); no JSON vira
    # "8.5". A conferencia olha o que vai para o disco - foi o que derrubou
    # a primeira execucao real com o contrato.
    import json

    from saida import dados_json
    from saida.contrato import Jogo

    obrigatorios = {
        nome: (0.5 if campo.annotation is float else
               1 if campo.annotation is int else
               "alta" if nome == "confidence" else "x")
        for nome, campo in Jogo.model_fields.items() if campo.is_required()
    }
    jogo = {**obrigatorios, "extras": {"escanteios": {
        "casa": 5.1, "fora": 4.2, "total": 9.3, "linhas": {8.5: 0.61, 9.5: 0.48},
    }}}
    arquivo = dados_json._escrever(tmp_path, "jogos.json", [jogo])
    linhas = json.loads(arquivo.read_text(encoding="utf-8"))[0]["extras"]["escanteios"]
    assert linhas["linhas"] == {"8.5": 0.61, "9.5": 0.48}
