"""
A revisao da rodada: o modelo errou, ou so deu azar?

Toda previsao com chance erra as vezes - 60% de vitoria do mandante quer
dizer que em 4 de cada 10 jogos assim ele NAO vence. Olhar um placar e dizer
"o modelo errou" nao informa nada. O que informa e comparar o que saiu com o
que o proprio modelo esperava que saisse, contando a variacao natural:

  * gols: o modelo previa X gols na rodada; se o que saiu fica dentro de
    dois desvios da conta (Poisson: desvio = raiz dos gols esperados), a
    rodada foi normal, para mais ou para menos
  * cada mercado (mais de 2.5, ambas marcam, vitoria do mandante...): a
    soma das chances e quantas vezes o modelo esperava que acontecesse; a
    variacao natural e a de uma soma de moedas viciadas (binomial)
  * o 1X2: quao surpreendente foi o resultado de cada jogo (log loss),
    contra o quao surpreendente o modelo esperava que fosse - um modelo que
    diz 40/30/30 espera se surpreender bem mais que um que diz 80/15/5

Um desvio grande numa rodada e sinal para olhar, nao prova - em doze
rodadas, uma deve passar de dois desvios so por sorteio. Erro SISTEMATICO e
o desvio que se repete: a mesma liga, o mesmo lado, ao longo de dezenas de
jogos. So com amostra grande o painel fala em erro do modelo.
"""

import math
from collections import defaultdict
from datetime import date, datetime
from typing import Any

from modelo.resultados_recentes import _agrupar_por_data

# Quantos desvios separam "variacao normal" de "vale olhar".
DESVIOS_PARA_ALERTA = 2.0

# Abaixo disto, o desvio acumulado da liga ainda e sorteio demais para
# chamar de erro do modelo.
JOGOS_MINIMOS_PARA_SISTEMATICO = 30

# Abaixo disto nenhum veredito: o desvio vira ruido de poucos jogos.
JOGOS_MINIMOS_PARA_VEREDITO = 5

# Quantas rodadas por liga a aba mostra.
RODADAS = 3

# Os mercados revisados: (coluna do banco, rotulo, se aconteceu).
MERCADOS = [
    ("p_over_1_5", "Mais de 1.5 gols", lambda c, f: c + f >= 2),
    ("p_over_2_5", "Mais de 2.5 gols", lambda c, f: c + f >= 3),
    ("p_over_3_5", "Mais de 3.5 gols", lambda c, f: c + f >= 4),
    ("p_btts", "Ambas marcam", lambda c, f: c >= 1 and f >= 1),
    ("p_casa", "Vitória do mandante", lambda c, f: c > f),
    ("p_empate", "Empate", lambda c, f: c == f),
    ("p_fora", "Vitória do visitante", lambda c, f: c < f),
]

EPS = 1e-9


def _data(texto):
    if isinstance(texto, date):
        return texto
    return datetime.fromisoformat(str(texto).replace("Z", "+00:00")).date()


def _veredito(z, jogos, sistematico=False):
    """A frase que a tela mostra para um desvio."""
    if z is None:
        return "sem dado"
    # Com menos jogos que isto, a conta do desvio (que supoe muitos jogos
    # somados) ja nao vale: quatro jogos com tres "mais de 2.5" passam de
    # dois desvios facil, e nao dizem nada.
    if jogos < JOGOS_MINIMOS_PARA_VEREDITO:
        return "poucos jogos"
    if abs(z) < DESVIOS_PARA_ALERTA:
        return "dentro do esperado"
    if sistematico and jogos >= JOGOS_MINIMOS_PARA_SISTEMATICO:
        return "erro sistemático"
    return "fora do esperado"


def _desvio(observado, esperado, variancia):
    return (observado - esperado) / math.sqrt(variancia) if variancia > 0 else None


def _resultado_1x2(jogo):
    c, f = jogo["gols_casa"], jogo["gols_fora"]
    return "p_casa" if c > f else "p_empate" if c == f else "p_fora"


def _surpresa(jogo):
    """
    Quao surpreendente foi o resultado (log loss) e quanto o modelo
    esperava se surpreender, com a variancia disso. None sem as tres chances.
    """
    chances = [jogo.get(k) for k in ("p_casa", "p_empate", "p_fora")]
    if any(p is None for p in chances):
        return None
    total = sum(chances)
    chances = [max(p / total, EPS) for p in chances]
    logs = [-math.log(p) for p in chances]
    esperado = sum(p * x for p, x in zip(chances, logs, strict=True))
    quadrado = sum(p * x * x for p, x in zip(chances, logs, strict=True))
    saiu = ("p_casa", "p_empate", "p_fora").index(_resultado_1x2(jogo))
    return logs[saiu], esperado, max(quadrado - esperado ** 2, 0.0)


def resumir(jogos, sistematico=False):
    """
    O resumo de um conjunto de jogos: gols, cada mercado e o 1X2, cada um
    com o esperado, o que saiu e o desvio em unidades de variacao natural.
    """
    n = len(jogos)
    saida: dict[str, Any] = {"jogos": n}

    esperados = [
        (j["lambda_casa"] or 0) + (j["lambda_fora"] or 0)
        for j in jogos if j.get("lambda_casa") is not None
    ]
    if esperados:
        esperado = sum(esperados)
        saiu = sum(
            j["gols_casa"] + j["gols_fora"]
            for j in jogos if j.get("lambda_casa") is not None
        )
        z = _desvio(saiu, esperado, esperado)
        saida["gols"] = {
            "esperado": esperado, "saiu": saiu,
            "por_jogo_esperado": esperado / len(esperados),
            "por_jogo_saiu": saiu / len(esperados),
            "z": z, "veredito": _veredito(z, len(esperados), sistematico),
        }

    mercados = []
    for coluna, rotulo, aconteceu in MERCADOS:
        pares = [
            (j[coluna], 1.0 if aconteceu(j["gols_casa"], j["gols_fora"]) else 0.0)
            for j in jogos if j.get(coluna) is not None
        ]
        if not pares:
            continue
        esperado = sum(p for p, _ in pares)
        saiu = sum(y for _, y in pares)
        z = _desvio(saiu, esperado, sum(p * (1 - p) for p, _ in pares))
        mercados.append({
            "mercado": rotulo, "jogos": len(pares),
            "previsto": esperado / len(pares), "aconteceu": saiu / len(pares),
            "z": z, "veredito": _veredito(z, len(pares), sistematico),
        })
    saida["mercados"] = mercados

    surpresas = [s for s in (_surpresa(j) for j in jogos) if s]
    if surpresas:
        m = len(surpresas)
        real = sum(s[0] for s in surpresas) / m
        esperada = sum(s[1] for s in surpresas) / m
        desvio = math.sqrt(sum(s[2] for s in surpresas)) / m
        z = (real - esperada) / desvio if desvio > 0 else None
        saida["surpresa_1x2"] = {
            "real": real, "esperada": esperada,
            "z": z, "veredito": _veredito(z, m, sistematico),
        }
    return saida


def _linha_do_jogo(jogo):
    """Um jogo na tela: placar, o que se previa e o quanto surpreendeu."""
    saiu = _resultado_1x2(jogo)
    chance = jogo.get(saiu)
    esperado = None
    if jogo.get("lambda_casa") is not None:
        esperado = (jogo["lambda_casa"] or 0) + (jogo["lambda_fora"] or 0)
    if chance is None:
        rotulo = ""
    elif chance < 0.20:
        rotulo = "zebra"
    elif chance >= 0.55:
        rotulo = "confirmou o favorito"
    else:
        rotulo = ""
    return {
        "fixture_id": jogo.get("fixture_id"),
        "data": jogo["data"].isoformat(),
        "casa": jogo["casa"], "fora": jogo["fora"],
        "gols_casa": jogo["gols_casa"], "gols_fora": jogo["gols_fora"],
        "gols_esperados": esperado,
        "chance_do_resultado": chance,
        "rotulo": rotulo,
    }


def _bloco(nome, jogos, rodadas):
    """Um bloco da revisao: o acumulado e as ultimas rodadas de um conjunto de jogos."""
    por_data = sorted(jogos, key=lambda j: j["data"], reverse=True)
    grupos = [grupo for _, grupo, _ in _agrupar_por_data(por_data)][:rodadas]
    return {
        "liga": nome,
        "ultimo_jogo": por_data[0]["data"].isoformat(),
        "acumulado": resumir(jogos, sistematico=True),
        "rodadas": [
            {
                "de": min(j["data"] for j in grupo).isoformat(),
                "ate": max(j["data"] for j in grupo).isoformat(),
                "resumo": resumir(grupo),
                "jogos": sorted(
                    (_linha_do_jogo(j) for j in grupo),
                    key=lambda linha: linha["chance_do_resultado"] or 1,
                ),
            }
            for grupo in grupos
        ],
    }


def montar(previsoes_conferidas, rodadas=RODADAS, grupos=None):
    """
    A revisao inteira: por liga, as ultimas rodadas e o acumulado.

    `previsoes_conferidas`: dicts como banco.previsoes_conferidas devolve.
    `grupos`: {nome: competicoes} que usam o mesmo modelo e sao revisadas
    tambem juntas - as selecoes: seis competicoes pequenas, cada uma com
    poucos jogos, mas um modelo so (o Elo). Separadas, nenhuma chegaria aos
    30 jogos que o veredito de erro sistematico pede; juntas, chegam.
    """
    jogos = []
    for linha in previsoes_conferidas:
        if linha.get("gols_casa") is None or linha.get("gols_fora") is None:
            continue
        jogos.append({**linha, "data": _data(linha["data_jogo"])})
    if not jogos:
        return {"ligas": [], "jogos": 0}

    por_liga = defaultdict(list)
    for jogo in jogos:
        por_liga[jogo["liga"]].append(jogo)

    ligas = [_bloco(liga, da_liga, rodadas) for liga, da_liga in por_liga.items()]
    ligas.sort(key=lambda liga: liga["ultimo_jogo"], reverse=True)

    # Os grupos vem antes das competicoes que os formam.
    juntos = []
    for nome, competicoes in (grupos or {}).items():
        do_grupo = [j for j in jogos if j["liga"] in competicoes]
        if do_grupo:
            bloco = _bloco(nome, do_grupo, rodadas)
            bloco["competicoes"] = sorted({j["liga"] for j in do_grupo})
            juntos.append(bloco)
    ligas = juntos + ligas
    return {
        "ligas": ligas,
        "jogos": len(jogos),
        "geral": resumir(jogos, sistematico=True),
    }


# --------------------------------------------------------------------------
# O balanço em texto: o que o atualizar.py imprime (e vai para o log)
# --------------------------------------------------------------------------


def _numero_z(z):
    return f"{z:+.1f} desvios" if z is not None else "sem desvio"


def balanco(revisao, acerto_dos_mercados, hoje, dias=3):
    """
    As linhas do balanço da rodada, para o terminal e o log do .bat: por
    liga com jogo conferido nos últimos `dias`, a última rodada (gols, quem
    venceu, e só os mercados que fugiram do esperado); depois, todos os
    mercados por faixa de chance.
    """
    linhas = []
    recentes = [
        liga for liga in revisao.get("ligas") or []
        if liga["rodadas"]
        and (hoje - date.fromisoformat(liga["rodadas"][0]["ate"])).days <= dias
    ]
    for liga in recentes:
        rodada = liga["rodadas"][0]
        resumo = rodada["resumo"]
        plural = "jogo" if resumo["jogos"] == 1 else "jogos"
        linhas.append(
            f"  {liga['liga']} - {resumo['jogos']} {plural} "
            f"({rodada['de']} a {rodada['ate']})"
        )
        gols = resumo.get("gols")
        if gols:
            linhas.append(
                f"    gols por jogo: previsto {gols['por_jogo_esperado']:.2f}, "
                f"saiu {gols['por_jogo_saiu']:.2f} -> {gols['veredito']}"
            )
        surpresa = resumo.get("surpresa_1x2")
        if surpresa:
            linhas.append(f"    quem venceu: {surpresa['veredito']}")
        fugiram = [
            m for m in resumo.get("mercados") or []
            if m["veredito"] in ("fora do esperado", "erro sistemático")
        ]
        for m in fugiram:
            linhas.append(
                f"    {m['mercado']}: previsto {m['previsto']:.0%}, "
                f"aconteceu {m['aconteceu']:.0%} ({_numero_z(m['z'])}) "
                f"-> {m['veredito']}"
            )
        sistematicos = [
            m["mercado"] for m in liga["acumulado"].get("mercados") or []
            if m["veredito"] == "erro sistemático"
        ]
        if sistematicos:
            linhas.append(
                "    ATENÇÃO, erro sistemático no acumulado da liga: "
                + ", ".join(sistematicos)
            )
    if acerto_dos_mercados and acerto_dos_mercados.get("conferidos"):
        linhas.append(
            f"  Todos os mercados: {acerto_dos_mercados['conferidos']} conferidos, "
            f"{acerto_dos_mercados['pendentes']} esperando"
        )
        for faixa in acerto_dos_mercados.get("faixas") or []:
            linhas.append(
                f"    {faixa['faixa']:<11} {faixa['jogos']:>6}: previsto "
                f"{faixa['previsto']:.0%}, aconteceu {faixa['aconteceu']:.0%} "
                f"-> {faixa['veredito']}"
            )
    return linhas
