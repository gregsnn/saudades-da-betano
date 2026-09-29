"""
Acompanha os jogos do dia e mantém a aba Ao vivo do painel atualizada.

    .venv\\Scripts\\python.exe acompanhar.py

Uma consulta a API por minuto enquanto houver jogo rolando. A cada leitura,
compara com a anterior (modelo.acompanhamento): saiu gol, apitou o
intervalo, comecou o segundo tempo, acabou. A cada evento, recalcula a
chance de cada mercado a partir daquele minuto e daquele placar, e reescreve
`ao_vivo.json` - que o servidor repassa para a aba Ao vivo. Ninguem precisa
digitar minuto nem placar.

Opcional desde 26/09/2026: o servidor calcula o ao vivo sozinho quando
alguem abre a aba (servidor/ao_vivo.py). Rodando, este monitor tem a
vantagem de nao perder evento com a aba fechada.

Fora do horario de jogo, dorme ate perto do proximo inicio (sem gastar
requisicao). Depois do ultimo jogo do dia, grava o retrato final e sai.

So acompanha jogo que o painel previu: sem os gols esperados de antes do
jogo, nao ha chance para recalcular. Rode o atualizar.py antes, no mesmo
dia. Jogos fora das 13 competicoes da API (Serie B, selecoes...) nao
aparecem - a API gratuita nao os cobre.
"""

import json
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import banco
from fontes import fonte_football_data_org as api
from fontes import fonte_fotmob as fotmob
from modelo.acompanhamento import ANTES, Acompanhamento
from nucleo import opcoes, registro

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Fora de jogo, a maior soneca entre duas leituras. Horario de inicio muda
# (jogo adiado em cima da hora), entao nao da para dormir ate o fim do dia.
SONECA_MAXIMA = timedelta(minutes=30)

# Quanto antes do inicio marcado o monitor volta a ler a cada minuto.
ANTECEDENCIA = timedelta(minutes=3)

# Jogo que passou disto do horario sem nunca mudar de status foi adiado sem
# a API avisar. Sem este corte, o monitor ficaria lendo a cada minuto ate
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


def gravar_retrato(caminho, retrato):
    """
    Reescreve o ao_vivo.json de uma vez so: grava ao lado e troca. Sem isso
    o servidor poderia ler o arquivo pela metade, no meio da escrita.
    """
    caminho = Path(caminho)
    temporario = caminho.with_suffix(".tmp")
    temporario.write_text(json.dumps(retrato, ensure_ascii=False), encoding="utf-8")
    temporario.replace(caminho)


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
    """Uma linha no terminal por evento: e o que o monitor diz sozinho."""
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
    print(f"  [{evento['texto']}{minuto}] {placar} | {resumo}")


def _do_fotmob(acompanhamento, agora):
    """
    As partidas de hoje das ligas do FotMob (Serie B e cia.), que a
    football-data.org nao conhece. So pergunta nos dias em que o painel
    previu jogo dessas ligas, e para de perguntar quando todos eles
    acabaram - a API nao e nossa, e cada leitura e uma requisicao a mais.
    """
    ligas = fotmob.ler_ligas_escolhidas()
    de_selecoes = fotmob.ler_competicoes_de_selecoes()
    if not ligas and not de_selecoes:
        return []
    vistos = [
        e for chave, e in acompanhamento.jogos.items()
        if fotmob.e_do_fotmob(chave)
    ]
    if vistos and all(e["fase"] in ("fim", "adiado") for e in vistos):
        return []
    # Os dias com jogo ainda sem placar no banco, mais o dia de todo jogo
    # que o acompanhamento viu comecar e ainda nao viu acabar. Sem o
    # segundo, um jogo conferido pelo pipeline (placar ja no banco) antes de
    # o ao vivo ver o apito ficava congelado no ultimo minuto visto
    # (26/09/2026, Antigua x Anguilla: 5x0 "aos 47'" duas horas depois).
    dias = set(banco.dias_com_jogo_a_conferir(opcoes.BANCO, fotmob.BASE_ID, agora))
    for e in vistos:
        if e["fase"] not in ("fim", "adiado", "antes"):
            dias.add(datetime.fromisoformat(e["inicio"].replace("Z", "+00:00")).date())
    partidas = []
    for dia in sorted(dias):
        try:
            partidas.extend(fotmob.jogos_do_dia(dia, ligas, de_selecoes))
        except fotmob.ErroDoFotmob as erro:
            print(f"  (FotMob fora nesta leitura: {erro})")
    return partidas


def uma_leitura(acompanhamento, agora):
    """
    Busca os jogos de hoje, atualiza o acompanhamento e devolve as partidas
    lidas. A janela padrao da API (hoje e amanha, em UTC) cobre os jogos da
    noite no Brasil, que ja sao madrugada em UTC. As ligas do FotMob vem de
    la, pela mesma porta.
    """
    # De ontem a amanha (UTC): o padrao da API e hoje e amanha, e depois da
    # meia-noite UTC (21h em Brasilia) um jogo da noite que comecou "ontem"
    # sumiria da resposta e ficaria congelado no ultimo minuto visto.
    resposta = api.buscar("/matches", {
        "dateFrom": (agora - timedelta(days=1)).date().isoformat(),
        "dateTo": (agora + timedelta(days=1)).date().isoformat(),
    })
    partidas = resposta.get("matches", []) + _do_fotmob(acompanhamento, agora)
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
    medias = {
        liga: banco.media_de_gols_da_liga(opcoes.BANCO, liga)
        for liga in {previsoes[p["id"]]["liga"] for p in partidas}
    }
    for estado, evento in acompanhamento.atualizar(partidas, previsoes, medias, agora):
        contar(estado, evento)
    return partidas


def main():
    api.exigir_chave()
    hoje = datetime.now(opcoes.BRASILIA).date().isoformat()
    acompanhamento = ler_estado(opcoes.ESTADO_AO_VIVO, hoje)
    print(
        "Acompanhando os jogos de hoje. A aba Ao vivo lê "
        f"{opcoes.ARQUIVO_AO_VIVO}."
    )
    print("Ctrl+C para parar.\n")

    try:
        while True:
            agora = datetime.now(UTC)
            try:
                partidas = uma_leitura(acompanhamento, agora)
            except (api.ErroQueInterrompeTudo, OSError) as erro:
                # Rede caiu ou cota estourou: tenta de novo depois, sem
                # perder o que ja se sabia.
                print(f"  (leitura falhou: {erro} - tentando de novo)")
                partidas = []
                depois = agora + timedelta(seconds=opcoes.INTERVALO_AO_VIVO * 2)
            else:
                depois = proxima_leitura(acompanhamento, partidas, agora)

            gravar_estado(opcoes.ESTADO_AO_VIVO, acompanhamento, hoje)
            gravar_retrato(
                opcoes.ARQUIVO_AO_VIVO,
                acompanhamento.retrato(agora, depois, encerrado=depois is None),
            )

            if depois is None:
                encerrados = sum(
                    1 for e in acompanhamento.jogos.values()
                    if e["fase"] in ("fim", "adiado")
                )
                if acompanhamento.jogos:
                    print(f"\nFim do dia: {encerrados} jogos acompanhados até o fim.")
                else:
                    print("Nenhum jogo previsto pelo painel para hoje.")
                return

            espera = (depois - datetime.now(UTC)).total_seconds()
            if espera > opcoes.INTERVALO_AO_VIVO * 1.5:
                local = depois.astimezone().strftime("%H:%M")
                print(f"  sem jogo rolando; próxima leitura às {local}")
            time.sleep(max(espera, 5))
    except KeyboardInterrupt:
        print("\nParado. A aba Ao vivo fica com a última leitura.")



if __name__ == "__main__":
    registro.configurar()
    main()
