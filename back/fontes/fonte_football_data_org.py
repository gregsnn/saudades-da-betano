"""
Acesso a football-data.org.

A fonte principal do projeto: treze competicoes no plano gratuito, dez
requisicoes por minuto, e o calendario vindo junto com o historico de cada
temporada - o que economiza uma chamada por competicao.

Tudo que fala com aquela API esta aqui, e nada mais fala com ela. Trocar de
fonte, ou acrescentar uma terceira, e mexer neste arquivo e em mais nenhum.

A cota e o recurso escasso. Uma execucao inteira custa por volta de dezessete
requisicoes, e o limite do plano gratuito e baixo o bastante para que uma
coleta mal feita queime o dia. Por isso temporada passada fica em cache no
disco e nunca e rebaixada.
"""

import json
import logging
import time
from collections import deque
from datetime import UTC, datetime, timedelta

import requests

from fontes.contratos import Partida, validos
from nucleo import opcoes

log = logging.getLogger(__name__)

ENDERECO = "https://api.football-data.org/v4"

CODIGOS_CONHECIDOS = {
    "PL", "ELC", "PD", "SA", "BL1", "FL1", "DED", "PPL",
    "BSA", "CL", "CLI", "EC", "WC",
}

sessao = requests.Session()
if opcoes.CHAVE_DA_API:
    sessao.headers.update({"X-Auth-Token": opcoes.CHAVE_DA_API})


def exigir_chave():
    """
    Interrompe cedo se a chave nao estiver configurada.

    Fica numa funcao, e nao no topo do modulo, para que os testes possam
    importar daqui sem precisar de chave nenhuma.
    """
    if not opcoes.CHAVE_DA_API:
        raise SystemExit(
            "FOOTBALL_DATA_API_KEY nao configurada. Crie a variavel no arquivo .env."
        )

# --------------------------------------------------------------------------
# Acesso a API
# --------------------------------------------------------------------------


class ControleDeRitmo:
    """
    Segura as chamadas para nao estourar o limite por minuto do plano.

    Guarda o instante de cada requisicao dos ultimos sessenta segundos. Se
    ja houver o limite dentro da janela, espera ate a mais antiga sair dela.
    E preferivel esperar alguns segundos a levar um bloqueio da API, que
    custa a execucao inteira.
    """

    def __init__(self, por_minuto):
        self.por_minuto = max(1, por_minuto)
        self.instantes: deque[float] = deque()
        self.total = 0

    def aguardar_a_vez(self):
        agora = time.monotonic()
        while self.instantes and agora - self.instantes[0] > 60:
            self.instantes.popleft()

        if len(self.instantes) >= self.por_minuto:
            espera = 60 - (agora - self.instantes[0]) + 0.2
            if espera > 0:
                log.warning(f"  [limite de requisições] aguardando {espera:.0f}s...")
                time.sleep(espera)
            while self.instantes and time.monotonic() - self.instantes[0] > 60:
                self.instantes.popleft()

        self.instantes.append(time.monotonic())
        self.total += 1


ritmo = ControleDeRitmo(opcoes.REQUISICOES_POR_MINUTO)


class ErroQueInterrompeTudo(RuntimeError):
    """Invalida a execucao inteira: a chave."""


class ErroDeCota(RuntimeError):
    """
    A API continuou respondendo 429 depois de esperar. So perde a competicao
    desta vez: ate 23/12/2026 derrubava a execucao inteira, com doze ligas ja
    baixadas.
    """


class ErroDeUmaCompeticao(RuntimeError):
    """Restrito a uma competicao. As demais continuam."""


# Sem a API dizer quanto falta, a janela dela e de um minuto.
ESPERA_PADRAO = 60.0
ESPERA_MAXIMA = 70.0


def _espera_pedida(resposta):
    """Os segundos que faltam para a janela virar, como a propria resposta diz."""
    cabecalho = resposta.headers.get("Retry-After") or resposta.headers.get(
        "X-RequestCounter-Reset"
    )
    try:
        espera = float(cabecalho) if cabecalho else ESPERA_PADRAO
    except ValueError:
        espera = ESPERA_PADRAO
    return min(max(espera, 1.0), ESPERA_MAXIMA)


def buscar(caminho, filtros=None, repeticoes=1):
    """
    Uma requisicao a API, ja respeitando o ritmo e traduzindo os erros.

    Os erros vem separados de proposito: o que derruba a execucao inteira
    (a chave) e o que so afeta uma competicao (403, 404, cota). Assim uma liga
    fora do plano nao leva as outras doze junto.
    """
    ritmo.aguardar_a_vez()
    resposta = sessao.get(ENDERECO + caminho, params=filtros or {}, timeout=30)

    if resposta.status_code == 429:
        if repeticoes > 0:
            espera = _espera_pedida(resposta)
            log.warning(f"  [429] aguardando {espera:.0f}s e repetindo...")
            time.sleep(espera + 0.5)
            return buscar(caminho, filtros, repeticoes - 1)
        raise ErroDeCota("429: a API segue pedindo para esperar")
    # A chave errada volta 400 com "Your API token is invalid".
    if resposta.status_code == 401 or (
        resposta.status_code == 400 and "token" in resposta.text.lower()
    ):
        raise ErroQueInterrompeTudo(
            "Chave ausente ou invalida. Confira FOOTBALL_DATA_API_KEY no .env."
        )
    if resposta.status_code == 403:
        raise ErroDeUmaCompeticao(
            "403: fora do plano desta chave. Temporadas passadas e algumas "
            "competicoes exigem assinatura."
        )
    if resposta.status_code == 404:
        raise ErroDeUmaCompeticao(
            "404: competicao inexistente para esta chave. Use o codigo da "
            "football-data.org (PL, PD, SA, BL1, FL1, BSA...), nao o ID "
            "numerico de outras APIs."
        )
    resposta.raise_for_status()
    return resposta.json()


# --------------------------------------------------------------------------
# Entrada
# --------------------------------------------------------------------------


def avisar_codigo_desconhecido(codigo):
    """Avisa na leitura do arquivo, antes de gastar requisicao."""
    if codigo in CODIGOS_CONHECIDOS or (codigo.isdigit() and len(codigo) == 4):
        return
    log.warning(
        f"[AVISO] '{codigo}' nao consta nos codigos do plano Free "
        f"({', '.join(sorted(CODIGOS_CONHECIDOS))}). A consulta deve voltar 404."
    )


def ler_competicoes_escolhidas():
    """
    Le config/ligas_football_data.txt. Aceita "PL" ou "PL:2026"
    (codigo:temporada).
    """
    if not opcoes.ARQUIVO_DE_LIGAS.exists():
        raise SystemExit(
            f"{opcoes.ARQUIVO_DE_LIGAS} nao encontrado. Crie-o com os IDs das ligas."
        )

    escolhidas = []
    for linha_crua in opcoes.ARQUIVO_DE_LIGAS.read_text(
        encoding="utf-8"
    ).splitlines():
        linha = linha_crua.split("#", 1)[0].strip()
        if not linha:
            continue

        if ":" in linha:
            codigo, temporada = (parte.strip() for parte in linha.split(":", 1))
            if codigo and temporada.isdigit():
                codigo = codigo.upper()
                avisar_codigo_desconhecido(codigo)
                escolhidas.append((codigo, int(temporada)))
                continue
            log.warning(
                f"[AVISO] linha ignorada em {opcoes.ARQUIVO_DE_LIGAS}: "
                f"{linha_crua.strip()}"
            )
            continue

        codigo = linha.upper()
        avisar_codigo_desconhecido(codigo)
        escolhidas.append((codigo, opcoes.TEMPORADA_ATUAL))

    if not escolhidas:
        raise SystemExit(
            f"{opcoes.ARQUIVO_DE_LIGAS} nao possui nenhum código válido."
        )

    return escolhidas


# A temporada em andamento guardada vale no maximo isto, mesmo sem jogo:
# e o que pega jogo remarcado e calendario novo (mata-mata sorteado).
REVALIDAR_A_TEMPORADA_ATUAL = timedelta(hours=24)

# Status de jogo que ainda pode mudar. Jogo encerrado, adiado ou cancelado
# nao muda mais de uma execucao para a outra.
AINDA_PODE_MUDAR = frozenset({"SCHEDULED", "TIMED", "IN_PLAY", "PAUSED", "LIVE"})


def temporada_atual_ainda_vale(resposta, guardada_em, agora):
    """
    A copia da temporada em andamento serve, sem pedir de novo?

    Serve se tem menos de 24 horas e nenhum jogo dela comecou (ou deveria
    ter comecado) desde entao - nenhum jogo ainda "por jogar" ou "rolando"
    com horario ja passado. Com o pipeline de 3 em 3 horas, isto poupa a
    maioria dos pedidos: de madrugada, em data FIFA e em torneio que ja
    acabou (a Copa, a Eurocopa), nada mudou desde a execucao anterior - e a
    cota gratuita (10 pedidos por minuto) fazia cada execucao esperar quase
    dois minutos parada.
    """
    if agora - guardada_em > REVALIDAR_A_TEMPORADA_ATUAL:
        return False
    for partida in resposta.get("matches", []):
        if partida.get("status") not in AINDA_PODE_MUDAR:
            continue
        quando = datetime.fromisoformat(partida["utcDate"].replace("Z", "+00:00"))
        if quando <= agora:
            return False
    return True


def buscar_temporada(codigo, temporada, pode_ficar_em_cache):
    """
    Partidas de uma temporada (_temporada_guardada_ou_buscada), cada uma
    conferida pelo contrato (fontes/contratos.Partida).
    """
    resposta, do_cache = _temporada_guardada_ou_buscada(codigo, temporada,
                                                        pode_ficar_em_cache)
    partidas = resposta.get("matches") or []
    validas = validos(partidas, Partida, f"football-data.org {codigo} {temporada}")
    if len(validas) != len(partidas):
        resposta = {**resposta, "matches": validas}
    return resposta, do_cache


def _temporada_guardada_ou_buscada(codigo, temporada, pode_ficar_em_cache):
    """
    Partidas encerradas de uma temporada, do disco quando possivel.

    As temporadas anteriores ja acabaram: ficam em disco para sempre. A
    corrente tambem fica guardada, mas so e reaproveitada enquanto nenhum
    jogo dela pode ter mudado (temporada_atual_ainda_vale).

    Uma temporada passada que devolve 404 tambem fica em cache - vazia, mas
    em cache. Torneio de selecao (Copa do Mundo, Eurocopa) so acontece de 4
    em 4 anos: sem isto, `SEASONS_BACK` faz toda execucao pagar de novo a
    mesma requisicao fadada a falhar, para sempre. A temporada corrente
    segue sem essa rede de protecao de proposito - um 404 nela costuma ser
    codigo errado em config/ligas_football_data.txt, e essa falha deve
    continuar aparecendo.
    """
    destino = opcoes.CACHE_DA_API / f"{codigo}_{temporada}.json"
    atual = opcoes.CACHE_DA_API / f"{codigo}_{temporada}_em_andamento.json"

    if pode_ficar_em_cache and destino.exists():
        return json.loads(destino.read_text(encoding="utf-8")), True

    if not pode_ficar_em_cache and atual.exists():
        guardada = json.loads(atual.read_text(encoding="utf-8"))
        guardada_em = datetime.fromtimestamp(atual.stat().st_mtime, UTC)
        if temporada_atual_ainda_vale(guardada, guardada_em, datetime.now(UTC)):
            return guardada, True

    # Temporada passada: so interessam os jogos encerrados, e guardar so eles
    # deixa o cache menor. Temporada atual: vem tudo, porque e dai que sai o
    # calendario dos proximos jogos.
    filtros = {"season": temporada}
    if pode_ficar_em_cache:
        filtros["status"] = "FINISHED"

    try:
        resposta = buscar(f"/competitions/{codigo}/matches", filtros, repeticoes=3)
    except ErroDeUmaCompeticao:
        if not pode_ficar_em_cache:
            raise
        resposta = {"matches": []}
        opcoes.CACHE_DA_API.mkdir(parents=True, exist_ok=True)
        destino.write_text(
            json.dumps(resposta, ensure_ascii=False), encoding="utf-8"
        )
        return resposta, False

    opcoes.CACHE_DA_API.mkdir(parents=True, exist_ok=True)
    (destino if pode_ficar_em_cache else atual).write_text(
        json.dumps(resposta, ensure_ascii=False), encoding="utf-8"
    )
    return resposta, False


# As competicoes que esta execucao serviu de uma copia antiga.
copias_antigas: list = []

# Jogo que devia ter acabado ha este tempo e segue "por jogar" numa copia
# antiga: nao e um proximo jogo, e so falta de noticia.
SEM_NOTICIA = timedelta(hours=3)


def temporada_guardada(codigo, temporada, agora=None):
    """
    A ultima copia boa da temporada em andamento, com qualquer idade, ou None.
    So para quando ninguem responde: melhor o dado de ontem do que nenhum.
    """
    atual = opcoes.CACHE_DA_API / f"{codigo}_{temporada}_em_andamento.json"
    try:
        guardada = json.loads(atual.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    limite = (agora or datetime.now(UTC)) - SEM_NOTICIA
    guardada["matches"] = [
        p for p in guardada.get("matches") or []
        if p.get("status") not in AINDA_PODE_MUDAR
        or datetime.fromisoformat(p["utcDate"].replace("Z", "+00:00")) > limite
    ]
    copias_antigas.append(codigo)
    return guardada


# Jogo que nao vai acontecer (ou nao terminou) na data marcada: cancelado,
# adiado, suspenso. Os mesmos status de modelo.acompanhamento.FORA_DE_JOGO
# (o FotMob chega nesses nomes por fonte_fotmob.jogos._status).
FORA_DE_JOGO = frozenset({"POSTPONED", "SUSPENDED", "CANCELLED"})
# Ate quantos dias depois da data marcada um jogo fora de jogo ainda
# interessa: o bilhete dele e do dia, e a conferencia olha poucos dias.
DIAS_FORA_DE_JOGO = 7


def fora_de_jogo_recente(partida, agora=None):
    """Cancelado, adiado ou suspenso, marcado para os ultimos dias ou os proximos."""
    if partida.get("status") not in FORA_DE_JOGO:
        return False
    quando = datetime.fromisoformat(str(partida["utcDate"]).replace("Z", "+00:00"))
    agora = agora or datetime.now(UTC)
    return (agora - timedelta(days=DIAS_FORA_DE_JOGO) <= quando
            <= agora + timedelta(days=DIAS_FORA_DE_JOGO))


def esta_dentro_da_janela(partida, dias):
    """
    Jogo ainda por acontecer, dentro do horizonte pedido.

    O endpoint global /matches ignora o dateTo neste plano - peca a janela
    que pedir, ele devolve so o dia de hoje. O calendario util vem junto com
    a temporada de cada competicao, que ja baixamos para o historico.
    """
    if partida.get("status") not in ("TIMED", "SCHEDULED"):
        return False
    quando = datetime.fromisoformat(
        partida["utcDate"].replace("Z", "+00:00")
    )
    return quando <= datetime.now(UTC) + timedelta(days=dias)
