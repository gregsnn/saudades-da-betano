"""
O servidor do painel: entrega os dados e a tela nova.

    /                 a tela (painel/, React + TypeScript), ja compilada em
                      painel/dist
    /api/<aba>        os dados de cada aba, como o pipeline gravou em dados/
    /api/ao-vivo      os jogos de hoje com a chance de agora (servidor/ao_vivo.py)
    /saude            se o servidor esta de pe e de onde le os dados

Roda no PC ou na nuvem, o mesmo codigo:

  * no PC, le a pasta do projeto, que o baixar_do_github.bat atualiza por
    baixo - a proxima requisicao ja ve os arquivos novos;
  * na nuvem (GITHUB_TOKEN definido), le o ramo dados direto do GitHub
    (servidor/nuvem.py).

O ao vivo e calculado aqui mesmo, quando alguem abre a aba - sem
acompanhar.bat. Com SENHA_DO_PAINEL definida, tudo (menos /saude) pede
senha: e o que protege o painel publicado na internet.

Rodar (servidor.bat faz isto):
    .venv\\Scripts\\python.exe -m uvicorn servidor.app:app --host 0.0.0.0 --port 8000
"""

import base64
import hmac
import json
import mimetypes
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from nucleo import opcoes
from servidor import jogo as jogo_encerrado
from servidor import nuvem
from servidor.ao_vivo import (
    AoVivoSobDemanda,
    DetalhesDoFotmob,
    monitor_do_pc_rodando,
)

# Sem isto o manifesto sairia como texto, e o navegador nao o reconhece.
mimetypes.add_type("application/manifest+json", ".webmanifest")

RAIZ = Path(__file__).resolve().parent.parent
# A tela compilada (cd painel && npm run build). No Render, o build faz isso.
TELA = RAIZ / "painel" / "dist"

# So estes nomes viram arquivo: nada de /api/../../.env.
ABAS = (
    "meta", "jogos", "resultados", "revisao", "desempenho", "bilhetes",
)

# Os dados mudam duas vezes por dia, por baixo do servidor. Sem isto o
# navegador guardaria a versao velha; com isto ele pergunta sempre, e o
# ETag faz a resposta ser vazia (304) quando nada mudou.
SEM_GUARDAR = {"Cache-Control": "no-cache"}

app = FastAPI(title="Futebol Gols", docs_url="/api/docs", redoc_url=None)
ao_vivo_sob_demanda = AoVivoSobDemanda()
detalhes_do_fotmob = DetalhesDoFotmob()

# Sem senha nenhuma: a saude (o Render confere se o servidor esta de pe) e
# o que o navegador busca sozinho para instalar o painel no celular - ele
# nao manda a senha nesses pedidos. Nenhum deles tem dado.
LIVRES = {
    "/saude", "/manifest.webmanifest", "/sw.js",
    "/icone-192.png", "/icone-512.png", "/apple-touch-icon.png",
}


def _senha_confere(cabecalho, senha):
    """Basic auth: qualquer usuario, a senha de SENHA_DO_PAINEL."""
    if not cabecalho.startswith("Basic "):
        return False
    try:
        _, _, dada = base64.b64decode(cabecalho[6:]).decode("utf-8").partition(":")
    except (ValueError, UnicodeDecodeError):
        return False
    return hmac.compare_digest(dada.encode(), senha.encode())


@app.middleware("http")
async def porteiro(request: Request, seguir):
    senha = os.getenv("SENHA_DO_PAINEL")
    if senha and request.url.path not in LIVRES and not _senha_confere(
        request.headers.get("authorization", ""), senha
    ):
        return Response(
            "Senha do painel", status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="Futebol Gols", charset="UTF-8"'},
        )
    # Na nuvem, confere se o GitHub tem dados novos (no maximo a cada 5 min).
    nuvem.sincronizar()
    return await seguir(request)


@app.get("/saude")
def saude():
    # "tela": a tela compilada existe (o build do Render deu certo).
    # "codigo": o commit do codigo no ar (o Render poe em RENDER_GIT_COMMIT):
    # e o que diz se o ultimo envio foi publicado - "commit" e o dos dados.
    return {"ok": True, "tela": (TELA / "index.html").exists(),
            "codigo": (os.getenv("RENDER_GIT_COMMIT") or "")[:7] or None,
            **nuvem.situacao()}


def _pasta_dados():
    return Path(opcoes.PASTA_DADOS)


@app.get("/api/ao-vivo")
def ao_vivo():
    """
    Os jogos de hoje com a chance de agora. Se o acompanhar.bat estiver
    rodando no PC, repassa o que ele escreveu; senao, le o placar aqui.
    """
    if monitor_do_pc_rodando():
        retrato = json.loads(Path(opcoes.ARQUIVO_AO_VIVO).read_text(encoding="utf-8"))
    else:
        retrato = ao_vivo_sob_demanda.retrato()
    # Lances e estatisticas do FotMob por cima, venha o retrato de onde vier.
    return JSONResponse(detalhes_do_fotmob.completar(retrato), headers=SEM_GUARDAR)


@app.get("/api/jogo/{fixture_id}")
def jogo(fixture_id: int):
    """Um jogo inteiro, do banco: previsao, mercados conferidos, antes e depois."""
    dados = jogo_encerrado.jogo(opcoes.BANCO, fixture_id)
    if dados is None:
        raise HTTPException(404, f"o banco não conhece o jogo {fixture_id}")
    return JSONResponse(dados, headers=SEM_GUARDAR)


@app.get("/api/{aba}")
def dados_da_aba(aba: str):
    if aba not in ABAS:
        raise HTTPException(404, f"não existe a aba {aba!r}")
    arquivo = _pasta_dados() / f"{aba}.json"
    if not arquivo.exists():
        raise HTTPException(
            404,
            f"{arquivo.name} ainda não existe: o pipeline ainda não rodou "
            "(ou rode o baixar_do_github.bat, no PC)",
        )
    return FileResponse(arquivo, media_type="application/json", headers=SEM_GUARDAR)


class Tela(StaticFiles):
    """
    Os arquivos da tela. Os de painel/dist/assets tem o hash do conteudo no
    nome (index-Bsvblbyi.js): mudou o conteudo, muda o nome - entao podem
    ficar guardados no navegador para sempre. O resto (o index.html, que
    aponta para eles) vai com "confira antes de usar": senao o navegador
    seguiria abrindo a versao velha depois de uma publicacao.
    """

    async def __call__(self, scope, receive, send):
        # Sem a tela compilada (nos testes do Python no GitHub, que nao rodam
        # o build do Node), o Starlette levantaria erro no primeiro pedido.
        # A API segue de pe; o resto responde "nao encontrado".
        if not Path(self.directory).is_dir():
            await Response("Tela não compilada", status_code=404)(scope, receive, send)
            return
        await super().__call__(scope, receive, send)

    def file_response(self, caminho_completo, *argumentos, **nomeados):
        resposta = super().file_response(caminho_completo, *argumentos, **nomeados)
        if Path(caminho_completo).parent.name == "assets":
            resposta.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            resposta.headers["Cache-Control"] = "no-cache"
        return resposta


# Por ultimo: o que nao for /api nem /saude e arquivo da tela. check_dir
# desligado: sem o build (nos testes do Python, por exemplo), a API continua
# de pe.
app.mount("/", Tela(directory=TELA, html=True, check_dir=False), name="tela")
