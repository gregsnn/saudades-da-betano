"""
O servidor do painel: entrega os dados e a tela nova.

    /                 a tela nova (web/), aba por aba
    /api/<aba>        os dados de cada aba, como o pipeline gravou em dados/
    /api/ao-vivo      o que o monitor ao vivo escreveu (ao_vivo.js), em JSON
    /estilo.css       o sistema de design do painel (saida/estilo.py)
    /legado           o jogos.html de sempre, enquanto a tela nova nao cobre
                      todas as abas

Nao calcula nada e nao escreve nada: le o que o pipeline (no GitHub) e o
monitor ao vivo (no PC) deixaram na pasta do projeto. Por isso pode ficar
rodando o dia todo - baixar_do_github.bat troca os arquivos por baixo e a
proxima requisicao ja ve os novos.

Rodar (servidor.bat faz isto):
    .venv\\Scripts\\python.exe -m uvicorn servidor.app:app --host 0.0.0.0 --port 8000
"""

import json
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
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

RAIZ = Path(__file__).resolve().parent.parent
WEB = RAIZ / "web"

# So estes nomes viram arquivo: nada de /api/../../.env.
ABAS = ("meta", "jogos", "destaques", "resultados", "revisao", "desempenho")

# Os dados mudam duas vezes por dia, por baixo do servidor. Sem isto o
# navegador guardaria a versao velha; com isto ele pergunta sempre, e o
# ETag faz a resposta ser vazia (304) quando nada mudou.
SEM_GUARDAR = {"Cache-Control": "no-cache"}

app = FastAPI(title="Futebol Gols", docs_url="/api/docs", redoc_url=None)


def _pasta_dados():
    return Path(opcoes.PASTA_DADOS)


@app.get("/api/ao-vivo")
def ao_vivo():
    """O estado dos jogos em andamento, do arquivo que o monitor reescreve."""
    arquivo = Path(opcoes.ARQUIVO_AO_VIVO)
    if not arquivo.exists():
        return JSONResponse({"jogos": []}, headers=SEM_GUARDAR)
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
