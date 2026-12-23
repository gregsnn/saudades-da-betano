"""
O placar dos bilhetes conferidos: o total, por selo (forma e nivel), por
estrategia (o rodizio) e por familia de mercado, cada um com o veredito.
"""

import math

from modelo.bilhetes.guardados import MONTADOS_A_MAO
from modelo.bilhetes.niveis import NIVEIS, tag_de
from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS
from modelo.gols.conferencia import VERIFICADORES


def _placar(conferidos):
    fechados = [b for b in conferidos if b["pontos"] is not None]
    # Variancia do retorno de um bilhete de valor v e chance p: v^2 (1-p)/p.
    variancia = sum(
        b["valor"] ** 2 * (1 - b["chance"]) / b["chance"] for b in fechados
    )
    return {
        "bilhetes": len(conferidos),
        "conferidos": len(fechados),
        "bateram": sum(b["situacao"] == "bateu" for b in fechados),
        "bateram_esperado": sum(b["chance"] for b in fechados),
        "pontos": sum(b["pontos"] for b in fechados),
        # Com as chances certas, cada bilhete devolve o proprio valor.
        "pontos_esperados": sum(b["valor"] for b in fechados),
        "desvio": math.sqrt(variancia),
        # O mesmo em dinheiro da banca (a aposta de cada bilhete, marcada por
        # aplicar_banca): o que a tela mostra. Os pontos (10 por bilhete)
        # ficam para os vereditos, que nao mudam de escala com a banca.
        "apostado": sum(b.get("aposta") or 0.0 for b in fechados),
        "voltou": sum((b.get("aposta") or 0.0) / b["chance"]
                      for b in fechados if b["situacao"] == "bateu" and b["chance"]),
        "desvio_apostado": math.sqrt(sum(
            (b.get("aposta") or 0.0) ** 2 * (1 - b["chance"]) / b["chance"]
            for b in fechados)),
    }


def resumo(conferidos):
    """
    O placar geral (retorno contra o total colocado, com o desvio que a
    sorte explica), as selecoes e o porque de cada falha.
    """
    selecoes = [
        s for b in conferidos for s in b["selecoes"]
        if s["situacao"] in ("bateu", "nao_bateu")
    ]
    falhas = [s for s in selecoes if s["situacao"] == "nao_bateu"]
    return {
        **_placar(conferidos),
        "selecoes": len(selecoes),
        "selecoes_bateram": sum(s["situacao"] == "bateu" for s in selecoes),
        "selecoes_esperado": sum(s["prob"] for s in selecoes),
        "falhas": {
            tipo: sum(s.get("motivo_tipo") == tipo for s in falhas)
            for tipo in ("azar", "leitura", "indefinido", "sem_xg")
        },
        "faixas": _faixas_das_selecoes(selecoes),
    }


def _faixas_das_selecoes(selecoes):
    """
    As selecoes conferidas por faixa de chance (de 10 em 10 pontos): o que
    o sistema disse contra o que bateu. E o placar de "errar so o
    esperado": das de 70%, umas 70% batem; das de 10%, uma em dez.
    """
    por_faixa: dict = {}
    for s in selecoes:
        faixa = min(int(s["prob"] * 10), 9)
        por_faixa.setdefault(faixa, []).append(s)
    return [
        {
            "faixa": f"{faixa * 10}% a {faixa * 10 + 10}%",
            "selecoes": len(grupo),
            "previsto": sum(s["prob"] for s in grupo) / len(grupo),
            "bateu": sum(s["situacao"] == "bateu" for s in grupo) / len(grupo),
        }
        for faixa, grupo in sorted(por_faixa.items())
    ]


# --------------------------------------------------------------------------
# Aprender: onde as chances se sustentam e onde nao
# --------------------------------------------------------------------------
#
# Antes de MINIMO_PARA_JULGAR conferencias, nada e julgado: e rodizio puro.
# Depois, o veredito so sai quando a diferenca passa de dois desvios - o
# que a sorte explica fica "dentro do esperado". Mexer no que se aposta por
# causa de dois dias ruins e o vicio que isto existe para evitar.

MINIMO_PARA_JULGAR = 30


def _veredito(conferidos, diferenca, desvio):
    if conferidos < MINIMO_PARA_JULGAR:
        return "aprendendo"
    if desvio and abs(diferenca) > 2 * desvio:
        return "acima" if diferenca > 0 else "abaixo"
    return "dentro do esperado"


def _veredito_pela_contagem(placar, fechados):
    """
    O veredito do selo pela contagem de bilhetes que bateram, nao pelos
    pontos: o retorno de um bilhete de 5% tem cauda tao pesada que o desvio
    dos pontos engole o desvio da contagem (multipla zebra: 5 de 49 contra
    10,2 esperados e "dentro do esperado" pelos pontos).
    """
    variancia = sum(b["chance"] * (1 - b["chance"]) for b in fechados)
    return _veredito(placar["conferidos"],
                     placar["bateram"] - placar["bateram_esperado"],
                     math.sqrt(variancia))


def por_tag(conferidos):
    """
    O placar da tela, por selo (forma e nivel) em vez de nome: cada linha e
    um nivel de risco com a mesma chance - o que se mede -, as estrategias
    bingo somam juntas e cada linha chega aos 30 do veredito antes. O
    rodizio segue por estrategia (por_estrategia).
    """
    grupos: dict = {}
    for b in conferidos:
        grupos.setdefault(tag_de(b), []).append(b)
    ordem = {f"{forma} · {nivel}": (i, j)
             for i, forma in enumerate(("simples", "múltipla", "ao vivo"))
             for j, (_, nivel) in enumerate(NIVEIS)}
    saida = []
    for tag in sorted(grupos, key=lambda t: ordem.get(t, (9, 9))):
        placar = _placar(grupos[tag])
        placar["veredito"] = _veredito_pela_contagem(
            placar, [b for b in grupos[tag] if b["pontos"] is not None])
        saida.append({"estrategia": tag, **placar})
    return saida


# O primeiro dia com os chutes pelo nivel recente, a previsao pelas odds das
# casas e os bilhetes curtos (23/12/2026). Os bilhetes de antes sairam de outro
# calculo: somados aos novos, esconderiam se a mudanca funcionou.
DIA_DA_MUDANCA = "2026-12-24"


def por_fase(conferidos):
    """
    O placar separado pela ultima mudanca do calculo, a fase de agora
    primeiro: o prometido contra o que aconteceu, o veredito e os selos.
    """
    dia = "/".join(reversed(DIA_DA_MUDANCA.split("-")))
    saida = []
    for titulo, da_fase in (
        (f"Desde {dia}, com o cálculo novo", lambda b: b["dia"] >= DIA_DA_MUDANCA),
        (f"Antes de {dia}", lambda b: b["dia"] < DIA_DA_MUDANCA),
    ):
        grupo = [b for b in conferidos if da_fase(b)]
        placar = _placar(grupo)
        saida.append({
            "titulo": titulo, **placar,
            "veredito": _veredito_pela_contagem(
                placar, [b for b in grupo if b["pontos"] is not None]),
            "estrategias": por_tag(grupo),
        })
    return saida


def por_estrategia(conferidos):
    """
    O placar de cada estrategia, com o veredito: o retorno contra o total
    colocado, julgado so depois de MINIMO_PARA_JULGAR bilhetes e so fora de
    dois desvios. E o que ordena o rodizio (bilhetes_automaticos.multiplas._em_rodizio).
    """
    def nome(b):
        return b["estrategia"] or MONTADOS_A_MAO

    grupos = {n: [b for b in conferidos if nome(b) == n]
              for n in sorted({nome(b) for b in conferidos})}
    saida = []
    for n, lista in grupos.items():
        placar = _placar(lista)
        placar["veredito"] = _veredito(
            placar["conferidos"], placar["pontos"] - placar["pontos_esperados"],
            placar["desvio"],
        )
        saida.append({"estrategia": n, **placar})
    return saida


# A familia de cada mercado, para a calibracao por familia.
_MARGEM = {"home_win_by_2", "away_win_by_2", "home_win_by_1", "away_win_by_1",
           "home_not_lose_by_2", "away_not_lose_by_2", "decided_by_1",
           "total_2_or_3", "draw_with_goals"}
_DO_TIME = {"home_over_1_5", "away_over_1_5", "home_over_2_5", "away_over_2_5",
            "home_under_1_5", "away_under_1_5"}
_RESULTADO = {"home_win", "draw", "away_win", "home_or_draw", "draw_or_away",
              "no_draw"}


_FAMILIAS_DOS_EXTRAS = {
    "cartoes": "Cartões", "escanteios": "Escanteios", "chutes": "Chutes",
    "chutes_no_gol": "Chutes no gol", "faltas": "Faltas", "defesas": "Defesas",
}


# As familias dos mercados do app (modelo/mercados_do_app.py): as que a tela mostra.
FAMILIAS_DO_APP = {"Gols", "Resultado", "Primeiro e segundo tempo"}


def familia_de(chave):
    extra = MERCADOS_DOS_EXTRAS.get(chave)
    if extra:
        return _FAMILIAS_DOS_EXTRAS[extra[0]]
    if chave.startswith(("ht_", "sh_")) or chave == "gol_nos_dois_tempos":
        return "Primeiro e segundo tempo"
    if chave in _MARGEM:
        return "Margem e handicap"
    if chave in _DO_TIME:
        return "Gols de cada time"
    if chave in _RESULTADO:
        return "Resultado"
    if chave in VERIFICADORES and " " not in chave:
        return "Gols"
    return "Combinadas"


def variancia_do_jogo(sobra, variancia_esperada):
    """
    O quanto os mercados de uma familia num jogo podem fugir do previsto: o
    que sobrou ao quadrado, mas nunca menos que a variacao esperada pelas
    chances. Desde 02/10/2026: vitoria, empate e derrota (e as duplas
    chances) somam o mesmo que aconteceu em todo jogo, a sobra e zero, e um
    resto de arredondamento virava "acima" (Resultado: 50% e 50%).
    """
    return max(sobra * sobra, variancia_esperada)


def calibracao_por_familia(lido):
    """
    Cada familia de mercado, com todos os mercados conferidos do banco (nao
    so os dos bilhetes): quantos, a chance media prevista, quanto aconteceu
    e o veredito - o que diz onde o modelo erra, familia por familia.
    `lido`: banco.conferidos_e_familias_antigas.
    """
    if lido is None:
        return []
    linhas, antigas = lido
    por_familia: dict = {}
    for fixture_id, chave, prob, bateu in linhas:
        por_familia.setdefault(familia_de(chave), []).append((fixture_id, prob, bateu))
    saida = []
    for familia in sorted((set(por_familia) | set(antigas)) & FAMILIAS_DO_APP):
        trios = por_familia.get(familia, [])
        velho_n, velho_p, velho_y, velho_q = antigas.get(familia, (0, 0.0, 0.0, 0.0))
        n = len(trios) + velho_n
        previsto = (sum(p for _, p, _ in trios) + velho_p) / n
        aconteceu = (sum(b for _, _, b in trios) + velho_y) / n
        # O desvio somado jogo a jogo: os mercados do mesmo jogo andam juntos
        # (mais de 1.5 e mais de 2.5 batem juntos), e trata-los como
        # independentes acusaria erro onde e so sorte.
        por_jogo: dict = {}
        for fixture_id, p, b in trios:
            sobra, variancia = por_jogo.get(fixture_id, (0.0, 0.0))
            por_jogo[fixture_id] = (sobra + b - p, variancia + p * (1 - p))
        desvio = math.sqrt(sum(variancia_do_jogo(*s) for s in por_jogo.values())
                           + velho_q) / n
        saida.append({
            "familia": familia, "mercados": n, "previsto": previsto,
            "aconteceu": aconteceu,
            "veredito": _veredito(n, aconteceu - previsto, desvio),
        })
    return saida
