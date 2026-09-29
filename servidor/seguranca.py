"""
A seguranca do servidor, num lugar so: os cabecalhos que todo navegador
entende como regra, e o limite de tentativas de senha.

Cabecalhos (em toda resposta):
  * Content-Security-Policy: a pagina so roda script e so conversa com o
    proprio servidor; imagem pode vir de fora (os escudos: FotMob,
    football-data); ninguem pode abrir o painel dentro de outro site;
  * X-Content-Type-Options: o navegador nao "adivinha" tipo de arquivo;
  * Referrer-Policy: o endereco do painel nao vaza para os sites dos
    escudos;
  * Strict-Transport-Security: depois da primeira visita, so https.

A documentacao da API (/api/docs) carrega o Swagger de um CDN: fica sem a
politica de conteudo, so com o resto.

Senha: 10 erros em 10 minutos do mesmo endereco e ele espera o resto da
janela (429). Sem isso, dava para testar senhas sem parar.
"""

import threading
import time
from collections import deque

POLITICA = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    # O React poe style="" nos elementos (larguras das barras, cores).
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: https:",
    "connect-src 'self'",
    "manifest-src 'self'",
    "worker-src 'self'",
    "font-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])
CABECALHOS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "X-Frame-Options": "DENY",
    "Strict-Transport-Security": "max-age=31536000",
}
SEM_POLITICA = ("/api/docs", "/openapi.json")


def proteger(caminho, cabecalhos):
    """Poe os cabecalhos de seguranca numa resposta."""
    for nome, valor in CABECALHOS.items():
        cabecalhos.setdefault(nome, valor)
    if not caminho.startswith(SEM_POLITICA):
        cabecalhos.setdefault("Content-Security-Policy", POLITICA)


def endereco_de(request):
    """
    O endereco de quem pede. No Render o servidor fica atras de um proxy: o
    endereco de verdade e o primeiro do X-Forwarded-For.
    """
    encaminhado = request.headers.get("x-forwarded-for", "")
    if encaminhado:
        return encaminhado.split(",")[0].strip()
    return request.client.host if request.client else "?"


class LimiteDeTentativas:
    """Quantos erros de senha cada endereco teve na janela, e se passou."""

    def __init__(self, maximo=10, janela=600, enderecos=5000):
        self.maximo = maximo
        self.janela = janela
        self.enderecos = enderecos
        self._erros: dict[str, deque[float]] = {}
        self._trava = threading.Lock()

    def _recentes(self, endereco, agora):
        erros = self._erros.get(endereco)
        while erros and agora - erros[0] > self.janela:
            erros.popleft()
        return erros

    def bloqueado(self, endereco, agora=None):
        """Segundos que falta esperar, ou 0 se pode tentar."""
        agora = agora or time.time()
        with self._trava:
            erros = self._recentes(endereco, agora)
            if erros and len(erros) >= self.maximo:
                return int(self.janela - (agora - erros[0])) + 1
            return 0

    def errou(self, endereco, agora=None):
        agora = agora or time.time()
        with self._trava:
            # Memoria limitada: com enderecos demais, esquece os parados.
            if len(self._erros) >= self.enderecos:
                for velho in [e for e, fila in self._erros.items()
                              if not fila or agora - fila[-1] > self.janela]:
                    del self._erros[velho]
            self._erros.setdefault(endereco, deque()).append(agora)

    def acertou(self, endereco):
        with self._trava:
            self._erros.pop(endereco, None)
