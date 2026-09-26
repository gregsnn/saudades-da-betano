"""
Quanto vale cada liga, quando os times dela saem para jogar com os de fora.

Forca de ataque e defesa e sempre relativa a propria liga: 1,30 de ataque na
Premier League e 1,30 na Eredivisie nao valem a mesma coisa. Dentro de um
campeonato isso nao importa - todo mundo e medido na mesma regua. Na
Champions League importa muito, porque ali o lider da Eredivisie encontra o
quarto colocado da Premier League, e ate aqui o modelo tratava os dois
numeros como se fossem da mesma regua. O README ja avisava do limite; o
card so rebaixava a confianca.

Este modulo estima UM numero por liga a partir dos jogos em que times de
ligas diferentes se enfrentaram. Cada jogo entra com os gols esperados que o
modelo daria SEM o ajuste (a forca de cada time na liga dele, o ambiente de
gols da competicao) e com o placar que saiu. A pergunta e: por quanto
multiplicar o favoritismo de cada liga para que esses placares fiquem mais
provaveis? Maxima verossimilhanca, igual a `forca_mle`, so que com uma liga
no lugar de cada time.

Um numero por liga, e nao ataque e defesa separados: a amostra e pequena
(cerca de 100 jogos cruzados por temporada de Champions entre as ligas da
base) e dois parametros por liga seriam ruido caro.

O ajuste mexe so na DIFERENCA entre os dois lambdas, preservando a soma - o
mesmo principio de `ajustes_de_estilo`. Medido em walk-forward nos jogos
cruzados da Champions (175 jogos, 2024/25 e 2025/26, ver
ferramentas/backtest_entre_ligas.py):

    mercado        sem ajuste   com ajuste   ganho    IC 90%
    1X2 log loss   1,0029       0,9786       +2,4%    [-0,9%, +5,7%]
    1X2 Brier      0,6020       0,5823       +3,3%    [-0,8%, +7,3%]
    ambas marcam   0,6895       0,6793       +1,5%    [+0,2%, +2,8%]
    mais de 2.5    igual - a soma dos lambdas nao muda, por construcao

Aplicar o fator nos dois lambdas sem preservar a soma ganhava o mesmo no
1X2, mas piorava o mais de 2.5 em 0,4% - ficou de fora.

Remedido com cinco temporadas do FotMob, as tres copas europeias e 11
ligas (ferramentas/backtest_fator_copas.py, 775 jogos cruzados), o fator
ajustado nos jogos das tres copas melhora o 1X2 em +6,0% [+4,0%, +8,0%]
- mais que ajustado so na Champions (+4,5%). O ganho no ambas marcam das
duas temporadas era ruido: com cinco, -0,1% [-0,9%, +0,7%].
"""

import math

import numpy as np
from scipy.optimize import minimize

from nucleo import opcoes

# Abaixo disso a estimativa e mais chute que medida. Com 20 jogos cruzados
# a ridge ainda segura os fatores perto de 1; o efeito cresce com a amostra.
JOGOS_MINIMOS_PARA_AJUSTAR = 20

# Regularizacao por liga (ridge), em log. Escolhida no walk-forward entre
# 0,5 e 20: de 5 para cima o 1X2 praticamente empata, e 10 da fatores mais
# estaveis de uma rodada para outra.
PESO_DA_REGULARIZACAO = 10.0

# Fixa a media dos fatores (em log) em zero. So a diferenca entre duas ligas
# e identificavel pelos placares - sem isto todas poderiam subir juntas.
PESO_DA_ANCORAGEM = 10.0


def _pesos_por_idade(dias, meia_vida):
    return 0.5 ** (np.clip(np.asarray(dias, dtype=float), 0, None) / meia_vida)


class ForcaEntreLigas:
    """
    O fator de cada liga, num instante.

    Como `ForcaPorMaximaVerossimilhanca`, refaz a otimizacao inteira a cada
    `ajustar` - barato, porque sao poucas ligas e poucas centenas de jogos.
    """

    def __init__(self, meia_vida=None):
        self.meia_vida = meia_vida or opcoes.MEIA_VIDA_EM_DIAS
        self._log_fator = {}

    @property
    def ajustado(self):
        return bool(self._log_fator)

    def ajustar(self, partidas):
        """
        `partidas`: lista de dicts com `liga_casa`, `liga_fora` (a liga
        NACIONAL de cada time, nao a competicao do jogo), `lambda_casa`,
        `lambda_fora` (os gols esperados sem este ajuste), `gols_casa`,
        `gols_fora` e `dias_atras`.

        Jogos entre dois times da mesma liga nao dizem nada sobre a
        diferenca entre ligas e sao ignorados. Devolve False, sem fator
        nenhum, se sobrar amostra de menos.
        """
        cruzadas = [
            p for p in partidas
            if p["liga_casa"] != p["liga_fora"]
            and p["lambda_casa"] > 0 and p["lambda_fora"] > 0
        ]
        self._log_fator = {}
        if len(cruzadas) < JOGOS_MINIMOS_PARA_AJUSTAR:
            return False

        ligas = sorted(
            {p["liga_casa"] for p in cruzadas} | {p["liga_fora"] for p in cruzadas}
        )
        indice = {liga: i for i, liga in enumerate(ligas)}
        n = len(ligas)
        casa = np.array([indice[p["liga_casa"]] for p in cruzadas])
        fora = np.array([indice[p["liga_fora"]] for p in cruzadas])
        lam_casa = np.array([p["lambda_casa"] for p in cruzadas], dtype=float)
        lam_fora = np.array([p["lambda_fora"] for p in cruzadas], dtype=float)
        gc = np.array([p["gols_casa"] for p in cruzadas], dtype=float)
        gf = np.array([p["gols_fora"] for p in cruzadas], dtype=float)
        pesos = _pesos_por_idade(
            [p["dias_atras"] for p in cruzadas], self.meia_vida
        )

        def perda_e_gradiente(s):
            d = s[casa] - s[fora]
            a = lam_casa * np.exp(d)
            b = lam_fora * np.exp(-d)
            log_verossimilhanca = pesos * (
                gc * np.log(a) - a + gf * np.log(b) - b
            )
            # d(log-verossimilhanca)/d(d) de cada jogo.
            dd = pesos * ((gc - a) - (gf - b))
            gradiente = np.zeros(n)
            np.add.at(gradiente, casa, -dd)
            np.add.at(gradiente, fora, dd)
            media = s.mean()
            perda = (
                -log_verossimilhanca.sum()
                + PESO_DA_REGULARIZACAO * np.sum(s ** 2)
                + PESO_DA_ANCORAGEM * media ** 2
            )
            gradiente += (
                2 * PESO_DA_REGULARIZACAO * s
                + 2 * PESO_DA_ANCORAGEM * media / n
            )
            return perda, gradiente

        resultado = minimize(
            perda_e_gradiente, np.zeros(n), jac=True, method="L-BFGS-B"
        )
        if not np.all(np.isfinite(resultado.x)):
            return False

        self._log_fator = {liga: float(resultado.x[i]) for liga, i in indice.items()}
        return True

    def fator(self, liga):
        """
        Quanto a liga vale, em multiplicador (1,00 = media das ligas
        ajustadas). None se a liga nao estava na amostra.
        """
        if liga not in self._log_fator:
            return None
        return math.exp(self._log_fator[liga])

    def aplicar(self, lambda_casa, lambda_fora, liga_casa, liga_fora):
        """
        Os dois lambdas corrigidos pela diferenca entre as ligas, com a soma
        preservada. Sem fator para alguma das duas ligas, ou com as duas
        iguais, devolve como veio.
        """
        if liga_casa == liga_fora:
            return lambda_casa, lambda_fora
        if liga_casa not in self._log_fator or liga_fora not in self._log_fator:
            return lambda_casa, lambda_fora

        d = self._log_fator[liga_casa] - self._log_fator[liga_fora]
        novo_casa = lambda_casa * math.exp(d)
        novo_fora = lambda_fora * math.exp(-d)
        escala = (lambda_casa + lambda_fora) / (novo_casa + novo_fora)
        return novo_casa * escala, novo_fora * escala
