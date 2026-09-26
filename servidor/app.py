"""
O servidor do painel: entrega os dados e a tela nova.

    /                 a tela nova (web/), aba por aba
    /api/<aba>        os dados de cada aba, como o pipeline gravou em dados/
    /api/ao-vivo      os jogos de hoje com a chance de agora (servidor/ao_vivo.py)
    /estilo.css       o sistema de design do painel (saida/estilo.py)
    /legado           o jogos.html de sempre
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
import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from nucleo import opcoes
from saida import (
    estilo,
    painel_ao_vivo,
    painel_entradas,
    painel_resultados,
    painel_revisao,
)
from servidor import nuvem
from servidor.ao_vivo import AoVivoSobDemanda, monitor_do_pc_rodando

RAIZ = Path(__file__).resolve().parent.parent
WEB = RAIZ / "web"

# So estes nomes viram arquivo: nada de /api/../../.env.
ABAS = ("meta", "jogos", "destaques", "resultados", "revisao", "desempenho")

# Os dados mudam duas vezes por dia, por baixo do servidor. Sem isto o
# navegador guardaria a versao velha; com isto ele pergunta sempre, e o
# ETag faz a resposta ser vazia (304) quando nada mudou.
SEM_GUARDAR = {"Cache-Control": "no-cache"}

app = FastAPI(title="Futebol Gols", docs_url="/api/docs", redoc_url=None)
ao_vivo_sob_demanda = AoVivoSobDemanda()

# Sem senha nenhuma: e o que o servico de hospedagem confere para saber se
# o servidor esta de pe.
LIVRES = {"/saude"}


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
    return {"ok": True, **nuvem.situacao()}


def _pasta_dados():
    return Path(opcoes.PASTA_DADOS)


@app.get("/api/ao-vivo")
def ao_vivo():
    """
    Os jogos de hoje com a chance de agora. Se o acompanhar.bat estiver
    rodando no PC, repassa o que ele escreveu; senao, le o placar aqui.
    """
    if not monitor_do_pc_rodando():
        return JSONResponse(ao_vivo_sob_demanda.retrato(), headers=SEM_GUARDAR)
    arquivo = Path(opcoes.ARQUIVO_AO_VIVO)
    texto = arquivo.read_text(encoding="utf-8").strip()
    # O arquivo e JavaScript para o jogos.html (window.AO_VIVO = {...};):
    # o JSON e o que vem depois do sinal de igual.
    corpo = texto.split("=", 1)[1].strip().rstrip(";") if "=" in texto else "{}"
    try:
        return JSONResponse(json.loads(corpo), headers=SEM_GUARDAR)
    except ValueError:
        # Pego no meio de uma escrita: da proxima vez vem inteiro.
        raise HTTPException(503, "ao vivo sendo reescrito, tente de novo") from None


@app.get("/ao_vivo.js")
def ao_vivo_do_legado():
    """
    O jogos.html (em /legado) busca o ao_vivo.js ao lado dele a cada 30
    segundos. Sem monitor rodando o arquivo nao existe, e o painel antigo
    ja trata a falta como "nenhum jogo agora".
    """
    arquivo = Path(opcoes.ARQUIVO_AO_VIVO)
    if not arquivo.exists():
        raise HTTPException(404, "o monitor ao vivo não está rodando")
    return FileResponse(arquivo, media_type="text/javascript", headers=SEM_GUARDAR)


@app.get("/api/{aba}")
def dados_da_aba(aba: str):
    if aba not in ABAS:
        raise HTTPException(404, f"não existe a aba {aba!r}")
    arquivo = _pasta_dados() / f"{aba}.json"
    if not arquivo.exists():
        raise HTTPException(
            404,
            f"{arquivo.name} ainda não existe: rode o baixar_do_github.bat "
            "(ou o atualizar.py)",
        )
    return FileResponse(arquivo, media_type="application/json", headers=SEM_GUARDAR)


@lru_cache(maxsize=1)
def _css():
    # O mesmo CSS do jogos.html, de uma fonte so: saida/estilo.py e o CSS
    # de cada aba. Sai das tags <style> porque aqui e arquivo .css.
    por_aba = (
        painel_entradas.CSS + painel_resultados.CSS + painel_ao_vivo.CSS
        + painel_revisao.CSS
    )
    texto = estilo.ESTILO.replace("__CSS_ENTRADAS__", por_aba)
    return texto.replace("<style>", "").replace("</style>", "")


@app.get("/estilo.css")
def css():
    return Response(_css(), media_type="text/css; charset=utf-8")


@app.get("/legado")
def legado():
    pagina = Path(opcoes.PAGINA)
    if not pagina.exists():
        raise HTTPException(404, "jogos.html ainda não existe")
    return FileResponse(pagina, media_type="text/html; charset=utf-8",
                        headers=SEM_GUARDAR)


class TelaSempreConferida(StaticFiles):
    """
    Os arquivos da tela, com "confira antes de usar". Sem isso o navegador
    guarda o .js por conta propria e continua rodando a versao velha depois
    de uma mudanca na tela; com isso ele pergunta, e o servidor responde
    304 (vazio) quando nada mudou.
    """

    def file_response(self, *argumentos, **nomeados):
        resposta = super().file_response(*argumentos, **nomeados)
        resposta.headers["Cache-Control"] = "no-cache"
        return resposta


# Por ultimo: o que nao for /api, /estilo.css ou /legado e arquivo da tela.
app.mount("/", TelaSempreConferida(directory=WEB, html=True), name="web")
