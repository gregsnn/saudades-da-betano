"""
Os times que nao entram em nenhum bilhete novo - do dia, ao vivo ou feito a
mao (decisao do dono em 24/12/2026). A previsao deles segue calculada e na
tela; os bilhetes que ja existiam ficam como estao.

Para acrescentar um time, por o nome como cada fonte o escreve: a comparacao e
pelo nome limpo inteiro (sem acento nem caixa), e nao por parecido, para nao
barrar quem so tem o nome proximo.
"""

from nucleo.nomes_de_times import limpar

LISTA_NEGRA = (
    "Göztepe",  # BSD
    "Goztep",   # planilha
)

_LIMPOS = frozenset(limpar(nome) for nome in LISTA_NEGRA)


def na_lista_negra(*times):
    """O primeiro dos `times` que esta na lista, ou None."""
    return next((t for t in times if limpar(t) in _LIMPOS), None)
