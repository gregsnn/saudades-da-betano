"""
O registro (log) do projeto. As camadas escrevem em `logging` - nunca em
print - e quem roda decide para onde vai: os scripts da raiz, o servidor e
as ferramentas chamam `configurar()` uma vez, ao comecar.
"""

import logging
import sys


def configurar(nivel=logging.INFO):
    """A mensagem pura na saida padrao: o log do GitHub e do Render fica como era."""
    logging.basicConfig(level=nivel, format="%(message)s", stream=sys.stdout)
