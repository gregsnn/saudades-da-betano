"""
As ligas que so o FotMob tem (Serie B e cia.): os jogos encerrados e os
marcados, no formato da football-data.org, com o antes de cada jogo (desfalques,
escalacao) e o arbitro escalado.
"""

import logging
from datetime import UTC, datetime, timedelta

from coleta.do_fotmob.historico import LIGAS_COM_DETALHES_DO_FOTMOB
from coleta.principais import linha_de_resultado
from fontes import fonte_football_data_org as api
from fontes import fonte_football_data_uk as planilhas
from fontes import fonte_fotmob as fotmob
from fontes import pares_fotmob
from fontes.identidade_do_jogo import FOTMOB
from modelo import modelo_de_gols as previsao
from modelo import tabela_de_times
from nucleo import opcoes

log = logging.getLogger(__name__)

DIAS_DE_ENCERRADOS = 7


def anotar_antes_do_jogo(partida, id_fotmob):
    """
    O que a pagina do jogo no FotMob diz antes dele (fotmob.proximo_jogo),
    pendurado na partida: o arbitro (que o modelo de cartoes usa), o pais
    do estadio (campo neutro, nas selecoes), os desfalques e a escalacao
    (so mostrados na tela e guardados no banco; o modelo nao usa).
    """
    resumo = fotmob.proximo_jogo(id_fotmob, partida.get("utcDate"))
    if resumo.get("arbitro"):
        partida["referees"] = [{"type": "REFEREE", "name": resumo["arbitro"]}]
    partida["pais_do_estadio"] = resumo.get("pais_do_estadio")
    partida["desfalques"] = resumo.get("desfalques")
    partida["escalacao"] = resumo.get("escalacao")


def escalar_arbitros(partidas, dias=3, teto=30):
    """
    O arbitro, os desfalques e a escalacao dos jogos dos proximos dias,
    pela pagina de cada um no FotMob (anotar_antes_do_jogo). Uma
    requisicao por jogo, so para os proximos `dias` e no maximo `teto`.
    """
    consultados = 0
    for partida in partidas:
        if consultados >= teto or not api.esta_dentro_da_janela(partida, dias):
            continue
        try:
            anotar_antes_do_jogo(partida, partida["id"] - fotmob.BASE_ID)
        except fotmob.ErroDoFotmob:
            return
        consultados += 1


def _traduzir_times(partidas, nosso_por_id):
    """Troca o nome do FotMob pelo nosso, pelo id do time, onde houver par."""
    for partida in partidas:
        for lado in ("homeTeam", "awayTeam"):
            time = partida[lado]
            nosso = nosso_por_id.get(time["id"] - fotmob.BASE_ID)
            if nosso:
                time["name"] = time["shortName"] = nosso


def _tradutores(nomes_por_liga, copas):
    """
    Dois tradutores de nome (pelo id do time no FotMob):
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
            para_copas = pares_fotmob.nossos_por_id(nomes_por_liga)
        para_ligas = pares_fotmob.nossos_por_id(continentais)
    except fotmob.ErroDoFotmob as erro:
        log.warning(f"  [AVISO] sem tradução de nomes do FotMob: {erro}")
    return para_copas, para_ligas


def _temporadas(liga):
    """A temporada atual e as TEMPORADAS_ANTERIORES encerradas: [(dados, qual)]."""
    atual = fotmob.temporada(liga)
    temporadas = [(atual, (atual.get("details") or {}).get("selectedSeason"))]
    anteriores = fotmob.temporadas_disponiveis(atual)[1:]
    for qual in anteriores[:opcoes.TEMPORADAS_ANTERIORES]:
        temporadas.append((fotmob.temporada(liga, qual, encerrada=True), qual))
    return temporadas


def _juntar(dados, qual, codigo, nome, e_a_atual, tradutor, coletado):
    """
    As partidas de uma temporada no que foi coletado: os jogos a jogar (so
    da atual, dentro da janela, com o arbitro), e os encerrados como linhas
    por time e como resultados.
    """
    jogos_por_time, resultados, marcados = coletado
    todas = fotmob.partidas(dados, codigo, nome)
    _traduzir_times(todas, tradutor)
    encerradas = [p for p in todas if p["status"] == "FINISHED"]
    if e_a_atual:
        a_jogar = [
            p for p in todas
            if p["status"] == "TIMED"
            and api.esta_dentro_da_janela(p, opcoes.DIAS_A_FRENTE)
        ]
        escalar_arbitros(a_jogar)
        marcados.extend(a_jogar)
        # Cancelados e adiados vao junto: pipeline/coleta.py separa para o banco.
        marcados.extend(p for p in todas if api.fora_de_jogo_recente(p))
    if not encerradas:
        return
    pais = (dados.get("details") or {}).get("country") or ""
    ano = int(str(qual)[:4]) if qual else opcoes.TEMPORADA_ATUAL
    for linha in tabela_de_times.uma_linha_por_time(encerradas):
        linha.update({"league_id": codigo, "league": nome, "country": pais,
                      "season": ano})
        jogos_por_time.append(linha)
    resultados.extend(linha_de_resultado(p, nome, pais, ano) for p in encerradas)
    log.info(f"  {nome} {qual}: {len(encerradas)} jogos")


def coletar_do_fotmob(nomes_por_liga=None):
    """
    As ligas de config/ligas_fotmob.txt, que nenhuma das outras duas fontes cobre.

    Fonte nao oficial (ver fontes/fonte_fotmob): cada liga que falhar vira
    aviso e as outras seguem. As temporadas encerradas vem do cache depois
    da primeira vez.

    As copas (C no arquivo: Europa League, Copa do Brasil...) juntam times
    de ligas diferentes; os nomes deles viram os das nossas ligas
    (`nomes_por_liga`), para cada um achar a forca da liga nacional dele.
    """
    coletado: tuple[list, list, list] = ([], [], [])
    ligas = fotmob.ler_ligas_escolhidas()
    if not ligas:
        return coletado
    copas = fotmob.ids_de_copas()
    para_copas, para_ligas = _tradutores(nomes_por_liga, copas)

    log.info("")
    log.info("Ligas da terceira fonte (FotMob)")
    for liga, nome in ligas:
        try:
            temporadas = _temporadas(liga)
        except fotmob.ErroDoFotmob as erro:
            log.warning(f"  [AVISO] {nome}: {erro}")
            continue
        tradutor = para_copas if liga in copas else para_ligas
        for i, (dados, qual) in enumerate(temporadas):
            _juntar(dados, qual, fotmob.codigo(liga), nome, i == 0, tradutor, coletado)
    marcados = coletado[2]
    if marcados:
        log.info(f"  ({len(marcados)} jogos marcados nos próximos "
              f"{opcoes.DIAS_A_FRENTE} dias)")
    return coletado


def escalar_arbitros_da_football_data(marcados, dias=3, teto=30):
    """
    O arbitro dos proximos jogos das ligas da football-data.org com detalhe
    no FotMob (a football-data.org so informa o arbitro depois do jogo).
    Uma requisicao por jogo dos proximos `dias`.
    """
    for liga in LIGAS_COM_DETALHES_DO_FOTMOB:
        proximos = [
            p for p in marcados
            if (p.get("competition") or {}).get("name") == liga
            and api.esta_dentro_da_janela(p, dias)
        ][:teto]
        if not proximos:
            continue
        try:
            id_la = pares_fotmob.ids_dos_jogos([
                {"fixture_id": p["id"], "date": p["utcDate"],
                 "home": p["homeTeam"]["name"], "away": p["awayTeam"]["name"]}
                for p in proximos
            ], liga)
            for partida in proximos:
                if partida["id"] in id_la:
                    anotar_antes_do_jogo(partida, id_la[partida["id"]])
        except fotmob.ErroDoFotmob as erro:
            log.warning(f"  [AVISO] sem árbitro de {liga} desta vez: {erro}")


def _como_da_planilha(partida, codigo, tradutor):
    """
    O jogo do FotMob com a cara da planilha: o id, o nome e o id dos times
    que a planilha da a ele. E o que faz o resultado dela, depois do jogo,
    achar esta previsao - e o jogo nao repetir quando o arquivo de proximos
    jogos dela encher. None se algum dos times nao tem par nosso.
    """
    lados = {}
    for lado in ("homeTeam", "awayTeam"):
        nosso = tradutor.get(partida[lado]["id"] - fotmob.BASE_ID)
        if not nosso:
            return None
        lados[lado] = {"id": planilhas.id_do_time(codigo, nosso), "name": nosso}
    dia = str(partida["utcDate"])[:10]
    return {
        **partida,
        **lados,
        "id": planilhas.id_do_jogo(
            codigo, dia, lados["homeTeam"]["name"], lados["awayTeam"]["name"]),
        "competition": {**partida["competition"], "code": codigo},
    }


def _quando(partida):
    return datetime.fromisoformat(str(partida["utcDate"]).replace("Z", "+00:00"))


def _ja_marcado(partida, marcados):
    """O mesmo jogo (mesmos times, a um dia de distancia) ja vindo da planilha."""
    quando = _quando(partida)
    for outro in marcados:
        if (outro["homeTeam"]["name"] == partida["homeTeam"]["name"]
                and outro["awayTeam"]["name"] == partida["awayTeam"]["name"]):
            depois = _quando(outro)
            if abs(depois - quando) <= timedelta(days=1):
                return True
    return False


def coletar_calendarios(nomes_por_liga, marcados_das_planilhas):
    """
    Os jogos marcados das ligas com K em config/ligas_fotmob.txt: historico
    das planilhas da football-data.co.uk, calendario daqui.

    Devolve (marcados novos, encerrados da ultima semana). Os encerrados so
    servem para conferir a previsao: a planilha publica o placar com dias de
    atraso (11/10/2026: 229 jogos de 09 a 11/10 sem placar), e o FotMob ja o
    tem. Se a planilha chegar antes, nada muda: conferir so preenche placar
    vazio.

    O arquivo de proximos jogos da planilha so enche perto da rodada e deixa
    de fora ligas inteiras (08/10/2026: Turquia, Belgica, Grecia e Escocia
    sem jogo nenhum, com rodada no dia seguinte). Aqui sai a temporada atual
    de cada uma (uma requisicao), com os times traduzidos para os nomes da
    planilha; o que a planilha ja marcou fica como esta. Jogo cujo time nao
    tem par nosso fica de fora e vai para o log.
    """
    ligas = fotmob.ler_calendarios()
    if not ligas or not nomes_por_liga:
        return [], []
    log.info("")
    log.info("Calendário pelo FotMob (histórico das planilhas)")
    saida: list = []
    encerrados: list = []
    desde = datetime.now(UTC) - timedelta(days=DIAS_DE_ENCERRADOS)
    for liga, nome in ligas:
        codigo = planilhas.codigo_da_liga(nome)
        if not codigo or not nomes_por_liga.get(nome):
            log.warning(f"  [AVISO] {nome}: sem histórico da planilha, ficou de fora")
            continue
        try:
            tradutor = pares_fotmob.nossos_por_id({nome: nomes_por_liga[nome]})
            todas = fotmob.partidas(fotmob.temporada(liga), fotmob.codigo(liga), nome)
        except fotmob.ErroDoFotmob as erro:
            log.warning(f"  [AVISO] {nome}: {erro}")
            continue
        a_jogar = [p for p in todas if p["status"] == "TIMED"
                   and api.esta_dentro_da_janela(p, opcoes.DIAS_A_FRENTE)]
        a_jogar += [p for p in todas if api.fora_de_jogo_recente(p)]
        ja = [p for p in marcados_das_planilhas
              if (p.get("competition") or {}).get("name") == nome]
        com_par: list = []
        sem_par: set = set()
        for partida in a_jogar:
            if _como_da_planilha(partida, codigo, tradutor) is None:
                sem_par.update(
                    partida[lado]["name"] for lado in ("homeTeam", "awayTeam")
                    if partida[lado]["id"] - fotmob.BASE_ID not in tradutor)
            else:
                com_par.append(partida)
        # Antes de trocar o id: o FotMob so acha o jogo pelo id dele.
        escalar_arbitros([p for p in com_par if p["status"] == "TIMED"])
        novos = [
            traduzida for traduzida in
            (_como_da_planilha(p, codigo, tradutor) for p in com_par)
            if not _ja_marcado(traduzida, ja)
        ]
        saida.extend(novos)
        recentes = [
            traduzida for traduzida in (
                _como_da_planilha(p, codigo, tradutor) for p in todas
                if p["status"] == "FINISHED"
                and _quando(p) >= desde)
            if traduzida
        ]
        # O id e o da planilha, o placar e do FotMob: a marca diz isso a
        # precedencia e ao banco (previsoes.fonte_do_placar).
        encerrados.extend(
            {**linha_de_resultado(
                p, nome, (p.get("area") or {}).get("name", ""), opcoes.TEMPORADA_ATUAL),
             "fonte_do_placar": FOTMOB}
            for p in recentes)
        extra = f" (sem par: {', '.join(sorted(sem_par))})" if sem_par else ""
        log.info(f"  {nome}: {len(novos)} jogos marcados, "
                 f"{len(recentes)} encerrados{extra}")
    return saida, encerrados


def resumir_calendarios(marcados):
    """
    O que sobrou marcado, divisao a divisao das planilhas, depois de juntar
    as duas fontes - para o log dizer o que achou em vez de afirmar que nao
    ha jogo. Divisao sem jogo diz de onde olhou: "so a planilha" ou
    "planilha e FotMob" (as de K em config/ligas_fotmob.txt).
    """
    com_fotmob = {nome for _, nome in fotmob.ler_calendarios()}
    contagem = {nome: 0 for nome, _ in planilhas.NOVAS_LIGAS.values()}
    for p in marcados:
        nome = (p.get("competition") or {}).get("name")
        if nome in contagem:
            contagem[nome] += 1
    com = [f"{nome} {n}" for nome, n in contagem.items() if n]
    sem = [f"{nome} ({'planilha e FotMob' if nome in com_fotmob else 'só a planilha'})"
           for nome, n in contagem.items() if not n]
    log.info("")
    log.info("Jogos marcados nas divisões das planilhas: "
             + (", ".join(com) if com else "nenhum"))
    if sem:
        log.info("  sem jogo marcado nos próximos "
                 f"{opcoes.DIAS_A_FRENTE} dias, olhando: " + "; ".join(sem))
