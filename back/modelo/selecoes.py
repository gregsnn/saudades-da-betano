"""
Gols esperados de jogo de seleção, a partir do Elo.

Clube joga 40 vezes por ano contra os mesmos adversários; seleção joga dez,
contra quem a confederação sortear. A força em gols, medida como nos
clubes, não tem régua comum entre Ásia e América do Sul - e foi assim que o
modelo de clubes deu 37% ao Brasil contra a Austrália. Aqui a régua é o
Elo, que é uma escala só para o mundo inteiro.

Para cada seleção, num jogo:

    log(gols esperados) = a + b * (Elo dela - Elo do adversário) / 400
                          + h * mando + f * (amistoso)

com mando +1 jogando em casa, -1 fora e 0 em campo neutro. Quatro números,
ajustados por máxima verossimilhança (Poisson) em todos os jogos de seleção
do eloratings - dezenas de milhares. Amistoso tem termo próprio porque é
outro jogo: time misto, ritmo baixo, muita substituição.

Medido em walk-forward (ferramentas/backtest_selecoes.py): cada ano previsto
com os parâmetros ajustados só nos anos anteriores.
"""

import math

import numpy as np
from scipy.optimize import minimize

# Amistosos no eloratings.
AMISTOSO = "F"

# O quanto os gols esperados pelo Elo erram, em termos relativos: o desvio
# da faixa de incerteza do card. Medido pela variacao que sobra alem do
# Poisson nos jogos de 2021 a 2026, cada ano com os parametros ajustados so
# nos anteriores (ferramentas/backtest_selecoes.py): se o gol esperado
# erra por um fator lognormal de desvio s, a variancia dos gols e
# lambda + lambda^2 * (e^(s^2) - 1). Deu s = 0,23 (0,15 a 0,29 por ano).
ERRO_DOS_GOLS_ESPERADOS = 0.23

# Anos de histórico no ajuste. Seleção muda pouco a regra do jogo; o que
# muda é o Elo, e ele já entra jogo a jogo.
MEIA_VIDA_EM_ANOS = 8.0


class ModeloDeSelecoes:
    """Os quatro parâmetros, ajustados num conjunto de jogos."""

    def __init__(self):
        self.parametros: tuple[float, ...] | None = None

    @property
    def ajustado(self):
        return self.parametros is not None

    @staticmethod
    def _colunas(jogos):
        diferenca = np.array(
            [(j["elo_casa"] - j["elo_fora"]) / 400 for j in jogos], dtype=float
        )
        mando = np.array(
            [{"casa": 1.0, "fora": -1.0}.get(j["local"], 0.0) for j in jogos]
        )
        amistoso = np.array([float(j["torneio"] == AMISTOSO) for j in jogos])
        return diferenca, mando, amistoso

    def ajustar(self, jogos, hoje=None):
        """
        `jogos`: dicts como fonte_eloratings.resultados devolve. Os mais
        antigos pesam menos (meia-vida de oito anos). False se não houver
        jogo suficiente.
        """
        if len(jogos) < 200:
            return False
        hoje = hoje or max(j["data"] for j in jogos)
        diferenca, mando, amistoso = self._colunas(jogos)
        gc = np.array([j["gols_casa"] for j in jogos], dtype=float)
        gf = np.array([j["gols_fora"] for j in jogos], dtype=float)
        anos = np.array([(hoje - j["data"]).days / 365.25 for j in jogos])
        pesos = 0.5 ** (np.clip(anos, 0, None) / MEIA_VIDA_EM_ANOS)

        def perda(p):
            a, b, h, f = p
            base = a + f * amistoso
            lc = np.exp(base + b * diferenca + h * mando)
            lf = np.exp(base - b * diferenca - h * mando)
            return -np.sum(pesos * (gc * np.log(lc) - lc + gf * np.log(lf) - lf))

        resultado = minimize(perda, np.array([0.2, 0.5, 0.2, 0.0]), method="L-BFGS-B")
        if not np.all(np.isfinite(resultado.x)):
            return False
        self.parametros = tuple(float(x) for x in resultado.x)
        return True

    def _ajustados(self):
        if self.parametros is None:
            raise RuntimeError("modelo de seleções usado antes de ajustar()")
        return self.parametros

    def lambdas(self, elo_casa, elo_fora, local="casa", amistoso=False):
        """Os gols esperados de cada lado, dado o Elo de antes do jogo."""
        a, b, h, f = self._ajustados()
        diferenca = (elo_casa - elo_fora) / 400
        mando = {"casa": 1.0, "fora": -1.0}.get(local, 0.0)
        base = a + (f if amistoso else 0.0)
        return (
            math.exp(base + b * diferenca + h * mando),
            math.exp(base - b * diferenca - h * mando),
        )

    def descrever(self):
        """Os parâmetros em palavras, para o log e o README."""
        a, b, h, f = self._ajustados()
        return (
            f"base {math.exp(a):.2f} gols; 400 pontos de Elo multiplicam os "
            f"gols por {math.exp(b):.2f}; jogar em casa por {math.exp(h):.2f}; "
            f"amistoso por {math.exp(f):.2f}"
        )


# --------------------------------------------------------------------------
# Do jogo marcado (nome do FotMob) para os gols esperados
# --------------------------------------------------------------------------

# Nomes que o casamento automatico erra ou nao acha. "Korea Republic" cairia
# em "Korea" - a Coreia de antes da divisao, que nao joga desde 1948.
APELIDOS = {
    "USA": "United States",
    "United States of America": "United States",
    "Korea Republic": "South Korea",
    "Korea DPR": "North Korea",
    "Côte d'Ivoire": "Ivory Coast",
    "Cote d'Ivoire": "Ivory Coast",
    "Timor-Leste": "East Timor",
    "IR Iran": "Iran",
    "China PR": "China",
    "Türkiye": "Turkey",
    "Turkiye": "Turkey",
}


def codigos_por_nome(nomes, elo_atual):
    """
    Nome em ingles -> codigo do eloratings, so das selecoes que existem
    hoje (as que tem Elo no ranking atual). Sem esse filtro, nome parecido
    casaria com selecao extinta: Checoslovaquia, Iugoslavia, Coreia.
    """
    return {
        nome: codigo
        for codigo, nome in nomes.items()
        if codigo in elo_atual and nome
    }


def codigo_da_selecao(nome, por_nome):
    """O codigo do eloratings para um nome do FotMob, ou None."""
    from nucleo.nomes_de_times import casar, montar_indice

    nome = APELIDOS.get(nome, nome)
    if nome in por_nome:
        return por_nome[nome]
    achado = casar(nome, montar_indice(por_nome))
    return por_nome.get(achado) if achado else None


# Fase final de Copa e Eurocopa: campo neutro, menos para quem sedia. Os
# codigos sao os da football-data.org (config/ligas_football_data.txt).
TORNEIOS_EM_CAMPO_NEUTRO = frozenset({"WC", "EC"})
ANFITRIOES = {
    ("WC", 2026): {"United States", "USA", "Canada", "Mexico"},
    ("EC", 2024): {"Germany"},
    ("EC", 2028): {"England", "Scotland", "Wales", "Republic of Ireland",
                   "Ireland", "Northern Ireland"},
    ("WC", 2030): {"Spain", "Portugal", "Morocco"},
}


def local_pelo_estadio(partida, por_nome):
    """
    "casa", "fora" ou "neutro" pelo pais do estadio (quando a coleta o
    trouxe, em `pais_do_estadio`), ou None se nao der para saber.
    """
    pais = partida.get("pais_do_estadio")
    if not pais:
        return None
    onde = codigo_da_selecao(pais, por_nome)
    if not onde:
        return None
    casa = codigo_da_selecao(partida["homeTeam"]["name"], por_nome)
    fora = codigo_da_selecao(partida["awayTeam"]["name"], por_nome)
    if onde == casa:
        return "casa"
    if onde == fora:
        return "fora"
    return "neutro"


def local_do_jogo(partida, por_nome=None):
    """
    "casa", "fora" ou "neutro". O pais do estadio decide, quando se sabe
    (local_pelo_estadio). Sem ele: Copa e Eurocopa em campo neutro, menos o
    anfitriao; o resto, na casa do mandante.
    """
    pelo_estadio = local_pelo_estadio(partida, por_nome or {})
    if pelo_estadio:
        return pelo_estadio
    codigo = (partida.get("competition") or {}).get("code")
    if codigo not in TORNEIOS_EM_CAMPO_NEUTRO:
        return "casa"
    inicio = ((partida.get("season") or {}).get("startDate") or "")[:4]
    sedes = ANFITRIOES.get((codigo, int(inicio)), set()) if inicio.isdigit() else set()
    if partida["homeTeam"]["name"] in sedes:
        return "casa"
    if partida["awayTeam"]["name"] in sedes:
        return "fora"
    return "neutro"


def gols_esperados_dos_jogos(partidas, modelo, elo_atual, por_nome, amistosos):
    """
    fixture_id -> o que montar_previsoes espera em `lambdas_externos`,
    para cada jogo de selecao cujas duas selecoes tem Elo. Os outros ficam
    de fora (e caem em "ignorados" do jeito de sempre).

    Onde foi jogado vem de local_do_jogo: pelo pais do estadio quando se
    sabe; senao, na casa do mandante, menos Copa e Eurocopa (campo neutro,
    com os anfitrioes em casa).
    """
    saida = {}
    for partida in partidas:
        casa = codigo_da_selecao(partida["homeTeam"]["name"], por_nome)
        fora = codigo_da_selecao(partida["awayTeam"]["name"], por_nome)
        if not casa or not fora:
            continue
        amistoso = (partida.get("competition") or {}).get("code") in amistosos
        local = local_do_jogo(partida, por_nome)
        lambdas = modelo.lambdas(elo_atual[casa], elo_atual[fora], local, amistoso)
        saida[partida["id"]] = {
            "lambdas": lambdas,
            # O "normal" de um jogo destes: duas selecoes de mesmo Elo.
            "base": modelo.lambdas(1500, 1500, local, amistoso),
            "erro": (ERRO_DOS_GOLS_ESPERADOS, ERRO_DOS_GOLS_ESPERADOS),
            "texto": (
                f"gols esperados pelo Elo das seleções "
                f"({elo_atual[casa]} x {elo_atual[fora]}, eloratings.net)"
                + {"neutro": ", em campo neutro",
                   "fora": ", com o visitante jogando em casa"}.get(local, "")
            ),
        }
    return saida
