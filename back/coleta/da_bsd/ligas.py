"""
As ligas e copas que so a BSD tem: os jogos encerrados e os marcados, no
formato da football-data.org, com o antes de cada jogo (desfalques, escalacao)
e o arbitro escalado.
"""

import logging
from datetime import UTC, datetime, timedelta

from coleta.principais import linha_de_resultado
from fontes import fonte_bsd as bsd
from fontes import fonte_football_data_org as api
from fontes import pares_bsd
from modelo import modelo_de_gols as previsao
from modelo import tabela_de_times
from nucleo import opcoes
from nucleo.foco import em_foco

log = logging.getLogger(__name__)

# Os encerrados que o calendario traz: a planilha publica o placar com dias de
# atraso, e depois disto ela ja o tem.
DIAS_DE_ENCERRADOS = 14


def anotar_antes_do_jogo(partida, id_bsd):
    """
    O que a BSD diz do jogo antes dele (bsd.proximo_jogo),
    pendurado na partida: o arbitro (que o modelo de cartoes usa), o pais
    do estadio (campo neutro, nas selecoes), os desfalques e a escalacao
    (so mostrados na tela e guardados no banco; o modelo nao usa).
    """
    resumo = bsd.proximo_jogo(id_bsd, partida.get("utcDate"))
    if resumo.get("arbitro"):
        partida["referees"] = [{"type": "REFEREE", "name": resumo["arbitro"]}]
    partida["pais_do_estadio"] = resumo.get("pais_do_estadio")
    partida["desfalques"] = resumo.get("desfalques")
    partida["escalacao"] = resumo.get("escalacao")


def escalar_arbitros(partidas, dias=3, teto=30):
    """
    O arbitro, os desfalques e a escalacao dos jogos dos proximos dias,
    pela BSD (anotar_antes_do_jogo). Dois pedidos por jogo, so para os
    proximos `dias` e no maximo `teto`.
    """
    consultados = 0
    for partida in partidas:
        if consultados >= teto or not api.esta_dentro_da_janela(partida, dias):
            continue
        try:
            anotar_antes_do_jogo(partida, partida["id"] - bsd.BASE_ID)
        except bsd.ErroDaBsd:
            return
        consultados += 1


def _traduzir_times(partidas, nosso_por_id):
    """Troca o nome da BSD pelo nosso, pelo id do time, onde houver par."""
    for partida in partidas:
        for lado in ("homeTeam", "awayTeam"):
            time = partida[lado]
            nosso = nosso_por_id.get(time["id"] - bsd.BASE_ID)
            if nosso:
                time["name"] = time["shortName"] = nosso


def _tradutores(nomes_por_liga, copas):
    """
    Dois tradutores de nome (pelo id do time na BSD):
      * copas: pelos nomes de todas as nossas ligas - cada time da Europa
        League precisa achar a linha da liga nacional dele;
      * ligas: so pelos nomes das competicoes continentais - e o que faz o
        Boca da liga argentina ser o mesmo "CA Boca Juniors" da
        Libertadores. Pelos nomes do Brasileirao, nao: um time que caiu
        teria o mesmo nome na Serie A e na B, e a forca de Serie A poderia
        entrar num jogo de Serie B.
    """
    para_copas: dict = {}
    para_ligas: dict = {}
    if not nomes_por_liga:
        return para_copas, para_ligas
    continentais = {
        liga: nomes for liga, nomes in nomes_por_liga.items()
        if liga in previsao.COMPETICOES_CONTINENTAIS
    }
    try:
        if copas:
            para_copas = pares_bsd.nossos_por_id(nomes_por_liga)
        para_ligas = pares_bsd.nossos_por_id(continentais)
    except bsd.ErroDaBsd as erro:
        log.warning(f"  [AVISO] sem tradução de nomes da BSD: {erro}")
    return para_copas, para_ligas


def _temporadas(liga):
    """A temporada atual e as TEMPORADAS_ANTERIORES encerradas: [(dados, qual)]."""
    atual = bsd.temporada(liga)
    temporadas = [(atual, atual["temporada"])]
    anteriores = bsd.temporadas_disponiveis(atual)[1:]
    for qual in anteriores[:opcoes.TEMPORADAS_ANTERIORES]:
        temporadas.append((bsd.temporada(liga, qual, encerrada=True), qual))
    return temporadas


def _juntar(dados, qual, codigo, nome, e_a_atual, tradutor, coletado):
    """
    As partidas de uma temporada no que foi coletado: os jogos a jogar (so
    da atual, dentro da janela, com o arbitro, e so das competicoes que o
    painel mostra), e os encerrados como linhas por time e como resultados.
    """
    jogos_por_time, resultados, marcados = coletado
    todas = bsd.partidas(dados, codigo, nome)
    _traduzir_times(todas, tradutor)
    encerradas = [p for p in todas if p["status"] == "FINISHED"]
    if e_a_atual:
        # Cancelados e adiados vao junto: pipeline/coleta.py separa para o banco.
        marcados.extend(p for p in todas if api.fora_de_jogo_recente(p))
    if e_a_atual and em_foco(nome):
        a_jogar = [
            p for p in todas
            if p["status"] == "TIMED"
            and api.esta_dentro_da_janela(p, opcoes.DIAS_A_FRENTE)
        ]
        escalar_arbitros(a_jogar)
        marcados.extend(a_jogar)
    if not encerradas:
        return
    ano = int(qual)
    for linha in tabela_de_times.uma_linha_por_time(encerradas):
        linha.update({"league_id": codigo, "league": nome, "country": "",
                      "season": ano})
        jogos_por_time.append(linha)
    resultados.extend(linha_de_resultado(p, nome, "", ano) for p in encerradas)
    log.info(f"  {nome} {qual}: {len(encerradas)} jogos")


def coletar_da_bsd(nomes_por_liga=None):
    """
    As ligas de config/ligas_bsd.txt, que nenhuma das outras duas fontes cobre.

    Cada liga que falhar vira aviso e as outras seguem. As
    temporadas encerradas vem do cache depois da primeira vez.

    As copas (C no arquivo: Europa League, Copa do Brasil...) juntam times
    de ligas diferentes; os nomes deles viram os das nossas ligas
    (`nomes_por_liga`), para cada um achar a forca da liga nacional dele.
    """
    coletado: tuple[list, list, list] = ([], [], [])
    ligas = bsd.ler_ligas_escolhidas()
    if not ligas:
        return coletado
    if not bsd.ligada():
        log.warning("  [AVISO] BSD desligada: falta a BSD_API_KEY no .env. Sem ela "
                    "nao ha copas, escalacao, escanteios nem lances ao vivo")
        return coletado
    try:
        bsd.aprender_arbitros()
    except bsd.ErroDaBsd as erro:
        log.warning(f"  [AVISO] sem a lista de arbitros da BSD: {erro}")
    copas = bsd.ids_de_copas()
    para_copas, para_ligas = _tradutores(nomes_por_liga, copas)

    log.info("")
    log.info("Ligas e copas da terceira fonte (BSD)")
    codigos: dict = {}
    for liga, nome in ligas:
        try:
            temporadas = _temporadas(liga)
        except bsd.ErroDaBsd as erro:
            log.warning(f"  [AVISO] {nome}: {erro}")
            continue
        tradutor = para_copas if liga in copas else para_ligas
        for i, (dados, qual) in enumerate(temporadas):
            # Dois ids com o mesmo nome (o Mexicano) sao uma liga so.
            codigo = codigos.setdefault(nome, bsd.codigo(liga))
            _juntar(dados, qual, codigo, nome, i == 0, tradutor, coletado)
    marcados = coletado[2]
    if marcados:
        log.info(f"  ({len(marcados)} jogos marcados nos próximos "
              f"{opcoes.DIAS_A_FRENTE} dias)")
    return coletado


def _quando(partida):
    return datetime.fromisoformat(str(partida["utcDate"]).replace("Z", "+00:00"))


def coletar_calendarios(nomes_por_liga):
    """
    Os jogos das ligas com K em config/ligas_bsd.txt, com os times pelo nome
    da planilha (e por ele que o modelo acha a forca de cada um). Devolve
    (marcados, encerrados dos ultimos dias, ligas com jogo marcado). Os
    encerrados so servem para conferir a previsao: o historico continua sendo o da
    planilha, e contar os dois dobraria o jogo.
    """
    marcados: list = []
    encerrados: list = []
    lidas: set = set()
    if not bsd.ligada():
        return marcados, encerrados, lidas
    desde = datetime.now(UTC) - timedelta(days=DIAS_DE_ENCERRADOS)
    for liga, nome in bsd.ler_calendarios():
        if not nomes_por_liga.get(nome):
            log.warning(f"  [AVISO] {nome}: sem histórico da planilha, ficou de fora")
            continue
        try:
            dados = bsd.temporada(liga)
            tradutor = pares_bsd.nossos_por_id({nome: nomes_por_liga[nome]})
        except bsd.ErroDaBsd as erro:
            log.warning(f"  [AVISO] calendário de {nome}: {erro}")
            continue
        todas = bsd.partidas(dados, bsd.codigo(liga), nome)
        _traduzir_times(todas, tradutor)
        a_jogar = [p for p in todas if p["status"] == "TIMED"
                   and api.esta_dentro_da_janela(p, opcoes.DIAS_A_FRENTE)]
        escalar_arbitros(a_jogar)
        marcados += a_jogar + [p for p in todas if api.fora_de_jogo_recente(p)]
        recentes = [linha_de_resultado(p, nome, "", int(dados["temporada"]))
                    for p in todas if p["status"] == "FINISHED" and _quando(p) >= desde]
        encerrados += recentes
        if a_jogar:     # sem rodada nova na BSD, valem os marcados da planilha
            lidas.add(nome)
        sem_par = {p[lado]["name"] for p in a_jogar for lado in ("homeTeam", "awayTeam")
                   if p[lado]["id"] - bsd.BASE_ID not in tradutor}
        log.info(f"  {nome}: {len(a_jogar)} jogos marcados, {len(recentes)} encerrados"
                 + (f" (sem par: {', '.join(sorted(sem_par))})" if sem_par else ""))
    return marcados, encerrados, lidas


def escalar_arbitros_da_football_data(marcados, dias=3, teto=30):
    """
    O arbitro, os desfalques e a escalacao dos proximos jogos das ligas da
    football-data.org (que so informa o arbitro, e so depois do jogo). Dois
    pedidos por jogo dos proximos `dias`, no maximo `teto` jogos por liga.
    """
    por_liga: dict = {}
    for p in marcados:
        liga = (p.get("competition") or {}).get("name")
        if (liga in pares_bsd.LIGAS and em_foco(liga)
                and api.esta_dentro_da_janela(p, dias)):
            por_liga.setdefault(liga, []).append(p)
    for liga, proximos in por_liga.items():
        try:
            # O que veio pela reserva ja tem o id da BSD.
            id_la = {p["id"]: p["id"] - bsd.BASE_ID for p in proximos
                     if p["id"] >= bsd.BASE_ID}
            id_la |= pares_bsd.ids_dos_jogos([
                {"fixture_id": p["id"], "date": p["utcDate"],
                 "home": p["homeTeam"]["name"], "away": p["awayTeam"]["name"]}
                for p in proximos[:teto] if p["id"] not in id_la
            ], liga)
            for partida in proximos[:teto]:
                if partida["id"] in id_la:
                    anotar_antes_do_jogo(partida, id_la[partida["id"]])
        except bsd.ErroDaBsd as erro:
            log.warning(f"  [AVISO] sem escalação de {liga} desta vez: {erro}")
