"""
A conferencia provisoria, com o jogo rolando: se cada mercado ja bateu, ja
caiu ou como esta, pelo retrato do ao vivo (placar, fase, placar do
intervalo, lances e numeros da BSD).

A oficial e a do pipeline (tabela mercados), de 2 em 2 horas; esta diz na
hora. As condicoes sao as mesmas da oficial (modelo/gols/conferencia.py e
escanteios_e_cartoes.MERCADOS_DOS_EXTRAS) - so se acrescenta o que ja fica
decidido no meio do jogo. Ate 29/09/2026 a tela fazia esta conta em
TypeScript, com uma copia das regras; agora o servidor manda pronta.
"""

import re

from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS
from modelo.gols.conferencia import RESULTADO_DO_1T, VERIFICADORES

# "bateu" e "caiu" sao definitivos (o jogo acabou, ou o que ja aconteceu nao
# desacontece: gol feito, linha de "mais de" passada, linha de "no maximo"
# estourada). "batendo" e "faltando" mudam com o jogo. "sem_dado": sem o
# numero para dizer.
# Uma vez verdadeiro, nao volta (gol feito)...
SEMPRE = frozenset({
    "over_0_5", "over_1_5", "over_2_5", "over_3_5", "over_4_5", "btts",
    "home_scores", "away_scores", "home_over_1_5", "away_over_1_5",
    "home_over_2_5", "away_over_2_5",
})
# ... e uma vez falso, nao volta (linha de "no maximo" estourada).
NUNCA = frozenset({
    "under_1_5", "under_2_5", "under_3_5", "under_4_5", "btts_nao",
    "home_clean_sheet", "away_clean_sheet", "home_under_1_5", "away_under_1_5",
})

# Os de cada tempo: de que tempo depende cada um.
DO_TEMPO = {
    "ht_over_0_5": "1t", "ht_over_1_5": "1t", "ht_under_0_5": "1t",
    "ht_under_1_5": "1t",
    "sh_over_0_5": "2t", "sh_over_1_5": "2t", "gol_nos_dois_tempos": "os dois",
}

# Onde o numero de cada familia mora nas estatisticas do ao vivo.
ESTATISTICA_DA_FAMILIA = {
    "cartoes": "amarelos", "escanteios": "escanteios",
    "chutes_no_gol": "chutes_no_gol", "chutes": "chutes", "faltas": "faltas",
    "defesas": "defesas",
}
_EXTRA = re.compile(
    r"^(cartoes|escanteios|chutes_no_gol|chutes|faltas|defesas)"
    r"(?:_(casa|fora))?_(over|under)_(\d+)_5$"
)


def _avaliacao(estado, texto):
    return {"estado": estado, "texto": texto}


def linha_extra(chave):
    """(familia, quem, linha, mais de?) de um mercado de numero, ou None."""
    if chave in MERCADOS_DOS_EXTRAS:
        return MERCADOS_DOS_EXTRAS[chave]
    # Linha que saiu das escolhas mas ainda esta num bilhete gravado.
    m = _EXTRA.match(chave)
    if not m:
        return None
    familia, quem, lado, inteiro = m.groups()
    return familia, quem or "total", int(inteiro) + 0.5, lado == "over"


def _no_fim(bateu):
    return _avaliacao("bateu", "bateu") if bateu else _avaliacao("caiu", "não bateu")


def _acabou(jogo):
    return jogo["fase"] == "fim"


def contagem(jogo, familia):
    """
    (casa, fora) do que ja saiu da familia, ou None sem o numero. Os
    amarelos pelos lances, quando ha lances: em algumas ligas a estatistica
    da BSD vem zerada com cartao na linha do tempo (a conferencia oficial
    tambem conta pelos lances).
    """
    lances = jogo.get("lances")
    if familia == "cartoes" and lances:
        return tuple(
            sum(x["tipo"] == "amarelo" and x["lado"] == lado for x in lances)
            for lado in ("casa", "fora")
        )
    par = (jogo.get("estatisticas") or {}).get(ESTATISTICA_DA_FAMILIA.get(familia, ""))
    return (int(par[0]), int(par[1])) if par else None


def contagens(jogo):
    """familia -> (casa, fora), das familias que o ao vivo tem."""
    saida = {}
    for familia in ESTATISTICA_DA_FAMILIA:
        par = contagem(jogo, familia)
        if par is not None:
            saida[familia] = par
    return saida


def _placar_pelos_lances(jogo):
    """
    [casa, fora] do 1o tempo pelos lances da BSD (o minuto de cada gol), quando
    o placar do intervalo nao veio - o servidor so o registra se estava
    acompanhando o jogo no intervalo (27/09/2026: o Render dormindo deixou um
    "menos de 0.5 no 1o tempo" em "em jogo" com o jogo em 1x2). So vale se
    os lances tem todos os gols do placar: senao a lista pode estar
    incompleta.
    """
    gols = [x for x in jogo.get("lances") or [] if x["tipo"].startswith("gol")]
    if len(gols) != jogo["placar"][0] + jogo["placar"][1]:
        return None
    minutos = [re.match(r"\d+", x["minuto"] or "") for x in gols]
    # "45+2'" e do 1o tempo; minuto em branco nao conta para nenhum.
    do_1t = [x["lado"] for x, m in zip(gols, minutos, strict=True)
             if m is not None and int(m.group()) <= 45]
    return [do_1t.count("casa"), do_1t.count("fora")]


def _placar_do_intervalo(jogo):
    """[casa, fora] no intervalo, ou None (1o tempo rolando, ou nao se sabe)."""
    if jogo.get("placar_1t"):
        return jogo["placar_1t"]
    return None if jogo["fase"] == "1t" else _placar_pelos_lances(jogo)


def _resultado_do_1t(chave, jogo):
    """Quem vence o 1o tempo: com ele rolando muda a cada gol; depois, decidido."""
    intervalo = _placar_do_intervalo(jogo)
    if intervalo:
        return _no_fim(RESULTADO_DO_1T[chave](*intervalo))
    if jogo["fase"] != "1t":
        return _avaliacao("sem_dado", "sem o placar do intervalo")
    return (_avaliacao("batendo", "batendo agora")
            if RESULTADO_DO_1T[chave](*jogo["placar"])
            else _avaliacao("faltando", "não está batendo agora"))


def _condicao_do_tempo(chave, primeiro, segundo):
    # VERIFICADORES[chave](gc, gf, gc_ht, gf_ht) confere (1o tempo, 2o tempo).
    return VERIFICADORES[chave](primeiro + segundo, 0, primeiro, 0)


def _por_tempo(chave, jogo):
    tempo = DO_TEMPO[chave]
    total = jogo["placar"][0] + jogo["placar"][1]
    no_intervalo = _placar_do_intervalo(jogo)
    if no_intervalo is None:
        # Sem o placar do intervalo so da para dizer algo com o 1o tempo rolando.
        if jogo["fase"] != "1t":
            return _avaliacao("sem_dado", "sem o placar do intervalo")
        if tempo != "1t":
            return _avaliacao("faltando", "o 2º tempo nem começou")
        agora = _condicao_do_tempo(chave, total, 0)
        menos_de = chave.startswith("ht_under")
        if agora and not menos_de:
            return _avaliacao("bateu", "já bateu")
        if not agora and menos_de:
            return _avaliacao("caiu", "já caiu")
        return (_avaliacao("batendo", "batendo agora") if agora
                else _avaliacao("faltando", "falta gol no 1º tempo"))
    intervalo = sum(no_intervalo)
    segundo = total - intervalo
    agora = _condicao_do_tempo(chave, intervalo, segundo)
    # O 1o tempo ja acabou: o dele esta decidido; o resto, so gol a mais.
    if tempo == "1t" or _acabou(jogo):
        return _no_fim(agora)
    if tempo == "os dois" and intervalo == 0:
        return _avaliacao("caiu", "sem gol no 1º tempo")
    return (_avaliacao("bateu", "já bateu") if agora
            else _avaliacao("faltando", "falta gol no 2º tempo"))


def _de_numero(linha, jogo):
    familia, quem, valor_da_linha, mais = linha
    fim = _acabou(jogo)
    par = contagem(jogo, familia)
    if not par:
        return _avaliacao("sem_dado", "sem o número ao vivo")
    valor = {"casa": par[0], "fora": par[1]}.get(quem, par[0] + par[1])
    if mais:
        if valor > valor_da_linha:
            return _avaliacao("bateu", "bateu" if fim else "já bateu")
        if fim:
            return _avaliacao("caiu", f"não bateu ({valor})")
        falta = int(valor_da_linha - valor) + 1
        return _avaliacao("faltando", f"{valor} até agora, falta {falta}")
    if valor > valor_da_linha:
        texto = f"não bateu ({valor})" if fim else f"já caiu ({valor})"
        return _avaliacao("caiu", texto)
    if fim:
        return _avaliacao("bateu", "bateu")
    return _avaliacao("batendo", f"{valor} até agora, dentro")


def uma_parte(chave, jogo):
    """{estado, texto} de um mercado simples com o jogo como esta."""
    if chave in DO_TEMPO:
        return _por_tempo(chave, jogo)
    if chave in RESULTADO_DO_1T:
        return _resultado_do_1t(chave, jogo)
    if chave in VERIFICADORES:
        placar = jogo["placar"]
        agora = VERIFICADORES[chave](placar[0], placar[1], None, None)
        if _acabou(jogo):
            return _no_fim(agora)
        if agora and chave in SEMPRE:
            return _avaliacao("bateu", "já bateu")
        if not agora and chave in NUNCA:
            return _avaliacao("caiu", "já caiu")
        return (_avaliacao("batendo", "batendo agora") if agora
                else _avaliacao("faltando", "não está batendo agora"))
    linha = linha_extra(chave)
    if linha:
        return _de_numero(linha, jogo)
    return _avaliacao("sem_dado", "")


def avaliar(chave, jogo):
    """
    Como a selecao esta com o jogo (do retrato do ao vivo), ou None quando
    nao da para dizer (antes do jogo, adiado, ou sem o numero). Composta
    ("home_win+over_2_5"): cai se uma parte caiu, bate se todas bateram.
    """
    if jogo.get("fase") in ("antes", "adiado", None):
        return None
    partes = [uma_parte(p, jogo) for p in chave.split("+")]
    caiu = next((p for p in partes if p["estado"] == "caiu"), None)
    if any(p["estado"] == "sem_dado" for p in partes):
        # Sem o numero ao vivo, so da para dizer algo se outra parte ja caiu.
        return caiu
    if caiu:
        return _avaliacao("caiu", f"caiu: {caiu['texto']}") if len(partes) > 1 else caiu
    if all(p["estado"] == "bateu" for p in partes):
        return _avaliacao("bateu", "bateu" if _acabou(jogo) else "já bateu")
    if len(partes) == 1:
        return partes[0]
    faltam = sum(p["estado"] not in ("bateu", "batendo") for p in partes)
    if faltam:
        batendo = len(partes) - faltam
        return _avaliacao("faltando", f"{batendo} de {len(partes)} partes batendo")
    return _avaliacao("batendo", "todas as partes batendo agora")


def conferencia_do_jogo(jogo, chaves):
    """
    chave -> {estado, texto} de cada mercado simples de `chaves` que da para
    dizer agora (sem os "sem_dado"). Vazio antes do jogo.
    """
    if jogo.get("fase") in ("antes", "adiado", None):
        return {}
    saida = {}
    for chave in sorted(chaves):
        avaliacao = uma_parte(chave, jogo)
        if avaliacao["estado"] != "sem_dado":
            saida[chave] = avaliacao
    return saida
