"""
A leitura do jogo: a confianca (pela amostra) e o que mais chama atencao
frente ao normal do campeonato, com os porques.
"""

from modelo.gols.probabilidades import (
    _num,
    sample_size,
)

# --------------------------------------------------------------------------
# Leitura: a probabilidade sozinha nao diz se o jogo foge do normal
# --------------------------------------------------------------------------

# Um jogo com 55% de over 2.5 e banal numa liga que bate 54% e notavel numa
# que bate 40%. O que informa e a distancia entre os dois, nao o numero solto.
#
# As quatro linhas de gol (0.5, 1.5, 2.5, 3.5, 4.5) formam a escada que
# qualquer casa de apostas usa - e o motivo de over_0_5 e over_4_5 estarem
# aqui e nao so nos verificadores de entrada: sem eles no MERCADOS, as duas
# pontas da escada apareceriam na tela sem "comparado ao normal", que e a
# unica coisa que diz se o numero e chance ou e so o obvio do campeonato.
MERCADOS = [
    ("over_0_5", "Mais de 0.5 gols"),
    ("over_1_5", "Mais de 1.5 gols"),
    ("over_2_5", "Mais de 2.5 gols"),
    ("over_3_5", "Mais de 3.5 gols"),
    ("over_4_5", "Mais de 4.5 gols"),
    ("btts", "Ambas equipes marcam"),
    ("home_scores", "{casa} marca"),
    ("away_scores", "{fora} marca"),
]

# Diferenca, em pontos percentuais, a partir da qual o jogo deixa de ser
# rotina. Abaixo disso o modelo esta so repetindo a media da liga.
LEITURA_FORTE = 0.07


def confidence(home_games, away_games, matches_na_liga):
    """Quanta amostra sustenta o numero. Dois jogos nao sao uma tendencia."""
    jogos = min(home_games or 0, away_games or 0)
    texto = f"baseado em {jogos:.0f} jogos parecidos com este"

    if jogos >= 10 and matches_na_liga >= 80:
        return "alta", texto
    if jogos >= 6:
        return "media", texto
    return "baixa", f"{texto} — é pouco para confiar"


def _drivers(home, away, base_home, base_away, home_nome, away_nome):
    """
    Frases curtas dizendo de onde vem o numero, com o dado na mao.

    Entra na lista so o que destoa da liga em pelo menos 25% para cima ou
    para baixo. Dizer que um time marca exatamente a media nao ajuda ninguem
    a decidir nada.
    """
    candidatos = [
        (home, "home_gf_per_game", base_home, home_nome, "marca", "em casa"),
        (home, "home_ga_per_game", base_away, home_nome, "sofre", "em casa"),
        (away, "away_gf_per_game", base_away, away_nome, "marca", "fora"),
        (away, "away_ga_per_game", base_home, away_nome, "sofre", "fora"),
    ]

    frases = []
    for time, coluna, referencia, nome, verbo, mando in candidatos:
        valor = _num(time.get(coluna))
        if valor is None or not referencia:
            continue

        razao = valor / referencia
        if razao >= 1.25:
            comparacao = f"{(razao - 1) * 100:.0f}% acima da liga"
        elif razao <= 0.75:
            comparacao = f"{(1 - razao) * 100:.0f}% abaixo da liga"
        else:
            continue

        # Com virgula, como o resto da tela (1,8 e nao 1.8).
        por_jogo = f"{valor:.1f}".replace(".", ",")
        frases.append((
            abs(razao - 1),
            f"{nome} {verbo} {por_jogo} por jogo {mando} - {comparacao}",
        ))

    frases.sort(reverse=True)
    return [texto for _, texto in frases[:3]]


def assess(probs, base, home, away, bases_liga, home_nome, away_nome):
    """Transforma as probabilidades em leitura: o que dizer sobre o jogo."""
    base_home, base_away = bases_liga

    deltas = {
        chave: probs[chave] - base.get(chave, probs[chave])
        for chave, _ in MERCADOS
    }

    # O mercado que mais foge do padrao da liga e o unico que vale destacar.
    chave, rotulo = max(MERCADOS, key=lambda m: abs(deltas[m[0]]))
    delta = deltas[chave]

    delta_gols = deltas["over_2_5"]
    if delta_gols >= LEITURA_FORTE:
        tag, tag_label = "gols", "Jogo com cara de muitos gols"
    elif delta_gols <= -LEITURA_FORTE:
        tag, tag_label = "poucos", "Jogo com cara de poucos gols"
    else:
        tag, tag_label = "neutro", "Jogo dentro do normal do campeonato"

    nivel, nivel_texto = confidence(
        sample_size(home, "home"),
        sample_size(away, "away"),
        base.get("matches", 0),
    )

    return {
        "base": {chave: base.get(chave) for chave, _ in MERCADOS},
        # A liga inteira, para a tela de entradas cruzar qualquer planilhas_publicas.
        "base_completa": {k: v for k, v in base.items() if k != "matches"},
        "deltas": deltas,
        # Quantos gols o campeonato costuma ter por jogo: a referencia do
        # "gols esperados" no card.
        "gols_normais": base_home + base_away,
        "tag": tag,
        "tag_label": tag_label,
        "confidence": nivel,
        "confidence_text": nivel_texto,
        "highlight": {
            "market": rotulo.format(casa=home_nome, fora=away_nome),
            "chave": chave,
            "prob": probs[chave],
            "delta": delta,
            "base": base.get(chave),
        },
        "why": _drivers(home, away, base_home, base_away, home_nome, away_nome),
    }
