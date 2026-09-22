"""
A distribuicao de Poisson.

Vale a pena testar contra a conta feita a mao: e a base de tudo que o
projeto afirma, e um erro aqui nao apareceria como excecao, so como
probabilidade errada em toda a tela.
"""
import pytest

from nucleo import poisson


def test_probabilidade_de_uma_quantidade_exata():
    # Com media 2, a chance de sair exatamente 2 e e^-2 * 2^2 / 2! = 0,2707
    assert poisson.probabilidade_de(2.0, 2) == pytest.approx(0.2707, abs=1e-4)
    # Media zero: so o zero acontece.
    assert poisson.probabilidade_de(0.0, 0) == 1.0
    assert poisson.probabilidade_de(0.0, 3) == 0.0


def test_distribuicao_soma_quase_um():
    """
    O que falta para 1 e a cauda cortada pelo teto.

    Com media 1,5 e teto 12, sobram 8 bilionesimos de fora. E essa folga
    que justifica normalizar a matriz de placares em vez de confiar que a
    soma ja da 1.
    """
    assert sum(poisson.distribuicao(1.5)) == pytest.approx(1.0, abs=1e-7)
    # Media alta contra teto baixo: sobra cauda de fora, e e esperado.
    assert sum(poisson.distribuicao(8.0, teto=5)) < 0.3


def test_matriz_de_placares_soma_exatamente_um():
    """
    Normalizar nao e detalhe.

    Sem isso as probabilidades fecham em 99,9%, o 1x2 nao soma 1 e o erro
    aparece ampliado nas combinadas, que multiplicam varias delas.
    """
    grade = poisson.matriz_de_placares(1.6, 1.1)
    assert sum(sum(linha) for linha in grade) == pytest.approx(1.0, abs=1e-12)


def test_placar_mais_provavel_segue_as_medias():
    grade = poisson.matriz_de_placares(2.4, 0.7)
    melhor = max(
        ((i, j, p) for i, linha in enumerate(grade)
         for j, p in enumerate(linha)),
        key=lambda x: x[2],
    )
    assert melhor[0] > melhor[1]   # o lado de media maior faz mais gols


def test_chance_de_passar_bate_a_conta_de_poisson():
    # Media 2, mais de 2,5 => 1 - e^-2 (1 + 2 + 2) = 0,3233
    assert poisson.chance_de_passar(2.0, 2.5) == pytest.approx(0.3233, abs=1e-4)
    assert poisson.chance_de_passar(12.0, 2.5) > 0.999
    assert poisson.chance_de_passar(0.5, 11.5) < 1e-9


def test_chance_de_passar_cai_conforme_a_linha_sobe():
    valores = [poisson.chance_de_passar(3.0, n) for n in (1.5, 2.5, 3.5, 4.5)]
    assert valores == sorted(valores, reverse=True)


def test_chance_de_pelo_menos_um():
    assert poisson.chance_de_pelo_menos_um(0.0) == 0.0
    assert poisson.chance_de_pelo_menos_um(1.0) == pytest.approx(0.6321, abs=1e-4)
    assert poisson.chance_de_pelo_menos_um(5.0) > 0.99


def test_teto_maior_nao_muda_o_resultado_na_pratica():
    """Se mudasse, o teto padrao estaria baixo demais."""
    a = poisson.matriz_de_placares(1.6, 1.1, teto=12)
    b = poisson.matriz_de_placares(1.6, 1.1, teto=20)
    # A diferenca medida e da ordem de 2 bilionesimos - invisivel em
    # qualquer numero que chegue a tela, que mostra duas casas.
    assert a[1][1] == pytest.approx(b[1][1], abs=1e-6)


# --------------------------------------------------------------------------
# O encolhimento, que mora em forca_dos_times mas responde a mesma pergunta:
# quanto de um numero medido em pouca amostra se pode levar a serio.
# --------------------------------------------------------------------------

from nucleo.forca_dos_times import encolher  # noqa: E402


def test_encolher_puxa_para_a_media_com_poucos_jogos():
    # Sem jogo nenhum, a forca do time e a media da liga.
    assert encolher(2.0, 0, encolhimento=6) == pytest.approx(1.0)
    # Com a amostra do tamanho do encolhimento, fica no meio do caminho.
    assert encolher(2.0, 6, encolhimento=6) == pytest.approx(1.5)
    # Com amostra grande, quase nao sobra encolhimento.
    assert encolher(2.0, 94, encolhimento=6) == pytest.approx(1.94)


def test_encolher_trata_buraco_na_tabela():
    """
    Time que ainda nao jogou fora de casa tem NaN na forca de visitante.

    Sem este tratamento o NaN contamina a multiplicacao inteira e o jogo
    some da tela sem erro nenhum, que e a pior forma de quebrar.
    """
    assert encolher(None, 10) == pytest.approx(1.0)
    assert encolher(float("nan"), 10) == pytest.approx(1.0)
    assert encolher(2.0, None) == pytest.approx(1.0)
    assert encolher(2.0, float("nan")) == pytest.approx(1.0)


def test_encolhimento_maior_puxa_mais():
    """Escanteios usam 30; gols usam 6. A diferenca tem que aparecer."""
    gols = encolher(2.0, 10, encolhimento=6)
    escanteios = encolher(2.0, 10, encolhimento=30)
    assert 1.0 < escanteios < gols < 2.0
