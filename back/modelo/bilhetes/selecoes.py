"""
Cada selecao de um bilhete: o mercado (uma condicao ou varias do mesmo
jogo, "home_win+over_2_5"), a frase na tela e a chance - junta, pela
tabela de placares e pelos fatores de correlacao medidos.
"""

import json
import math
from pathlib import Path

from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS, ROTULOS_DOS_EXTRAS
from modelo.gols.conferencia import VERIFICADORES
from modelo.gols.do_placar import ROTULOS_DO_PLACAR
from modelo.gols.entradas import ENTRADAS
from modelo.gols.tempos import chance_com_os_dois_tempos
from nucleo import poisson


# Quanto cada par gol x cartao/escanteio anda junto, medido nas planilhas
# (ferramentas/medir_correlacoes.py): 1,2 = saem juntos 20% mais do que a
# multiplicacao diz. Sem o arquivo, tudo vale 1 (independentes).
def _ler_fatores():
    arquivo = Path(__file__).resolve().parents[1] / "correlacoes.json"
    try:
        return json.loads(arquivo.read_text(encoding="utf-8"))["fatores"]
    except (OSError, ValueError, KeyError):
        return {}


FATORES = _ler_fatores()


def fator_do_par(a, b):
    return FATORES.get(f"{a}|{b}") or FATORES.get(f"{b}|{a}") or 1.0


FRASES = (
    {chave: frase for _, frase, chave in ENTRADAS}
    | ROTULOS_DO_PLACAR | ROTULOS_DOS_EXTRAS
    # Nos bilhetes, dizer qual time nao marca (e nao "um dos dois").
    | {"home_clean_sheet": "{fora} não marca", "away_clean_sheet": "{casa} não marca"}
)

# Varias condicoes do mesmo jogo numa selecao so ("criar aposta"): as chaves
# juntas por "+", como "home_win+over_2_5". Ela bate quando todas batem.
SEPARADOR = "+"


def partes(chave):
    return chave.split(SEPARADOR)


def rotulo(jogo, chave):
    return FRASES.get(chave, chave).format(
        casa=jogo.get("home_short") or jogo["home"],
        fora=jogo.get("away_short") or jogo["away"],
    )


def _chance_dos_gols(jogo, condicoes):
    """A chance de todas as condicoes de gol baterem no mesmo jogo."""
    # A condicao de um tempo nao se decide pelo placar final (devolve None).
    if any(bate(0, 0, None, None) is None for bate in condicoes):
        return chance_com_os_dois_tempos(jogo, condicoes)
    matriz = poisson.matriz_de_placares(jogo["lambda_home"], jogo["lambda_away"])
    return sum(
        celula
        for gc, linha in enumerate(matriz)
        for gf, celula in enumerate(linha)
        if all(bate(gc, gf, None, None) for bate in condicoes)
    )


def chance_conjunta(jogo, chaves):
    """
    A chance de todas as condicoes baterem juntas. As de gols somam as
    celulas da tabela de placares (com os do intervalo, se ha mercado de um
    tempo) - e nao multiplicam, porque no mesmo jogo
    andam juntas (mais de 2.5 e ambas marcam, por exemplo). As de cartao e
    escanteio multiplicam, corrigidas pelo fator medido de como andam juntas
    com o resto (FATORES): de cada uma, o fator mais forte com as de gol, e
    o de cada par entre elas. Continua uma aproximacao (pares, nao o
    conjunto), marcada na selecao (`aproximada`).
    """
    de_gol = [c for c in chaves if c not in MERCADOS_DOS_EXTRAS]
    de_cartao = [c for c in chaves if c in MERCADOS_DOS_EXTRAS]
    if any(not isinstance(jogo.get(c), float) for c in de_cartao):
        return 0.0
    chance = math.prod(jogo[c] for c in de_cartao)
    for i, extra in enumerate(de_cartao):
        if de_gol:
            chance *= max((fator_do_par(g, extra) for g in de_gol),
                          key=lambda f: abs(math.log(f)))
        for outro in de_cartao[i + 1:]:
            chance *= fator_do_par(extra, outro)
    if de_gol:
        chance *= _chance_dos_gols(jogo, [VERIFICADORES[c] for c in de_gol])
    # Nunca acima da menor das partes: o fator corrige, nao inventa, e a vitoria
    # que vem das odds e um pouco menor que a da tabela de placares.
    return min([chance, *(jogo[c] for c in chaves if isinstance(jogo.get(c), float))])


def selecao_de(jogo, chave):
    """
    Uma selecao de um jogo previsto, com a chance de agora. Chave composta
    ("home_win+over_2_5") vira uma selecao do mesmo jogo, com a chance
    conjunta da tabela de placares e o nome de cada parte.
    """
    selecao = {
        "fixture_id": int(jogo["fixture_id"]),
        "chave": chave,
        "jogo": f"{jogo['home']} x {jogo['away']}",
        "liga": jogo["league"],
        "inicio": jogo["utc_date"],
    }
    if jogo.get("home_crest") or jogo.get("away_crest"):
        selecao["escudos"] = [jogo.get("home_crest") or None,
                              jogo.get("away_crest") or None]
    if SEPARADOR not in chave:
        return {**selecao, "mercado": rotulo(jogo, chave),
                "prob": round(float(jogo[chave]), 4)}
    pedacos = partes(chave)
    de_cartao = [c for c in pedacos if c in MERCADOS_DOS_EXTRAS]
    return {
        **selecao,
        "mercado": " + ".join(rotulo(jogo, c) for c in pedacos),
        "prob": round(chance_conjunta(jogo, pedacos), 4),
        "partes": [{"chave": c, "mercado": rotulo(jogo, c)} for c in pedacos],
        # Cartao ou escanteio junto com outra coisa: chance multiplicada, nao
        # conjunta de verdade.
        "aproximada": bool(de_cartao),
    }
