"""
Casar o nome do time entre duas fontes.

"Dortmund" aqui, "Borussia Dortmund" ali. "Atletico-MG" de um lado, "Clube
Atletico Mineiro" do outro. E o pedagio de qualquer projeto que junte fontes,
e e onde esse tipo de integracao costuma quebrar em silencio - um nome que
nao casa vira um jogo que some sem aviso.

A estrategia e em camadas, da mais segura para a mais arriscada:

  1. nome limpo identico
  2. um nome contido no outro ("dortmund" dentro de "borussia dortmund")
  3. todas as palavras do curto presentes no longo
  4. semelhanca de texto, com corte alto
  5. tabela manual, para o que nenhuma regra resolve

O casamento e sempre feito DENTRO da mesma competicao, o que reduz muito a
chance de confundir dois times parecidos.
"""

import difflib
import re
import unicodedata
from functools import cache, lru_cache

# Ruido que aparece em um lado e nao no outro.
SUFIXOS = re.compile(
    r"\b("
    r"fc|cf|sc|ac|ss|as|ec|fk|bv|cd|ud|rc|sv|vfl|vfb|tsg|bsc|afc|sad|"
    r"club|clube|de|regatas|do|da|associacao|sociedade|esportiva|futebol|"
    r"calcio|balompie|deportivo|olympique|olympiqu|"
    r"1899|04|05|07|09|1846|1900|1904|1909"
    r")\b"
)

# O que nenhuma regra resolve. Chave: nome na football-data.co.uk.
MANUAL = {
    "St. Gilloise": "Royale Union Saint-Gilloise",
    "Man City": "Manchester City FC",
    "Man United": "Manchester United FC",
    "Wolves": "Wolverhampton Wanderers FC",
    "QPR": "Queens Park Rangers FC",
    "Nott'm Forest": "Nottingham Forest FC",
    "Sheffield United": "Sheffield United FC",
    "Sheffield Weds": "Sheffield Wednesday FC",
    "M'gladbach": "Borussia Mönchengladbach",
    "Schalke 04": "FC Schalke 04",
    "Ath Bilbao": "Athletic Club",
    "Ath Madrid": "Club Atlético de Madrid",
    "Espanol": "RCD Espanyol de Barcelona",
    "Sociedad": "Real Sociedad de Fútbol",
    "La Coruna": "RC Deportivo La Coruña",
    "Betis": "Real Betis Balompié",
    "Celta": "RC Celta de Vigo",
    "Sp Lisbon": "Sporting Clube de Portugal",
    "Guimaraes": "Vitória SC",
    "Atletico-MG": "Clube Atlético Mineiro",
    "Athletico-PR": "Club Athletico Paranaense",
    "Atletico GO": "Atlético Clube Goianiense",
    "Chapecoense-SC": "Associação Chapecoense de Futebol",
    "Coritiba": "Coritiba Foot Ball Club",
    "Vasco": "Club de Regatas Vasco da Gama",
    "Gremio": "Grêmio Foot-Ball Porto Alegrense",
}


@cache
def limpar(nome):
    """Tira acento, caixa, pontuacao e os sufixos que so um lado usa."""
    texto = unicodedata.normalize("NFD", nome or "")
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn").lower()
    texto = texto.replace("'", "").replace("-", " ").replace(".", " ")
    texto = SUFIXOS.sub(" ", texto)
    return " ".join(texto.split())


def montar_indice(nomes):
    """Nome limpo -> nome original, para uma competicao."""
    return {limpar(nome): nome for nome in nomes if limpar(nome)}


def casar(nome, indice):
    """O nome correspondente na outra fonte, ou None se nao houver."""
    if nome in MANUAL and limpar(MANUAL[nome]) in indice:
        return indice[limpar(MANUAL[nome])]

    alvo = limpar(nome)
    if not alvo:
        return None
    if alvo in indice:
        return indice[alvo]

    contidos = [v for k, v in indice.items() if alvo in k or k in alvo]
    if len(contidos) == 1:
        return contidos[0]

    palavras = set(alvo.split())
    por_palavra = [v for k, v in indice.items() if palavras <= set(k.split())]
    if len(por_palavra) == 1:
        return por_palavra[0]

    perto = difflib.get_close_matches(alvo, indice.keys(), n=1, cutoff=0.7)
    return indice[perto[0]] if perto else None


def mapear(nomes_origem, nomes_destino):
    """
    Dicionario origem -> destino, mais a lista do que nao casou.

    O que nao casa costuma ser time que simplesmente nao existe naquela
    competicao na outra fonte (rebaixado, ou de temporada que nao coletamos),
    e nao erro de nome.
    """
    indice = montar_indice(nomes_destino)
    mapa, orfaos = {}, []
    for nome in nomes_origem:
        destino = casar(nome, indice)
        if destino:
            mapa[nome] = destino
        else:
            orfaos.append(nome)
    return mapa, orfaos


# --------------------------------------------------------------------------
# O quanto dois nomes sao o mesmo time (0 a 1), para juntar o mesmo jogo
# vindo de fontes diferentes (fontes/identidade_do_jogo.py)
# --------------------------------------------------------------------------

# Abaixo disto o ratio do difflib e acaso ou time parecido: "Niger" e
# "Nigeria" dao 0,83.
PARECIDO_NO_TEXTO = 0.85
# O comeco de uma palavra so vale como abreviatura com esta quantidade de letras.
PREFIXO_MINIMO = 3


def _igual_pelo_manual(a, b):
    """Um e a chave de MANUAL e o outro e o nome que ela aponta."""
    for chave, valor in MANUAL.items():
        if (a == chave and limpar(valor) == limpar(b)) or (
                b == chave and limpar(valor) == limpar(a)):
            return True
    return False


def _abreviado(curto, longo):
    """
    Cada palavra do curto e a do longo, a inicial dela ("u catolica" em
    "universidad catolica") ou o comeco dela com 3 letras ou mais ("central
    esp" em "central espanol"), na ordem, e ao menos uma e a palavra inteira
    (so um comeco de palavra, "Niger" em "Nigeria", nao basta).
    """
    posicao, inteiras = 0, 0
    for palavra in curto:
        while posicao < len(longo):
            candidata = longo[posicao]
            posicao += 1
            if palavra == candidata:
                inteiras += 1
                break
            pode_abreviar = len(palavra) >= PREFIXO_MINIMO or len(palavra) == 1
            if pode_abreviar and candidata.startswith(palavra):
                break
        else:
            return False
    return inteiras > 0


@lru_cache(maxsize=100_000)
def semelhanca(a, b):
    """
    O quanto `a` e `b` sao o mesmo time, de 0 a 1. Nome IGUAL (depois de
    limpo) vale 1 e vence sempre o nome que so contem o outro: o Dundee e o
    Dundee United, o FC Barcelona e o Espanyol de Barcelona. "Contem" e por
    palavra inteira, nao por pedaco de texto ("Niger" nao esta em
    "Nigeria"), e vale menos quanto mais sobra no nome maior.
    """
    limpo_a, limpo_b = limpar(a), limpar(b)
    if not limpo_a or not limpo_b:
        return 0.0
    if limpo_a == limpo_b or _igual_pelo_manual(a, b):
        return 1.0
    curto, longo = sorted((limpo_a.split(), limpo_b.split()), key=len)
    if set(curto) <= set(longo) or _abreviado(curto, longo):
        return 0.6 + 0.4 * len(" ".join(curto)) / len(" ".join(longo))
    ratio = difflib.SequenceMatcher(None, limpo_a, limpo_b).ratio()
    return round(ratio - 0.35, 3) if ratio >= PARECIDO_NO_TEXTO else 0.0
