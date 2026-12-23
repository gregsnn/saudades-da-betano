"""
Forca de ataque e defesa por maxima verossimilhanca.

`forca_dos_times.py` calcula a forca de um time como uma razao simples:
quanto ele produziu contra a media da liga. Isso nao corrige por quem ele
enfrentou - um time que fez 2 gols/jogo contra os piores da liga parece
igual a um que fez 2 gols/jogo contra os melhores.

Este modulo ajusta TODOS os times de uma liga ao mesmo tempo, maximizando a
verossimilhanca conjunta de todos os placares observados - o metodo
classico de Dixon-Coles. Isso da menos credito a quem so bateu time fraco, e
mais a quem fez gol contra time forte.

Nao tem vantagem de casa propria de proposito: a vantagem de casa ja vem de
fora, em `base_home`/`base_away` (a media separada de gols em casa e fora
que `HistoricoComPeso.medias_do_campeonato` ja calcula) - somar as duas
contaria a vantagem de casa em dobro.

Tambem nao separa ataque/defesa por mando (um unico par por time, nao
quatro) - foi o que testou bem, e com menos jogo por time, menos parametro
para ajustar e mais seguranca, nao menos.

Medido contra a razao simples em walk-forward, log loss do 1X2, reajustando
a cada 30 dias, so nos jogos que os dois modelos previram (10 ligas com
amostra confiavel; a 11a, Copa Libertadores, tinha so 12 jogos em comum e
foi descartada por amostra pequena demais para confiar):

    Serie A +1,60%          Primeira Liga +1,57%    Bundesliga +1,25%
    Ligue 1 +1,10%          Brasileirao +0,98%      Premier League +0,77%
    Championship +0,44%     Primera Division +0,46% Champions League +0,37%
    Eredivisie -0,57%

Ganhou em 9 de 10. So a Eredivisie perdeu, e por pouco. Precisa de scipy.
"""

import math

import numpy as np
from scipy.optimize import minimize

from nucleo import opcoes

# Abaixo disso o ajuste teria mais parametro que informacao - a otimizacao
# ate rodaria, mas o resultado seria ruido caro. A razao simples, que so
# precisa de um time por vez, continua servindo esses casos.
JOGOS_MINIMOS_PARA_AJUSTAR = 60
TIMES_MINIMOS_PARA_AJUSTAR = 6

# Escala da penalidade que fixa ataque e defesa em torno de zero (media da
# liga). Sem isso, ataque e defesa deslizam juntos - dobrar todo mundo por
# 2 e dividir tudo por 2 do exatamente o mesmo gol esperado - e o
# otimizador nunca converge para um unico ponto.
PESO_DA_ANCORAGEM = 10.0

# Regularizacao por time (ridge), separada da ancoragem de grupo acima. Sem
# isto, um time com poucos jogos e placar pouco variado (uma sequencia de
# vitorias identicas, por exemplo) deixa a verossimilhanca crescer sem
# limite - o otimizador empurra o parametro dele para o infinito tentando
# encaixar exatamente aquele placar. Medido: uma rede sintetica pequena com
# times sempre vencendo pelo mesmo placar gerava forca de ataque na casa
# dos bilhoes antes deste termo entrar.
PESO_DA_REGULARIZACAO = 0.05


def _pesos_por_idade(dias_de_cada_jogo, meia_vida):
    dias = np.clip(np.asarray(dias_de_cada_jogo, dtype=float), 0, None)
    return 0.5 ** (dias / meia_vida)


class ForcaPorMaximaVerossimilhanca:
    """
    O ajuste de uma liga, num instante.

    Ao contrario de HistoricoComPeso, nao e incremental: `ajustar` refaz a
    otimizacao inteira a cada chamada. Isso e aceitavel porque o pipeline
    roda uma vez por dia - cada execucao ja e, por si, um reajuste novo.
    Rodar isto por jogo, como HistoricoComPeso faz, seria caro demais e
    desnecessario.
    """

    def __init__(self, meia_vida=None):
        self.meia_vida = meia_vida or opcoes.MEIA_VIDA_EM_DIAS
        self._indice: dict[str, int] = {}
        self._jogos = np.zeros(0)
        self._ataque: np.ndarray | None = None
        self._defesa: np.ndarray | None = None

    @property
    def ajustado(self):
        return self._ataque is not None

    def ajustar(self, partidas):
        """
        `partidas`: lista de dicts com `casa`, `fora`, `gols_casa`,
        `gols_fora`, `dias_atras` (idade do jogo em dias, ja calculada por
        quem chama - este modulo nao sabe que horas sao).

        Devolve False sem ajustar nada se faltar time ou jogo - quem chama
        cai de volta para a razao simples nesse caso. Um ajuste que nao
        convergiu nunca fica de pe: melhor a razao simples que um numero
        que a otimizacao nao sustentou.
        """
        times = sorted(
            {p["casa"] for p in partidas} | {p["fora"] for p in partidas}
        )
        amostra_curta = len(partidas) < JOGOS_MINIMOS_PARA_AJUSTAR
        poucos_times = len(times) < TIMES_MINIMOS_PARA_AJUSTAR
        if amostra_curta or poucos_times:
            return False

        indice = {t: i for i, t in enumerate(times)}
        n = len(times)
        casa_idx = np.array([indice[p["casa"]] for p in partidas])
        fora_idx = np.array([indice[p["fora"]] for p in partidas])
        gc = np.array([p["gols_casa"] for p in partidas], dtype=float)
        gf = np.array([p["gols_fora"] for p in partidas], dtype=float)
        base_casa = np.array([p["base_casa"] for p in partidas], dtype=float)
        base_fora = np.array([p["base_fora"] for p in partidas], dtype=float)
        pesos = _pesos_por_idade(
            [p["dias_atras"] for p in partidas], self.meia_vida
        )

        def perda_e_gradiente(params):
            ataque, defesa = params[:n], params[n:]
            lam_casa = base_casa * np.exp(ataque[casa_idx] - defesa[fora_idx])
            lam_fora = base_fora * np.exp(ataque[fora_idx] - defesa[casa_idx])
            log_verossimilhanca = pesos * (
                gc * np.log(lam_casa) - lam_casa
                + gf * np.log(lam_fora) - lam_fora
            )
            ancoragem = PESO_DA_ANCORAGEM * (ataque.mean() ** 2 + defesa.mean() ** 2)
            regularizacao = PESO_DA_REGULARIZACAO * (
                np.sum(ataque ** 2) + np.sum(defesa ** 2)
            )
            # Quanto cada jogo passou do esperado: e o que puxa o ataque de um
            # e a defesa do outro.
            sobra_casa, sobra_fora = pesos * (gc - lam_casa), pesos * (gf - lam_fora)
            do_ataque = (np.bincount(casa_idx, sobra_casa, n)
                         + np.bincount(fora_idx, sobra_fora, n))
            da_defesa = -(np.bincount(fora_idx, sobra_casa, n)
                          + np.bincount(casa_idx, sobra_fora, n))
            gradiente = 2 * PESO_DA_REGULARIZACAO * params - np.concatenate([
                do_ataque - 2 * PESO_DA_ANCORAGEM * ataque.mean() / n,
                da_defesa - 2 * PESO_DA_ANCORAGEM * defesa.mean() / n])
            return (-log_verossimilhanca.sum() + ancoragem + regularizacao,
                    gradiente)

        resultado = minimize(
            perda_e_gradiente, np.zeros(2 * n), jac=True, method="L-BFGS-B",
            options={"maxiter": 300}
        )
        if not resultado.success and resultado.nit < 2:
            return False

        self._indice = indice
        self._jogos = np.bincount(casa_idx, pesos, n) + np.bincount(fora_idx, pesos, n)
        self._ataque = resultado.x[:n]
        self._defesa = resultado.x[n:]
        return True

    def forca(self, time):
        """
        (forca_de_ataque, forca_de_defesa) do time, na mesma unidade que a
        razao simples ja usa (1.00 = media da liga) - o suficiente para
        plugar direto onde `attack_strength`/`defense_strength` entravam.

        None se o ajuste nao aconteceu ou o time nao estava na amostra
        (promovido depois do ajuste, por exemplo).
        """
        ataque, defesa = self._ataque, self._defesa
        if ataque is None or defesa is None or time not in self._indice:
            return None
        i = self._indice[time]
        return math.exp(ataque[i]), math.exp(-defesa[i])

    def jogos(self, time):
        """Quantos jogos do time sustentam a forca, com o peso da idade (0: nenhum)."""
        return float(self._jogos[self._indice[time]]) if time in self._indice else 0.0
