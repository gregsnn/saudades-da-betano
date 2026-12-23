"""
A calibracao remedida sozinha, com as previsoes que o painel ja fez.

Os k de CALIBRACAO (modelo_de_gols) foram medidos uma vez, no backtest. Com
o tempo, o futebol muda e o modelo tambem - e um mercado pode passar a errar
sempre para o mesmo lado sem ninguem notar. Este modulo pergunta, mercado a
mercado, nas previsoes ja conferidas da versao atual:

    quando o modelo diz 70%, acontece 70%?

A medida e a inclinacao de uma regressao logistica do que aconteceu sobre a
chance prevista (em logit): 1,00 e calibrado; abaixo de 1, o modelo esta
confiante demais (70% vira 62% na pratica); acima, timido demais.

A inclinacao nao ve o erro de nivel: dizer sempre 50% onde acontece 54% da
inclinacao 1 (ate 23/12/2026 o "mais de 2.5" saia daqui "calibrado" com
49,7% x 54,4% em 3.015 jogos). Por isso o nivel e medido a parte: a media
prevista contra a frequencia.

Ajusta sozinho so com evidencia forte - as tres condicoes juntas:

  * 500 previsoes conferidas ou mais, da versao atual (depois de um ajuste,
    a contagem recomeca: a medicao tem que ser da calibracao que esta
    valendo, nao da anterior)
  * o intervalo de 95% da inclinacao exclui 1
  * a inclinacao se afasta de 1 em pelo menos 0,10

O nivel pede a mesma amostra, um intervalo de 99% (a medicao se repete a cada
hora: com 95%, a sorte acabaria passando) e 2 pontos ou mais de diferenca. Um
conserto de cada vez: o da inclinacao mexe na media, entao o nivel espera a
medicao seguinte.

O ajuste multiplica o k do mercado pela inclinacao. E uma aproximacao - a
inclinacao e medida em logit e o k age na escala de probabilidade - que vale
bem perto do centro, onde esta a maior parte das previsoes, e por isso o k
novo fica preso entre 0,20 e 1,20. O de nivel soma um deslocamento ao logit
da chance (e o tira do mercado contrario), somado ao que ja havia e preso em
0,30 - uns 7 pontos no meio da escala.

O 1X2 nunca e ajustado sozinho, so avisado: os tres resultados precisam
somar 100%, e calibrar um deles separado ja quebrou isso uma vez (o empate
calibrado sozinho dava 102%).
"""

import math

from modelo.gols.calibracao import deslocar

PREVISOES_MINIMAS = 500
AFASTAMENTO_MINIMO = 0.10
K_MINIMO, K_MAXIMO = 0.20, 1.20
DIFERENCA_MINIMA_DO_NIVEL = 0.02
DESVIOS_DO_NIVEL = 2.58
DESLOCAMENTO_MAXIMO = 0.30
EPS = 1e-6

# (coluna do banco, rotulo, se aconteceu, chaves de CALIBRACAO que o ajuste
# move juntas). Um mercado e o seu contrario andam juntos: se o "mais de
# 2.5" esta confiante demais, o "menos de 2.5" tambem esta. "Nao leva gol"
# herda o k de "o adversario marca", como ja e em CALIBRACAO. A primeira chave e
# o mercado; a segunda, o contrario dele.
MERCADOS = [
    ("p_over_1_5", "Mais de 1.5 gols", lambda c, f: c + f >= 2,
     ("over_1_5", "under_1_5")),
    ("p_over_2_5", "Mais de 2.5 gols", lambda c, f: c + f >= 3,
     ("over_2_5", "under_2_5")),
    ("p_over_3_5", "Mais de 3.5 gols", lambda c, f: c + f >= 4,
     ("over_3_5", "under_3_5")),
    ("p_btts", "Ambas marcam", lambda c, f: c >= 1 and f >= 1,
     ("btts", "btts_nao")),
    ("p_casa_marca", "O mandante marca", lambda c, _f: c >= 1,
     ("home_scores", "away_clean_sheet")),
    ("p_fora_marca", "O visitante marca", lambda _c, f: f >= 1,
     ("away_scores", "home_clean_sheet")),
    # So aviso, nunca ajuste: ver o comentario do modulo.
    ("p_casa", "Vitória do mandante", lambda c, f: c > f, ()),
    ("p_empate", "Empate", lambda c, f: c == f, ()),
    ("p_fora", "Vitória do visitante", lambda c, f: c < f, ()),
]


def _logit(p):
    p = min(max(p, EPS), 1 - EPS)
    return math.log(p / (1 - p))


def regressao_logistica(pares, iteracoes=50):
    """
    Intercepto e inclinacao de y ~ sigmoide(a + b * logit(p)), com o erro
    padrao da inclinacao. Newton-Raphson em duas variaveis - pequeno demais
    para justificar uma biblioteca.

    Devolve None se nao convergir (amostra so com acertos, por exemplo).
    """
    xs = [_logit(p) for p, _ in pares]
    ys = [y for _, y in pares]
    a, b = 0.0, 1.0
    for _ in range(iteracoes):
        g_a = g_b = h_aa = h_ab = h_bb = 0.0
        for x, y in zip(xs, ys, strict=True):
            z = max(min(a + b * x, 35), -35)
            q = 1 / (1 + math.exp(-z))
            erro = y - q
            peso = q * (1 - q)
            g_a += erro
            g_b += erro * x
            h_aa += peso
            h_ab += peso * x
            h_bb += peso * x * x
        det = h_aa * h_bb - h_ab * h_ab
        if det <= 1e-12:
            return None
        passo_a = (h_bb * g_a - h_ab * g_b) / det
        passo_b = (h_aa * g_b - h_ab * g_a) / det
        a += passo_a
        b += passo_b
        if abs(passo_a) < 1e-9 and abs(passo_b) < 1e-9:
            break
    if not (math.isfinite(a) and math.isfinite(b)):
        return None
    return a, b, math.sqrt(h_aa / det)


def erro_de_nivel(pares):
    """
    Quanto somar ao logit das chances para a media prevista bater com a
    frequencia, ou 0.0 quando a diferenca cabe na sorte ou e pequena.
    """
    n = len(pares)
    diferenca = sum(y - p for p, y in pares) / n
    erro = math.sqrt(sum(p * (1 - p) for p, _ in pares)) / n
    if (abs(diferenca) < DIFERENCA_MINIMA_DO_NIVEL
            or abs(diferenca) <= DESVIOS_DO_NIVEL * erro):
        return 0.0
    # A media cresce com o deslocamento: a bissecao acha o ponto.
    baixo, alto = -DESLOCAMENTO_MAXIMO, DESLOCAMENTO_MAXIMO
    alvo = sum(y for _, y in pares) / n
    for _ in range(30):
        meio = (baixo + alto) / 2
        if sum(deslocar(p, meio) for p, _ in pares) / n < alvo:
            baixo = meio
        else:
            alto = meio
    return (baixo + alto) / 2


def medir(previsoes_conferidas, versao):
    """
    Uma linha por mercado: amostra, media prevista, frequencia real,
    inclinacao com intervalo, e o que fazer com isso.
    """
    da_versao = [
        p for p in previsoes_conferidas
        if p.get("versao") == versao
        and p.get("gols_casa") is not None and p.get("gols_fora") is not None
    ]
    saida = []
    for coluna, rotulo, aconteceu, chaves in MERCADOS:
        pares = [
            (p[coluna], 1.0 if aconteceu(p["gols_casa"], p["gols_fora"]) else 0.0)
            for p in da_versao if p.get(coluna) is not None
        ]
        linha = {
            "mercado": rotulo, "coluna": coluna, "chaves": list(chaves),
            "jogos": len(pares), "minimo": PREVISOES_MINIMAS,
            "previsto": sum(p for p, _ in pares) / len(pares) if pares else None,
            "aconteceu": sum(y for _, y in pares) / len(pares) if pares else None,
            "inclinacao": None, "intervalo": None, "ajustar": False,
            "deslocamento": 0.0,
        }
        if len(pares) < PREVISOES_MINIMAS:
            linha["veredito"] = f"aguardando amostra ({len(pares)}/{PREVISOES_MINIMAS})"
            saida.append(linha)
            continue

        ajuste = regressao_logistica(pares)
        if ajuste is None:
            linha["veredito"] = "não deu para medir"
            saida.append(linha)
            continue
        _, inclinacao, erro = ajuste
        baixo, alto = inclinacao - 1.96 * erro, inclinacao + 1.96 * erro
        linha["inclinacao"] = inclinacao
        linha["intervalo"] = [baixo, alto]

        fora_do_intervalo = not (baixo <= 1 <= alto)
        longe = abs(inclinacao - 1) >= AFASTAMENTO_MINIMO
        if fora_do_intervalo and longe:
            linha["veredito"] = ("confiante demais" if inclinacao < 1
                                 else "tímido demais")
            linha["ajustar"] = bool(chaves)
        elif deslocamento := erro_de_nivel(pares):
            linha["veredito"] = ("promete de menos" if deslocamento > 0
                                 else "promete demais")
            linha["deslocamento"] = deslocamento if chaves else 0.0
        else:
            linha["veredito"] = "calibrado"
        saida.append(linha)
    return saida


# --------------------------------------------------------------------------
# O ajuste que vale: um arquivo ao lado do banco, lido a cada execucao
# --------------------------------------------------------------------------


def aplicar_medicao(medicao, ajuste_atual, calibracao_base, hoje):
    """
    O ajuste novo, se alguma linha pediu; senao None (nada muda).

    `calibracao_base`: o CALIBRACAO de modelo_de_gols, para prender o k
    resultante entre K_MINIMO e K_MAXIMO. `hoje`: a data que o ajuste leva.
    """
    fatores = dict(ajuste_atual.get("fatores") or {})
    deslocamentos = dict(ajuste_atual.get("deslocamentos") or {})
    mudou = []
    for linha in medicao:
        if deslocamento := linha["deslocamento"]:
            mercado, contrario = linha["chaves"]
            novo = deslocamentos.get(mercado, 0.0) + deslocamento
            novo = min(max(novo, -DESLOCAMENTO_MAXIMO), DESLOCAMENTO_MAXIMO)
            if novo != deslocamentos.get(mercado):
                deslocamentos[mercado], deslocamentos[contrario] = novo, -novo
                mudou.append(linha["mercado"])
        if not linha["ajustar"]:
            continue
        for chave in linha["chaves"]:
            k_base = calibracao_base.get(chave)
            if k_base is None:
                continue
            k_atual = k_base * fatores.get(chave, 1.0)
            k_novo = min(max(k_atual * linha["inclinacao"], K_MINIMO), K_MAXIMO)
            fatores[chave] = k_novo / k_base
        mudou.append(linha["mercado"])
    if not mudou:
        return None
    return {
        "quando": hoje.isoformat(),
        "fatores": fatores,
        "deslocamentos": deslocamentos,
        "mercados": mudou,
    }


def versao(base, ajuste):
    """
    A etiqueta gravada em cada previsao - a mesma que montar_previsoes
    monta. Com ajuste, leva a data dele: a medicao seguinte so conta
    previsoes feitas com a calibracao nova.
    """
    return f"{base}+recal-{ajuste['quando']}" if ajuste.get("quando") else base
