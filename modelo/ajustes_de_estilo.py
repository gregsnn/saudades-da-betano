"""
Pequenos empurroes no lambda que o gol sozinho nao capta.

Escanteio e cartao viraram tela propria porque tem linha de aposta e sentido
por si so (10,5 escanteios e pergunta que faz sentido sozinha). Chute a gol e
profundidade de construcao nao tem isso - sao estatisticas de ESTILO que so
importam pelo que dizem sobre o PROPRIO gol. Por isso, em vez de virarem
mercado novo, ajustam os dois lambdas antes da conta de Poisson: o resto do
pipeline (calibracao, 1º/2º tempo, combinadas, intervalo de incerteza) nao
muda uma linha, porque todos partem do lambda ja ajustado.

O ajuste mexe so na DIFERENCA entre os lambdas, preservando a soma (gols
totais esperados) que o modelo de gols ja calcula:

    margem_estilo = inclinacao * (estilo_casa - estilo_fora) + intercepto
    margem_final  = margem_nossa + peso * (margem_estilo - margem_nossa)

`estilo_casa`/`estilo_fora` vem do mesmo motor que escanteios e cartoes usam
(HistoricoComPeso: forca de ataque, decaimento no tempo, encolhida para a
media enquanto a amostra e curta) - nao a media crua dos ultimos jogos.

Cada candidato foi medido do mesmo jeito, sem excecao: metade dos jogos
treina a reta E o peso da mistura (grade de 0,0 a 1,0), a outra metade mede o
Brier do 1X2 sem ter visto nada disso. So o peso que venceu no treino e usado
aqui - nunca escolhido a mao.

    chutes a gol      peso 0,7   Brier caiu 1,34% no teste (7.428 jogos, 8 ligas)
    deep completions  peso 0,6   Brier caiu 0,94% no teste (6.228 jogos, 5 ligas)

Nos dois, o peso otimo ficou no MEIO da grade, nao numa ponta - o que separa
sinal proprio de eco do que o modelo ja sabe. Foi assim que o handicap
asiatico foi descartado: la o peso otimo era 1,0 (jogar o modelo fora e usar
so o mercado), sinal de que ele so repetia, melhor, o que gol e xG ja diziam
- e usa-lo violaria o principio do projeto de calcular a partir de
estatistica, nao de preco de aposta. PPDA, cartao vermelho e falta tambem
foram testados e descartados antes de chegar aqui: a correlacao com o erro
que sobra do modelo de gols era proxima de zero.
"""

from collections import defaultdict

from nucleo import nomes_de_times as nomes
from nucleo import opcoes
from nucleo.forca_dos_times import HistoricoComPeso

# Mesma amostra minima de escanteios e cartoes: com encolhimento de 30,
# abaixo disso a forca do time e quase toda media da liga.
JOGOS_MINIMOS_DO_TIME = 10
JOGOS_MINIMOS_DA_LIGA = 40

# Retas e pesos medidos em modelo_de_gols + HistoricoComPeso, walk-forward,
# nos jogos de 2023 a 2026 de ate 8 ligas (chutes) e 5 ligas (deep, as que
# tem Understat). Ver o cabecalho do modulo para os numeros do teste.
CHUTES_A_GOL = {"inclinacao": 0.68872, "intercepto": -0.33003, "peso": 0.7}
DEEP_COMPLETIONS = {"inclinacao": 0.30749, "intercepto": -0.11917, "peso": 0.6}


class AjusteDeEstilo:
    """
    Um empurrao no lambda, com a traducao de nome embutida.

    A estatistica de estilo vem de uma fonte com nomes de time proprios
    (football-data.co.uk ou Understat, cada uma do seu jeito); `casar_nomes`
    guarda a traducao uma vez, e `aplicar` ja recebe e devolve os nomes do
    nosso lado - quem chama nao precisa saber que a traducao existe.
    """

    def __init__(self, inclinacao, intercepto, peso):
        self.inclinacao = inclinacao
        self.intercepto = intercepto
        self.peso = peso
        self.historico = HistoricoComPeso(
            encolhimento=opcoes.ENCOLHIMENTO_DOS_EXTRAS,
            separar_mando=False,
            jogos_minimos_do_time=JOGOS_MINIMOS_DO_TIME,
            jogos_minimos_da_liga=JOGOS_MINIMOS_DA_LIGA,
        )
        self.traducao = {}

    def alimentar(self, linhas, coluna_casa, coluna_fora):
        """Registra o historico em ordem de data - decaimento exige isso."""
        for linha in sorted(linhas, key=lambda x: x["data"]):
            if linha.get(coluna_casa) is None or linha.get(coluna_fora) is None:
                continue
            self.historico.avancar_ate(linha["data"])
            self.historico.registrar(
                linha["liga"], linha["casa"], linha["fora"],
                linha[coluna_casa], linha[coluna_fora],
            )
        return self

    def casar_nomes(self, nossos_times_por_liga):
        """
        Monta nosso-nome -> nome-da-fonte, por liga.

        O casamento vai da fonte para o nosso lado porque a tabela manual de
        `nomes` e chaveada pelos nomes de la; invertemos depois, que e o
        sentido que `aplicar` precisa consultar.
        """
        times_da_fonte_por_liga = defaultdict(set)
        for (liga, equipe) in self.historico.times:
            times_da_fonte_por_liga[liga].add(equipe)

        for liga, nossos in nossos_times_por_liga.items():
            da_fonte = times_da_fonte_por_liga.get(liga)
            if not da_fonte:
                continue
            mapa = nomes.mapear(da_fonte, nossos)[0]
            self.traducao[liga] = {nosso: deles for deles, nosso in mapa.items()}
        return self

    def aplicar(self, liga, nosso_casa, nosso_fora, lambda_home, lambda_away):
        """
        Devolve os lambdas ajustados, ou os mesmos de entrada sem historico.

        Sem traducao, sem os dois times mapeados, ou sem amostra minima no
        historico: o jogo segue com o lambda que o gol sozinho ja deu. Faltar
        o ajuste nunca e erro, e a resposta certa quando falta o dado.
        """
        mapa = self.traducao.get(liga)
        if not mapa:
            return lambda_home, lambda_away
        casa, fora = mapa.get(nosso_casa), mapa.get(nosso_fora)
        if not casa or not fora:
            return lambda_home, lambda_away

        previsto = self.historico.prever(liga, casa, fora)
        if not previsto:
            return lambda_home, lambda_away

        estilo_casa, estilo_fora = previsto
        margem_estilo = self.inclinacao * (estilo_casa - estilo_fora) + self.intercepto
        margem_nossa = lambda_home - lambda_away
        margem_final = margem_nossa + self.peso * (margem_estilo - margem_nossa)

        soma = lambda_home + lambda_away
        return (
            max((soma + margem_final) / 2, 0.01),
            max((soma - margem_final) / 2, 0.01),
        )


def construir_chutes(nossos_times_por_liga, historico_das_planilhas):
    """Ajuste de chutes a gol, ja alimentado e com os nomes casados."""
    ajuste = AjusteDeEstilo(**CHUTES_A_GOL)
    ajuste.alimentar(historico_das_planilhas, "chutes_gol_casa", "chutes_gol_fora")
    ajuste.casar_nomes(nossos_times_por_liga)
    return ajuste


def construir_deep(nossos_times_por_liga, partidas_com_deep):
    """Ajuste de deep completions, ja alimentado e com os nomes casados."""
    ajuste = AjusteDeEstilo(**DEEP_COMPLETIONS)
    ajuste.alimentar(partidas_com_deep, "deep_casa", "deep_fora")
    ajuste.casar_nomes(nossos_times_por_liga)
    return ajuste


def aplicar_todos(ajustes, liga, casa, fora, lambda_home, lambda_away):
    """Passa os lambdas por cada ajuste em sequencia."""
    for ajuste in ajustes:
        lambda_home, lambda_away = ajuste.aplicar(
            liga, casa, fora, lambda_home, lambda_away
        )
    return lambda_home, lambda_away
