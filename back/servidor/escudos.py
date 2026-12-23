"""
Os escudos pelo proprio servidor (/api/escudo), para a foto do bilhete
(05/10/2026). A tela desenha o card numa imagem no navegador, e o navegador
so deixa copiar imagem de outro site se ele permitir (CORS) - o das fontes nao
permite, e os escudos sairiam em branco. Daqui eles saem como do painel.

So dos sites de escudo que o painel usa (o do FotMob, nos bilhetes de ate
12/2026), nunca um endereco qualquer: o servidor nao vira ponte para outros
sites. So imagem e de tamanho de escudo, e guardados em memoria.
"""

from collections import OrderedDict
from threading import Lock
from urllib.parse import urlparse

import requests

SITES = frozenset({"sports.bzzoiro.com", "images.fotmob.com",
                   "crests.football-data.org"})
TIPOS = frozenset({"image/png", "image/jpeg", "image/webp", "image/gif",
                   "image/svg+xml"})
MAXIMO_DE_BYTES = 512 * 1024
GUARDADOS_NO_MAXIMO = 600

_guardados: OrderedDict[str, tuple[bytes, str]] = OrderedDict()
_trava = Lock()


class EscudoRecusado(ValueError):
    """Endereco fora dos sites de escudo, ou o que veio nao e um escudo."""


def conferir_endereco(url: str) -> str:
    partes = urlparse(url)
    if partes.scheme != "https" or partes.hostname not in SITES:
        raise EscudoRecusado("so escudos das fontes do painel")
    return url


def escudo(url: str) -> tuple[bytes, str]:
    """(bytes, tipo) do escudo, da memoria ou baixado agora."""
    conferir_endereco(url)
    with _trava:
        if url in _guardados:
            _guardados.move_to_end(url)
            return _guardados[url]
    try:
        resposta = requests.get(url, timeout=10)
    except requests.RequestException as erro:
        raise LookupError(f"o site do escudo nao respondeu: {erro}") from erro
    tipo = resposta.headers.get("content-type", "").split(";")[0].strip()
    if resposta.status_code != 200:
        raise LookupError(f"o site do escudo respondeu {resposta.status_code}")
    if tipo not in TIPOS or len(resposta.content) > MAXIMO_DE_BYTES:
        raise EscudoRecusado("o que veio nao e um escudo")
    with _trava:
        _guardados[url] = (resposta.content, tipo)
        while len(_guardados) > GUARDADOS_NO_MAXIMO:
            _guardados.popitem(last=False)
    return resposta.content, tipo
