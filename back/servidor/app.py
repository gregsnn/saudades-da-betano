"""
O servidor do painel: entrega os dados e a tela nova.

    /                 a tela (painel/, React + TypeScript), ja compilada em
                      front/dist
    /api/<aba>        os dados de cada aba, como o pipeline gravou em dados/,
                      comprimidos e com ETag (304 quando nao mudou)
    /api/jogos        a lista dos proximos jogos, so o que o card fechado
                      mostra (saida/contrato.CAMPOS_DA_LISTA)
    /api/jogos/<id>   um deles inteiro, quando o card abre
    /api/telemetria   POST: um erro ou uma medida da tela; GET: o resumo
                      das ultimas 24 horas (servidor/telemetria.py)
    /api/ao-vivo      os jogos de hoje com a chance de agora (servidor/ao_vivo.py)
    /api/cotacao/<id> a cotacao da casa contra a chance do bilhete
    /api/palpites/<id> o que da para escolher num jogo, para montar um bilhete
    /api/bilhetes     POST: guarda o bilhete montado (/previa so faz a conta);
                      DELETE /<id>: apaga um feito a mao que nao comecou
    /saude            se o servidor esta de pe e de onde le os dados

Le a pasta dados/ da raiz do projeto, que o atualizar.py grava.

O ao vivo e calculado aqui mesmo, quando alguem abre a aba. Com
SENHA_DO_PAINEL definida, tudo (menos /saude) pede senha: e o que protege o
painel aberto para a rede de casa.

Quem sobe e a central (back/central.py). So o servidor, da raiz do projeto:
    uvicorn servidor.app:app --app-dir back --port 8000
"""

import base64
import gzip
import hashlib
import hmac
import json
import logging
import mimetypes
import os
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

from fastapi import Body, FastAPI, HTTPException, Query, Request
from fastapi import Path as CaminhoDaRota
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from casos import bilhete_a_mao, bilhetes
from casos.ao_vivo import para_a_tela
from modelo.bilhetes import a_mao, comparar_cotacao, pronto_para_a_tela
from nucleo import opcoes, registro
from saida import dados_json
from saida.contrato import CAMPOS_DA_LISTA, PedidoDeBilhete
from servidor import escudos, observabilidade, seguranca, telemetria
from servidor import jogo as jogo_encerrado
from servidor.ao_vivo import (
    AoVivoSobDemanda,
    DetalhesDaBsd,
)

# Sem isto o manifesto sairia como texto, e o navegador nao o reconhece.
mimetypes.add_type("application/manifest+json", ".webmanifest")

# A tela compilada (cd front && npm run build). O instalar.bat faz isso.
TELA = opcoes.RAIZ / "front" / "dist"

# So estes nomes viram arquivo: nada de /api/../../.env.
ABAS = (
    "meta", "jogos", "resultados", "revisao", "desempenho", "bilhetes",
)

# Os dados mudam duas vezes por dia, por baixo do servidor. Sem isto o
# navegador guardaria a versao velha; com isto ele pergunta sempre, e o
# ETag faz a resposta ser vazia (304) quando nada mudou.
SEM_GUARDAR = {"Cache-Control": "no-cache"}

# O log das camadas (ao vivo, telemetria) no terminal.
registro.configurar()

log = logging.getLogger(__name__)

app = FastAPI(title="Futebol Gols", docs_url="/api/docs", redoc_url=None)
# Os rastros de cada pedido, quando o servico tem para onde manda-los.
observabilidade.ligar(app)
# Tudo comprimido para quem aceita (o navegador sempre aceita): JSON e
# JavaScript encolhem 6 a 10 vezes. As abas ja vem comprimidas de
# _comprimido, e o middleware nao comprime de novo o que ja tem
# Content-Encoding.
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=6)
ao_vivo_sob_demanda = AoVivoSobDemanda()
detalhes_da_bsd = DetalhesDaBsd()

# Sem senha nenhuma: a saude e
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


tentativas = seguranca.LimiteDeTentativas()


def _barrar(request, senha):
    """
    A resposta de recusa (401, ou 429 se o endereco errou demais), ou None
    se pode passar. So conta erro quem mandou uma senha: o primeiro pedido
    de toda visita vem sem nenhuma, e e o 401 que faz o navegador pedir.
    """
    endereco = seguranca.endereco_de(request)
    espera = tentativas.bloqueado(endereco)
    if espera:
        return Response("Tentativas demais. Espere alguns minutos.", status_code=429,
                        headers={"Retry-After": str(espera)})
    cabecalho = request.headers.get("authorization", "")
    if _senha_confere(cabecalho, senha):
        tentativas.acertou(endereco)
        return None
    if cabecalho:
        tentativas.errou(endereco)
    return Response(
        "Senha do painel", status_code=401,
        headers={"WWW-Authenticate": 'Basic realm="Futebol Gols", charset="UTF-8"'},
    )


@app.middleware("http")
async def porteiro(request: Request, seguir):
    senha = os.getenv("SENHA_DO_PAINEL")
    recusa = (_barrar(request, senha)
              if senha and request.url.path not in LIVRES else None)
    resposta = recusa or await seguir(request)
    seguranca.proteger(request.url.path, resposta.headers)
    return resposta


@app.get("/saude")
def saude():
    # "tela": a tela compilada existe. "dados": quando foram feitos.
    return {"ok": True, "tela": (TELA / "index.html").exists(),
            "dados": _dados_de()}


def _dados_de():
    try:
        meta = json.loads((_pasta_dados() / "meta.json").read_text(encoding="utf-8"))
        return meta.get("atualizado_em")
    except (OSError, ValueError, AttributeError):
        return None


def _pasta_dados():
    return Path(opcoes.PASTA_DADOS)


@app.get("/api/ao-vivo")
def ao_vivo():
    """Os jogos de hoje com a chance de agora (servidor/ao_vivo.py)."""
    retrato = ao_vivo_sob_demanda.retrato()
    # Lances e estatisticas da BSD por cima; e, com eles, cada mercado
    # conferido e o estado de agora dos bilhetes.
    completo = detalhes_da_bsd.completar(retrato)
    pronto = para_a_tela(completo, _bilhetes_guardados(), datetime.now(UTC))
    return JSONResponse(pronto, headers=SEM_GUARDAR)


# Os bilhetes do bilhetes.json, lidos uma vez por versao do arquivo (ele muda
# quando o pipeline roda; o ao vivo e pedido a cada 30 s).
_bilhetes_lidos: dict[tuple, list] = {}


def _bilhetes_guardados():
    arquivo = _pasta_dados() / "bilhetes.json"
    if not arquivo.exists():
        return []
    versao = _versao(arquivo)
    if versao not in _bilhetes_lidos:
        try:
            bruto = bilhetes_de_antes_completos(arquivo.read_bytes())
            lidos = json.loads(bruto).get("bilhetes", [])
        except (ValueError, KeyError, AttributeError, TypeError, OSError) as erro:
            # Arquivo ilegivel (cortado, vazio): o ao vivo segue sem os estados
            # dos bilhetes, em vez de dar 500 em quem so quer o placar.
            log.warning(f"  (ao vivo: bilhetes.json ilegivel, sigo sem ele: {erro})")
            lidos = []        # guardado por versao: nao relê o quebrado a cada 10 s
        _bilhetes_lidos.clear()
        _bilhetes_lidos[versao] = lidos
    return _bilhetes_lidos[versao]


def bilhetes_de_antes_completos(bruto):
    """
    O bilhetes.json gravado antes de 29/09/2026 nao tem o que a tela passou a
    receber pronto (id, selo, estado, passos) e o gravado antes de 11/10/2026
    nao tem a banca de cada bilhete (estado.colocado e voltou): completa na
    hora, ate o pipeline gravar o novo. Do novo em diante, os bytes passam
    intactos.
    """
    arquivo = json.loads(bruto)
    bilhetes = arquivo.get("bilhetes") or []
    if all("colocado" in (b.get("estado") or {}) for b in bilhetes):
        return bruto
    agora = datetime.now(UTC)
    for b in bilhetes:
        pronto_para_a_tela(b, agora)
    return json.dumps(arquivo, ensure_ascii=False).encode()


# O escudo pelo proprio servidor, para a foto do bilhete (servidor/escudos.py).
# Guardado no navegador por 30 dias: escudo nao muda. Um SVG nunca roda
# script daqui (a politica dele nao deixa nada).
@app.get("/api/escudo")
def escudo(url: str):
    try:
        conteudo, tipo = escudos.escudo(url)
    except escudos.EscudoRecusado as erro:
        raise HTTPException(400, str(erro)) from erro
    except LookupError as erro:
        raise HTTPException(502, str(erro)) from erro
    cabecalhos = {"Cache-Control": "public, max-age=2592000"}
    if tipo == "image/svg+xml":
        cabecalhos["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'unsafe-inline'")
    return Response(conteudo, media_type=tipo, headers=cabecalhos)


# O maior inteiro do SQLite: um id maior estourava la dentro (erro 500 em vez de 404).
IdDoJogo = Annotated[int, CaminhoDaRota(ge=0, le=2**63 - 1)]


@app.get("/api/jogo/{fixture_id}")
def jogo(fixture_id: IdDoJogo):
    """Um jogo inteiro, do banco: previsao, mercados conferidos, antes e depois."""
    dados = jogo_encerrado.jogo(opcoes.BANCO, fixture_id)
    if dados is None:
        raise HTTPException(404, f"o banco não conhece o jogo {fixture_id}")
    return JSONResponse(dados, headers=SEM_GUARDAR)


# Cada arquivo de aba, comprimido uma vez por versao (caminho, data, tamanho)
# e guardado: o jogos.json tem 6 MB, e comprimir a cada pedido gastaria CPU
# a toa. A etiqueta (ETag) e o hash do conteudo: o navegador
# pergunta "mudou?" e, se nao, recebe 304 sem corpo.
_comprimidos: dict[tuple, tuple[bytes, str]] = {}
_trava_compressao = threading.Lock()


def _versao(arquivo):
    info = arquivo.stat()
    return (str(arquivo), info.st_mtime_ns, info.st_size)


def _etiqueta(bruto):
    return '"' + hashlib.sha1(bruto, usedforsecurity=False).hexdigest()[:16] + '"'


def _comprimido(arquivo):
    """O arquivo comprimido e a etiqueta dele, guardados ate ele mudar."""
    versao = _versao(arquivo)
    with _trava_compressao:
        if versao not in _comprimidos:
            bruto = arquivo.read_bytes()
            if arquivo.name == "bilhetes.json":
                bruto = bilhetes_de_antes_completos(bruto)
            for velha in [v for v in _comprimidos if v[0] == versao[0]]:
                del _comprimidos[velha]
            _comprimidos[versao] = (gzip.compress(bruto, mtime=0), _etiqueta(bruto))
        return _comprimidos[versao]


def _arquivo_da_aba(aba):
    if aba not in ABAS:
        raise HTTPException(404, f"não existe a aba {aba!r}")
    arquivo = _pasta_dados() / f"{aba}.json"
    if not arquivo.exists():
        raise HTTPException(
            404,
            f"{arquivo.name} ainda não existe: o pipeline ainda não rodou "
            "(veja log_atualizar.txt)",
        )
    return arquivo


def _responder(request, corpo, etiqueta):
    """A resposta comprimida, ou 304 se o navegador ja tem esta versao."""
    cabecalhos = {**SEM_GUARDAR, "ETag": etiqueta, "Vary": "Accept-Encoding"}
    if request.headers.get("if-none-match") == etiqueta:
        return Response(status_code=304, headers=cabecalhos)
    if "gzip" not in request.headers.get("accept-encoding", ""):
        return Response(gzip.decompress(corpo), media_type="application/json",
                        headers=cabecalhos)
    return Response(corpo, media_type="application/json",
                    headers={**cabecalhos, "Content-Encoding": "gzip"})


# O jogos.json, por versao: a lista comprimida e cada jogo inteiro em bytes
# (uns 6 MB; o arquivo lido como objetos Python passaria de 50).
_jogos: dict[str, Any] = {"versao": None}


def _jogos_da_versao():
    arquivo = _arquivo_da_aba("jogos")
    versao = _versao(arquivo)
    with _trava_compressao:
        if _jogos["versao"] != versao:
            jogos = json.loads(arquivo.read_bytes())

            def em_bytes(valor):
                return json.dumps(valor, ensure_ascii=False,
                                  separators=(",", ":")).encode()

            lista = em_bytes([{c: j[c] for c in CAMPOS_DA_LISTA if c in j}
                              for j in jogos])
            _jogos.update(
                versao=versao,
                lista=(gzip.compress(lista, mtime=0), _etiqueta(lista)),
                por_id={j["fixture_id"]: em_bytes(j) for j in jogos},
            )
        return _jogos


@app.get("/api/jogos")
def lista_de_jogos(request: Request):
    """Os proximos jogos, so com o que o card fechado mostra (CAMPOS_DA_LISTA)."""
    return _responder(request, *_jogos_da_versao()["lista"])


@app.get("/api/jogos/{fixture_id}")
def jogo_inteiro(fixture_id: IdDoJogo):
    """Um jogo de jogos.json com tudo: o card aberto (intervalos, forma, extras...)."""
    jogo = _jogos_da_versao()["por_id"].get(fixture_id)
    if jogo is None:
        raise HTTPException(404, f"o jogo {fixture_id} não está nos próximos jogos")
    return Response(jogo, media_type="application/json", headers=SEM_GUARDAR)


# 10 mil: acima disso nenhuma casa paga, e e erro de digitacao.
Cotacao = Annotated[float | None, Query(gt=1, le=10_000, allow_inf_nan=False)]


@app.get("/api/cotacao/{bilhete_id}")
def cotacao_da_casa(bilhete_id: str, cotacao: Cotacao = None):
    """Um bilhete que aguarda contra a cotacao da casa (modelo/bilhetes/cotacao.py)."""
    bilhete = next((b for b in _bilhetes_guardados() if b["id"] == bilhete_id), None)
    if bilhete is None:
        raise HTTPException(404, "esse bilhete não está mais no painel")
    jogos = _jogos_pedidos(s["fixture_id"] for s in bilhete["selecoes"])
    return JSONResponse(comparar_cotacao(bilhete, jogos, datetime.now(UTC), cotacao),
                        headers=SEM_GUARDAR)


def _jogos_pedidos(ids):
    """fixture_id -> o jogo inteiro, dos que ainda estao no jogos.json."""
    por_id = _jogos_da_versao()["por_id"]
    return {i: json.loads(por_id[i]) for i in set(ids) if i in por_id}


@app.get("/api/palpites/{fixture_id}")
def palpites_do_jogo(fixture_id: IdDoJogo):
    """O que da para escolher num jogo, com a chance de cada um."""
    jogo = _jogos_pedidos([fixture_id]).get(fixture_id)
    if jogo is None:
        raise HTTPException(404, "esse jogo não está mais nos próximos jogos")
    return JSONResponse({"grupos": a_mao.palpites(jogo)}, headers=SEM_GUARDAR)


@app.exception_handler(a_mao.EscolhaInvalida)
async def _bilhete_recusado(_request: Request, erro: a_mao.EscolhaInvalida):
    return JSONResponse({"detail": str(erro)}, status_code=409)


def _montado(pedido):
    escolhas = [(p.fixture_id, p.chave) for p in pedido.palpites]
    return a_mao.montar(escolhas, _jogos_pedidos(f for f, _ in escolhas),
                        datetime.now(UTC), pedido.nome)


def _regravar_bilhetes():
    """O bilhetes.json com o que acabou de mudar, sem esperar o pipeline."""
    try:
        dados_json._escrever(_pasta_dados(), "bilhetes.json", bilhetes.montar_arquivo())
    except Exception as erro:
        # O bilhete ja esta no banco: a proxima atualizacao o mostra.
        log.warning(f"  (bilhete no banco, mas sem regravar o bilhetes.json: {erro})")


@app.post("/api/bilhetes/previa")
def previa_do_bilhete(pedido: PedidoDeBilhete):
    dia, bilhete = _montado(pedido)
    chance = a_mao.chance_de(bilhete)
    return {"dia": dia, "chance": chance, "cotacao": 1 / chance,
            "falta": a_mao.falta(bilhete)}


@app.post("/api/bilhetes", status_code=201)
def guardar_bilhete(pedido: PedidoDeBilhete):
    dia, bilhete = _montado(pedido)
    bilhete_id = bilhete_a_mao.guardar(opcoes.BANCO, dia, bilhete)
    _regravar_bilhetes()
    return {"id": bilhete_id, "dia": dia}


@app.delete("/api/bilhetes/{bilhete_id}", status_code=204)
def apagar_bilhete(bilhete_id: str):
    bilhete_a_mao.apagar(opcoes.BANCO, bilhete_id, datetime.now(UTC))
    _regravar_bilhetes()


@app.exception_handler(RequestValidationError)
async def _pedido_recusado(_request: Request, erro: RequestValidationError):
    """
    O 422 sem o valor recebido: com `1e999` no corpo (infinito) o FastAPI
    devolvia o valor dentro do erro e nao conseguia escreve-lo em JSON (500).
    """
    return JSONResponse(
        {"detail": [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]}
                    for e in erro.errors()]},
        status_code=422,
    )


@app.post("/api/telemetria", status_code=204)
def receber_telemetria(
    evento: Annotated[telemetria.Erro | telemetria.Medida, Body(discriminator="tipo")],
):
    telemetria.registrar(evento)


@app.get("/api/telemetria")
def resumo_da_telemetria():
    return JSONResponse(telemetria.resumo(), headers=SEM_GUARDAR)


@app.get("/api/{aba}")
def dados_da_aba(aba: str, request: Request):
    return _responder(request, *_comprimido(_arquivo_da_aba(aba)))


class Tela(StaticFiles):
    """
    Os arquivos da tela. Os de front/dist/assets tem o hash do conteudo no
    nome (index-Bsvblbyi.js): mudou o conteudo, muda o nome - entao podem
    ficar guardados no navegador para sempre. O resto (o index.html, que
    aponta para eles) vai com "confira antes de usar": senao o navegador
    seguiria abrindo a versao velha depois de uma publicacao.
    """

    async def __call__(self, scope, receive, send):
        # Sem a tela compilada (o front/dist nao existe antes do
        # npm run build), o Starlette levantaria erro no primeiro pedido.
        # A API segue de pe; o resto responde "nao encontrado".
        if self.directory is None or not Path(self.directory).is_dir():
            await Response("Tela não compilada", status_code=404)(scope, receive, send)
            return
        await super().__call__(scope, receive, send)

    def file_response(self, full_path, stat_result, scope, status_code=200):
        resposta = super().file_response(full_path, stat_result, scope, status_code)
        if Path(full_path).parent.name == "assets":
            resposta.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            resposta.headers["Cache-Control"] = "no-cache"
        return resposta


# Por ultimo: o que nao for /api nem /saude e arquivo da tela. check_dir
# desligado: sem o build (nos testes do Python, por exemplo), a API continua
# de pe.
app.mount("/", Tela(directory=TELA, html=True, check_dir=False), name="tela")
