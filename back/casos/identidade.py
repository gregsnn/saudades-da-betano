"""
Um jogo, varias fontes, um placar: junta o que cada fonte diz do mesmo jogo
e entrega a conferencia o placar de quem tem precedencia, com o id que a
previsao usa (fontes/identidade_do_jogo.py tem a regra; banco/identidade.py,
a tabela jogos_fontes).

Antes (ate 12/10/2026) a conferencia achava o resultado pelo id da fonte que
criou a previsao, e cada atraso de fonte pedia uma ponte nova (calendario K,
reserva do FotMob...). Agora toda fonte conta o que viu, o mesmo jogo e
ligado por liga, dia e nome, e a previsao e conferida pelo placar do jogo.
"""

import logging
from collections import Counter
from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta

import banco
from banco.conexao import Caminho, Dado
from fontes import identidade_do_jogo as identidade

log = logging.getLogger(__name__)

Grupo = list[Dado]
Decididos = dict[int, tuple[Dado, Dado]]
Divergencias = list[tuple[Grupo, Dado]]

# Os jogos dos ultimos dias e o que a conferencia ainda pode estar esperando;
# o resto sai da tabela (o banco sobe para o GitHub a cada 2 horas).
JANELA_EM_DIAS = 21
GUARDAR_DIAS = 60
# O Flashscore so e perguntado do jogo que ja acabou de verdade e que ainda
# nao e antigo demais para valer uma requisicao.
HORAS_ATE_O_FIM = 2.5
DIAS_PARA_PEDIR_AO_FLASHSCORE = 10

Reserva = Callable[[list[Dado]], list[Dado]]


def _do_resultado(r: Dado) -> Dado:
    fonte = identidade.fonte_do_id(r["fixture_id"])
    quem = identidade.fonte_do_placar(r)
    ht = (r.get("home_goals_ht"), r.get("away_goals_ht"))
    return identidade.observacao(
        fonte, r["fixture_id"], r["league"], r["home"], r["away"], r["date"],
        (r["home_goals"], r["away_goals"]),
        ht if None not in ht else None, quem if quem != fonte else None)


def _da_previsao(p: Dado) -> Dado:
    return identidade.observacao(
        identidade.fonte_do_id(p["fixture_id"]), p["fixture_id"],
        p["league"], p["home"], p["away"], p["date"])


def _juntar(db_path: Caminho, desde: str) -> list[Grupo]:
    """Liga as observacoes que sao o mesmo jogo; devolve os grupos delas."""
    observacoes = banco.observacoes_desde(db_path, desde)
    grupos = identidade.agrupar(observacoes)
    banco.religar_observacoes(db_path, [
        [(observacoes[i]["fonte"], observacoes[i]["id"]) for i in grupo]
        for grupo in grupos])
    return [[observacoes[i] for i in grupo] for grupo in grupos]


def _linha(previsao: Dado, escolha: Dado) -> Dado:
    """O resultado, com o id da previsao, para a conferencia."""
    gols, ht = escolha["gols"], escolha["gols_ht"]
    return {
        "fixture_id": previsao["fixture_id"], "league": previsao["league"],
        "home": previsao["home"], "away": previsao["away"], "date": previsao["date"],
        "home_goals": gols[0], "away_goals": gols[1],
        "home_goals_ht": ht[0] if ht else None, "away_goals_ht": ht[1] if ht else None,
        "referee": None, "fonte_do_placar": escolha["fonte"],
        # O id do jogo na fonte do placar: o FotMob acha o intervalo e o
        # arbitro por ele (coleta/do_fotmob/historico.py).
        "id_de_origem": escolha["id"],
    }


def _placares_dos_grupos(
        grupos: list[Grupo], previsoes_por_chave: dict[tuple[str, str], Dado]
) -> tuple[Decididos, Divergencias]:
    """
    ({fixture_id da previsao aberta: (previsao, placar do jogo)}, os grupos
    cujas fontes discordam, com o placar escolhido).
    """
    por_previsao: Decididos = {}
    divergencias: Divergencias = []
    for grupo in grupos:
        escolha = identidade.escolher_placar(grupo)
        if not escolha:
            continue
        if escolha["divergencias"]:
            divergencias.append((grupo, escolha))
        for membro in grupo:
            previsao = previsoes_por_chave.get((membro["fonte"], membro["id"]))
            if previsao is not None:
                por_previsao[previsao["fixture_id"]] = (previsao, escolha)
    return por_previsao, divergencias


def _pronto_para_conferir(resultados: list[Dado], decididos: Decididos) -> list[Dado]:
    """
    Os resultados com o placar de quem tem precedencia onde a previsao esta
    aberta, mais uma linha para a previsao que so tem placar de outra fonte.
    Previsao ja conferida nao entra aqui: nunca se reescreve.
    """
    saida: list[Dado] = []
    vistos: set[int] = set()
    for r in resultados:
        decidido = decididos.get(r["fixture_id"])
        if decidido is None:
            saida.append(r)
            continue
        previsao, escolha = decidido
        vistos.add(r["fixture_id"])
        if (escolha["gols"], escolha["fonte"]) == (
                (r["home_goals"], r["away_goals"]), identidade.fonte_do_placar(r)):
            saida.append(r)
        else:
            saida.append({**_linha(previsao, escolha),
                          "referee": r.get("referee"),
                          "home_goals_ht": escolha["gols_ht"][0] if escolha["gols_ht"]
                          else r.get("home_goals_ht"),
                          "away_goals_ht": escolha["gols_ht"][1] if escolha["gols_ht"]
                          else r.get("away_goals_ht")})
    saida += [_linha(previsao, escolha) for fixture_id, (previsao, escolha)
              in decididos.items() if fixture_id not in vistos]
    return saida


def _avisar_divergencias(divergencias: Divergencias, mudaram: list[Dado]) -> None:
    """Em voz alta, uma vez: so as de jogo cujo placar entrou ou mudou agora."""
    novas = {(o["fonte"], o["id"]) for o in mudaram}
    for grupo, escolha in divergencias:
        if not any((m["fonte"], m["id"]) in novas for m in grupo):
            continue
        base = grupo[0]
        outros = ", ".join(f"{fonte} {gols[0]}x{gols[1]}"
                           for fonte, gols in escolha["divergencias"])
        log.warning(
            f"  [AVISO] fontes discordam do placar de {base['casa']} x {base['fora']} "
            f"({base['liga']}, {str(base['data'])[:10]}): vale {escolha['fonte']} "
            f"{escolha['gols'][0]}x{escolha['gols'][1]}; {outros}")


def _ainda_sem_placar(decididos: Decididos, abertas: list[Dado],
                      agora: datetime) -> list[Dado]:
    """As previsoes abertas que ja deviam ter placar e nenhuma fonte deu."""
    terminou = agora - timedelta(hours=HORAS_ATE_O_FIM)
    limite = agora - timedelta(days=DIAS_PARA_PEDIR_AO_FLASHSCORE)
    return [p for p in abertas if p["fixture_id"] not in decididos
            and limite <= identidade.instante(p["date"]) <= terminou]


def _decidir(db_path: Caminho, desde: str,
             abertas: list[Dado]) -> tuple[Decididos, Divergencias]:
    """Junta e acha o placar de cada previsao aberta: (decididos, divergencias)."""
    grupos = _juntar(db_path, desde)
    chaves = {(identidade.fonte_do_id(p["fixture_id"]), str(p["fixture_id"])): p
              for p in abertas}
    return _placares_dos_grupos(grupos, chaves)


def unificar(db_path: Caminho, resultados: Iterable[Dado],
             reserva: Reserva | None = None,
             agora: datetime | None = None) -> tuple[list[Dado], Dado]:
    """
    Os `resultados` prontos para a conferencia, olhando o jogo e nao o id: o
    que cada fonte viu entra na tabela jogos_fontes, o mesmo jogo e ligado, e
    a previsao aberta ganha o placar de quem tem precedencia (football-data.
    org, FotMob, planilha, Flashscore). `reserva` e chamada, so se sobrar
    previsao aberta sem placar nenhum, com essas previsoes: devolve
    observacoes do Flashscore (coleta/do_flashscore.py). Devolve (resultados,
    resumo): o resumo diz quantas previsoes abertas ganharam placar de outra
    fonte e quantos jogos as fontes ligaram.
    """
    resultados = list(resultados)
    agora = agora or datetime.now(UTC)
    desde = (agora - timedelta(days=JANELA_EM_DIAS)).isoformat()
    ate = (agora + timedelta(days=1)).isoformat()
    recentes = [r for r in resultados if str(r["date"])[:19] >= desde[:19]
                and r["home_goals"] is not None and r["away_goals"] is not None]
    previsoes = banco.previsoes_vistas(db_path, desde, ate)
    mudaram = banco.guardar_observacoes(
        db_path, [_do_resultado(r) for r in recentes]
        + [_da_previsao(p) for p in previsoes])
    abertas = [p for p in previsoes if p["aberta"]]

    decididos, divergencias = _decidir(db_path, desde, abertas)
    pendentes = _ainda_sem_placar(decididos, abertas, agora)
    if reserva and pendentes:
        try:
            observacoes = reserva(pendentes)
        except Exception as erro:
            log.warning(f"  [AVISO] placar do Flashscore fora desta vez: {erro}")
            observacoes = []
        if observacoes:
            mudaram += banco.guardar_observacoes(db_path, observacoes)
            decididos, divergencias = _decidir(db_path, desde, abertas)
    _avisar_divergencias(divergencias, mudaram)
    banco.podar_observacoes(db_path, (agora - timedelta(days=GUARDAR_DIAS)).isoformat())

    # As que antes ficavam abertas: nenhuma fonte tinha placar com o id delas.
    com_linha_propria = {r["fixture_id"] for r in resultados}
    de_outra_fonte = [(p, e) for fixture_id, (p, e) in decididos.items()
                      if fixture_id not in com_linha_propria]
    resumo = {
        "de_outra_fonte": [
            {"fixture_id": p["fixture_id"], "liga": p["league"], "casa": p["home"],
             "fora": p["away"], "data": p["date"], "fonte": e["fonte"],
             "placar": list(e["gols"])} for p, e in de_outra_fonte],
        "por_fonte": dict(Counter(e["fonte"] for _, e in de_outra_fonte)),
        "divergencias": len(divergencias),
    }
    if de_outra_fonte:
        log.info("")
        log.info("Previsões conferidas pelo placar de outra fonte: "
                 f"{len(de_outra_fonte)}")
        for p, e in de_outra_fonte[:20]:
            log.info(f"  {p['league']}: {p['home']} x {p['away']} "
                     f"{e['gols'][0]}x{e['gols'][1]} ({e['fonte']})")
    return _pronto_para_conferir(resultados, decididos), resumo
