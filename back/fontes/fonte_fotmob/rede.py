"""
A conversa com o FotMob: uma sessao so, uma pausa entre pedidos (para nao
ser bloqueado) e o erro que diz o que falhou.
"""

import time

import requests

ENDERECO = "https://www.fotmob.com/api/data"

# Pausa entre duas requisicoes. A API nao e nossa; nao custa ser educado.
PAUSA = 1.0

# 401 ou 403 (barrado) e 429 (pedidos demais): o FotMob pedindo para parar. Por
# este tempo, nenhum pedido sai - insistir e o caminho do bloqueio de vez
# (05/10/2026, com o ao vivo mais rapido).
PAUSA_SE_BARRADO = 15 * 60
BARRADO = {401, 403, 429}

sessao = requests.Session()
sessao.headers["User-Agent"] = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) futebol-gols/1.0"
)
_ultima = 0.0
_parado_ate = 0.0


class ErroDoFotmob(RuntimeError):
    """Qualquer falha desta fonte. Quem chama transforma em aviso."""


def parado():
    """Segundos que ainda faltam da pausa por 401/403/429 (0: livre)."""
    return max(0.0, _parado_ate - time.monotonic())


def buscar(caminho, filtros=None):
    global _ultima, _parado_ate
    if parado():
        raise ErroDoFotmob(
            f"FotMob em pausa por mais {parado() / 60:.0f} min (pediu para parar)")
    espera = PAUSA - (time.monotonic() - _ultima)
    if espera > 0:
        time.sleep(espera)
    try:
        resposta = sessao.get(ENDERECO + caminho, params=filtros or {}, timeout=30)
    except requests.RequestException as erro:
        raise ErroDoFotmob(f"sem resposta do FotMob: {erro}") from erro
    finally:
        _ultima = time.monotonic()
    if resposta.status_code in BARRADO:
        _parado_ate = time.monotonic() + PAUSA_SE_BARRADO
        raise ErroDoFotmob(f"FotMob respondeu {resposta.status_code} em {caminho}: "
                           f"sem pedir nada por {PAUSA_SE_BARRADO // 60} min")
    if resposta.status_code != 200:
        raise ErroDoFotmob(f"FotMob respondeu {resposta.status_code} em {caminho}")
    try:
        return resposta.json()
    except ValueError as erro:
        raise ErroDoFotmob(
            f"FotMob devolveu algo que nao e JSON em {caminho}"
        ) from erro
