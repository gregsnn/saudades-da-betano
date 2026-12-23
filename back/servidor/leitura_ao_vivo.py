"""
A leitura do ao vivo: busca os jogos de hoje (football-data.org e BSD),
atualiza o acompanhamento (modelo.acompanhamento: saiu gol, intervalo,
fim) e diz quando ler de novo. Quem chama e o servidor, quando alguem abre
a aba (servidor/ao_vivo.py); o estado do dia fica num arquivo, para o
servidor poder ser reiniciado sem perder o que ja viu.

Ate 29/09/2026 isto era o acompanhar.py, um monitor que rodava no PC o dia
inteiro; o PC saiu do projeto e ficou so a parte que o servidor usa.

So acompanha jogo que o painel previu: sem os gols esperados de antes do
jogo, nao ha chance para recalcular.
"""

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

import banco
from fontes import fonte_bsd as bsd
from fontes import fonte_football_data_org as api
from modelo.acompanhamento import ANTES, Acompanhamento
from nucleo import opcoes
from servidor.cota_da_bsd import COTA
from servidor.placar_ao_vivo import PLACAR

log = logging.getLogger(__name__)

# Fora de jogo, a maior soneca entre duas leituras. Horario de inicio muda
# (jogo adiado em cima da hora), entao nao da para dormir ate o fim do dia.
SONECA_MAXIMA = timedelta(minutes=30)

# Quanto antes do inicio marcado a leitura volta a ler a cada minuto.
ANTECEDENCIA = timedelta(minutes=3)

# Jogo que passou disto do horario sem nunca mudar de status foi adiado sem
# a API avisar. Sem este corte, o servidor ficaria lendo a cada minuto ate
# meia-noite esperando um jogo que nao vai acontecer.
ESPERA_MAXIMA_PELO_INICIO = timedelta(hours=3)


def ler_estado(caminho, hoje):
    """O estado salvo, se for do mesmo dia. De outro dia, comeca do zero."""
    caminho = Path(caminho)
    if not caminho.exists():
        return Acompanhamento()
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Acompanhamento()
    if dados.get("dia") != hoje:
        return Acompanhamento()
    return Acompanhamento.de_dict(dados)


def gravar_estado(caminho, acompanhamento, hoje):
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(
        json.dumps({"dia": hoje, **acompanhamento.para_dict()}, ensure_ascii=False),
        encoding="utf-8",
    )


def proxima_leitura(acompanhamento, partidas, agora):
    """
    Quando ler de novo, ou None se o dia acabou.

    Jogo rolando: daqui a um intervalo. Nenhum rolando, mas algum ainda por
    comecar: perto do inicio dele, sem passar da soneca maxima. Todos
    encerrados (ou nenhum jogo previsto hoje): acabou.
    """
    intervalo = timedelta(seconds=opcoes.INTERVALO_AO_VIVO)
    if acompanhamento.em_andamento():
        return agora + intervalo

    acompanhados = {int(i) for i in acompanhamento.jogos}
    por_comecar = [
        inicio
        for p in partidas
        if p["id"] in acompanhados and p.get("status") in ANTES
        for inicio in [datetime.fromisoformat(p["utcDate"].replace("Z", "+00:00"))]
        if inicio > agora - ESPERA_MAXIMA_PELO_INICIO
    ]
    if not por_comecar:
        return None

    primeiro = min(por_comecar) - ANTECEDENCIA
    if primeiro <= agora:
        return agora + intervalo
    return min(primeiro, agora + SONECA_MAXIMA)


def contar(estado, evento):
    """Uma linha no log por evento: e o que o ao vivo diz sozinho."""
    chances = evento.get("chances") or {}
    casa, fora = evento["placar"]
    placar = f"{estado['casa']} {casa} x {fora} {estado['fora']}"
    minuto = f" {evento['minuto']}" if evento["minuto"] else ""

    def pct(chave):
        valor = chances.get(chave)
        return "-" if valor is None else f"{valor:.0%}"

    # So as chances que vieram: um evento sem alguma (o fim do jogo, por
    # exemplo) derrubava a leitura inteira do ao vivo por causa do log
    # (28/09/2026).
    resumo = (f"mais de 2.5 {pct('over_2_5')} · ambas {pct('btts')} · "
              f"1X2 {pct('home_win')}/{pct('draw')}/{pct('away_win')}")
    log.info(f"  [{evento['texto']}{minuto}] {placar} | {resumo}")


def _da_bsd(acompanhamento, agora):
    """
    As partidas de hoje das copas e selecoes da BSD, que a
    football-data.org nao conhece. So pergunta nos dias em que o painel
    previu jogo dessas ligas, e para de perguntar quando todos eles
    acabaram: cada leitura gasta da cota do dia.
    """
    ligas = bsd.ler_ligas_escolhidas() + bsd.ler_calendarios()
    de_selecoes = bsd.ler_competicoes_de_selecoes()
    if not bsd.ligada() or not (ligas or de_selecoes):
        return []
    vistos = [
        e for chave, e in acompanhamento.jogos.items()
        if bsd.e_da_bsd(chave)
    ]
    if vistos and all(e["fase"] in ("fim", "adiado") for e in vistos):
        return []
    # Os dias com jogo ainda sem placar no banco, mais o dia de todo jogo
    # que o acompanhamento viu comecar e ainda nao viu acabar. Sem o
    # segundo, um jogo conferido pelo pipeline (placar ja no banco) antes de
    # o ao vivo ver o apito ficava congelado no ultimo minuto visto
    # (26/09/2026, Antigua x Anguilla: 5x0 "aos 47'" duas horas depois).
    dias = set(banco.dias_com_jogo_a_conferir(opcoes.BANCO, bsd.BASE_ID, agora))
    for e in vistos:
        if e["fase"] not in ("fim", "adiado", "antes"):
            dias.add(datetime.fromisoformat(e["inicio"].replace("Z", "+00:00")).date())
    partidas = []
    for dia in sorted(dias):
        # O relogio do placar vai sempre, mas conta na cota do minuto: os
        # lances dos jogos e que esperam a vez (servidor/cota_da_bsd.py).
        COTA.registrar()
        try:
            partidas.extend(bsd.jogos_do_dia(dia, ligas, de_selecoes))
        except bsd.ErroDaBsd as erro:
            log.warning(f"  (BSD fora nesta leitura: {erro})")
    return partidas


def uma_leitura(acompanhamento, agora):
    """
    Busca os jogos de hoje, atualiza o acompanhamento e devolve as partidas
    lidas. A janela padrao da API (hoje e amanha, em UTC) cobre os jogos da
    noite no Brasil, que ja sao madrugada em UTC. As ligas da BSD vem de
    la, pela mesma porta.
    """
    # De ontem a amanha (UTC): o padrao da API e hoje e amanha, e depois da
    # meia-noite UTC (21h em Brasilia) um jogo da noite que comecou "ontem"
    # sumiria da resposta e ficaria congelado no ultimo minuto visto.
    resposta = api.buscar("/matches", {
        "dateFrom": (agora - timedelta(days=1)).date().isoformat(),
        "dateTo": (agora + timedelta(days=1)).date().isoformat(),
    }, repeticoes=0)  # a tela esta esperando: com a cota cheia, fica para a proxima
    return so_o_placar(
        acompanhamento, resposta.get("matches", []) + _da_bsd(acompanhamento, agora),
        agora)


def so_o_placar(acompanhamento, partidas, agora):
    """
    Entre duas leituras completas: as partidas da ultima, com o placar da BSD
    de agora por cima. Um pedido so, para todos os jogos.
    """
    previsoes = banco.previsoes_dos_jogos(
        opcoes.BANCO, [p["id"] for p in partidas]
    )
    # A janela inclui amanha: fica so o que comeca ate 30 horas daqui, e
    # nao o jogo de depois de amanha que casou com o horario UTC.
    limite = agora + timedelta(hours=30)
    partidas = [
        p for p in partidas
        if p["id"] in previsoes
        and datetime.fromisoformat(p["utcDate"].replace("Z", "+00:00")) <= limite
    ]
    partidas = PLACAR.aplicar(partidas, previsoes, agora)
    medias = {
        liga: banco.media_de_gols_da_liga(opcoes.BANCO, liga)
        for liga in {previsoes[p["id"]]["liga"] for p in partidas}
    }
    for estado, evento in acompanhamento.atualizar(partidas, previsoes, medias, agora):
        contar(estado, evento)
    return partidas
