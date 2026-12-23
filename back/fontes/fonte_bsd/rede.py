"""
A conversa com a BSD: uma sessao so, a chave em cada pedido, quanto ainda
resta da cota do dia e o erro que diz o que falhou.
"""

import re
import time
from datetime import UTC, date, datetime

import requests

from nucleo import opcoes

ENDERECO = "https://sports.bzzoiro.com/api/v2"

# Pausa entre duas requisicoes: a cota e por dia, mas nao custa ser educado.
PAUSA = 0.2

# 401 ou 403 (chave recusada) e 429 (cota do dia estourada): insistir nao
# resolve. Por este tempo, nenhum pedido sai.
PAUSA_SE_BARRADO = 15 * 60
BARRADO = {401, 403, 429}

# A maior pagina que a BSD entrega.
POR_PAGINA = 200

sessao = requests.Session()
sessao.headers["User-Agent"] = "futebol-gols/1.0"
_ultima = 0.0
_parado_ate = 0.0
# (o dia da leitura, em UTC, e quantos pedidos restavam): a cota vira com o dia.
_restam: tuple[date, int] | None = None


class ErroDaBsd(RuntimeError):
    """Qualquer falha desta fonte. Quem chama transforma em aviso."""


class NaoExiste(ErroDaBsd):
    """404: este endereco a BSD nao tem. A fonte segue de pe."""


def ligada():
    """Ha chave no .env (BSD_API_KEY)? Sem ela, esta fonte fica desligada."""
    return bool(opcoes.CHAVE_DA_BSD)


def parado():
    """Segundos que ainda faltam da pausa por 401/403/429 (0: livre)."""
    return max(0.0, _parado_ate - time.monotonic())


def cabem(pedidos):
    """
    Ainda ha mais que `pedidos` na cota de hoje? E o que faz o historico e os
    lances ao vivo cederem a vez a rodada nova. Antes do primeiro pedido do
    dia nao se sabe, e a resposta e sim.
    """
    return (_restam is None or _restam[0] != datetime.now(UTC).date()
            or _restam[1] > pedidos)


def _anotar_a_cota(resposta):
    global _restam
    achado = re.search(r"r=(\d+)", resposta.headers.get("Ratelimit") or "")
    if achado:
        _restam = datetime.now(UTC).date(), int(achado.group(1))


def buscar(caminho, filtros=None):
    """O JSON de um endereco da API. Levanta ErroDaBsd se nao vier."""
    global _ultima, _parado_ate
    if not ligada():
        raise ErroDaBsd("sem a chave da BSD (BSD_API_KEY no .env)")
    if parado():
        raise ErroDaBsd(
            f"BSD em pausa por mais {parado() / 60:.0f} min (pediu para parar)")
    espera = PAUSA - (time.monotonic() - _ultima)
    if espera > 0:
        time.sleep(espera)
    try:
        resposta = sessao.get(
            ENDERECO + caminho, params=filtros or {}, timeout=30,
            headers={"Authorization": f"Token {opcoes.CHAVE_DA_BSD}"})
    except requests.RequestException as erro:
        raise ErroDaBsd(f"sem resposta da BSD: {erro}") from erro
    finally:
        _ultima = time.monotonic()
    _anotar_a_cota(resposta)
    if resposta.status_code in BARRADO:
        _parado_ate = time.monotonic() + PAUSA_SE_BARRADO
        raise ErroDaBsd(f"BSD respondeu {resposta.status_code} em {caminho}: "
                        f"sem pedir nada por {PAUSA_SE_BARRADO // 60} min")
    if resposta.status_code == 404:
        raise NaoExiste(f"BSD respondeu 404 em {caminho}")
    if resposta.status_code != 200:
        raise ErroDaBsd(f"BSD respondeu {resposta.status_code} em {caminho}")
    try:
        return resposta.json()
    except ValueError as erro:
        raise ErroDaBsd(f"BSD devolveu algo que nao e JSON em {caminho}") from erro


def buscar_se_houver(caminho):
    """O JSON, ou {} se a BSD nao tem a pagina: um jogo nao para os outros."""
    try:
        return buscar(caminho)
    except NaoExiste:
        return {}


def buscar_tudo(caminho, filtros=None):
    """Todos os `results` de uma lista, pagina a pagina."""
    saida: list = []
    while True:
        pagina = buscar(caminho, {
            **(filtros or {}), "limit": POR_PAGINA, "offset": len(saida)})
        novos = pagina.get("results") or []
        saida += novos
        if not novos or len(saida) >= (pagina.get("count") or 0):
            return saida
