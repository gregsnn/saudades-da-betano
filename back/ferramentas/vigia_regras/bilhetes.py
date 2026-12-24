"""As regras dos bilhetes: sairam, respeitam os limites e batem com o banco."""

from collections import Counter
from datetime import datetime, timedelta

from ferramentas.vigia_regras import (
    ALERTA,
    AVISO,
    BRASILIA,
    OK,
    Achado,
    agora_em_brasilia,
    data,
)

# Os limites que o gerador de bilhetes promete (modelo/bilhetes_automaticos;
# um teste confere que sao os mesmos).
MAXIMO_POR_JOGO = 4
MAXIMO_AO_VIVO = 20
MINIMO_DE_JOGOS = 3
# O primeiro dia so com multiplas de 3 jogos ou mais.
SO_MULTIPLAS_DESDE = "2026-12-24"
HORA_DE_MONTAR = 6
# Os bilhetes de amanha saem as 6h; ate as 7h, e a primeira execucao chegando.
BILHETES_ATE = 7

# Os bilhetes de ponta a ponta (01/10/2026): o que a tela conta tem que bater
# com o banco, e o que ja se decidiu nao volta atras.
DECIDIDO = {"bateu": "bateu", "nao_bateu": "caiu", "anulado": "anulado"}
# Bilhete aguardando com o ultimo jogo comecado ha mais que isto: a
# conferencia nao fechou (falta placar ou numero do mercado).
HORAS_PRESO = 8


def bilhetes_do_dia(conn, agora):
    """Os de hoje e os de amanha, que saem na vespera."""
    local = agora_em_brasilia(agora)
    if local.hour < BILHETES_ATE:
        return []
    tem, faltam = [], []
    for nome, data_do_dia in (("hoje", local.date()),
                              ("amanhã", local.date() + timedelta(days=1))):
        dia = data_do_dia.isoformat()
        inicio = datetime.fromisoformat(dia) - BRASILIA
        fim = inicio + timedelta(days=1)
        jogos = conn.execute(
            "SELECT COUNT(*) FROM previsoes WHERE substr(data_jogo, 1, 19) >= ? "
            "AND substr(data_jogo, 1, 19) < ?",
            (inicio.isoformat()[:19], fim.isoformat()[:19])).fetchone()[0]
        feitos = conn.execute("SELECT COUNT(*) FROM bilhetes WHERE dia = ? AND "
                              "tipo != 'ao_vivo'", (dia,)).fetchone()[0]
        if feitos or jogos < 3:
            tem.append(f"{feitos} para {nome}" + (
                "" if feitos else f" (só {jogos} jogo(s): normal)"))
        else:
            faltam.append(f"{jogos} jogos previstos para {nome} ({dia}) e nenhum "
                          f"bilhete. Eles saem na véspera, na primeira execução "
                          f"depois das {HORA_DE_MONTAR}h.")
    if faltam:
        return [Achado(ALERTA, "bilhetes-do-dia",
                       f"Passou das {BILHETES_ATE}h e faltam bilhetes", faltam)]
    return [Achado(OK, "bilhetes-do-dia",
                   f"Bilhetes de antes do jogo: {', '.join(tem)}")]


def limites_dos_bilhetes(conn, agora):
    """O que o gerador promete nunca fazer, nos ultimos 3 dias."""
    desde = (agora_em_brasilia(agora).date() - timedelta(days=2)).isoformat()
    achados = []
    demais = conn.execute(
        """
        SELECT b.dia, s.jogo, COUNT(DISTINCT b.ordem) AS n
        FROM bilhetes b JOIN bilhete_selecoes s ON s.dia = b.dia AND s.bilhete = b.ordem
        WHERE b.tipo != 'ao_vivo' AND b.dia >= ?
        GROUP BY b.dia, s.fixture_id HAVING n > ?
        """, (desde, MAXIMO_POR_JOGO)).fetchall()
    if demais:
        achados.append(Achado(ALERTA, "limite-por-jogo",
                              f"Jogo em mais de {MAXIMO_POR_JOGO} bilhetes do dia",
                              [f"{dia}: {jogo} em {n}" for dia, jogo, n in demais[:8]]))
    repetidos = conn.execute(
        """
        SELECT b.dia, s.jogo, s.chave, COUNT(*) AS n
        FROM bilhetes b JOIN bilhete_selecoes s ON s.dia = b.dia AND s.bilhete = b.ordem
        WHERE b.tipo != 'ao_vivo' AND b.dia >= ?
        GROUP BY b.dia, s.fixture_id, s.chave HAVING n > 1
        """, (desde,)).fetchall()
    if repetidos:
        achados.append(Achado(ALERTA, "mercado-repetido",
                              "O mesmo mercado do mesmo jogo em dois bilhetes do dia",
                              [f"{dia}: {jogo}, {chave} ({n}x)"
                               for dia, jogo, chave, n in repetidos[:8]]))
    ao_vivo = conn.execute(
        # As simples ao vivo, de ate 23/12/2026, tinham outro limite.
        "SELECT dia, COUNT(*) FROM bilhetes b WHERE tipo = 'ao_vivo' AND dia >= ? "
        "AND (SELECT COUNT(*) FROM bilhete_selecoes s WHERE s.dia = b.dia "
        "AND s.bilhete = b.ordem) > 1 "
        "GROUP BY dia HAVING COUNT(*) > ?", (desde, MAXIMO_AO_VIVO)).fetchall()
    if ao_vivo:
        achados.append(Achado(ALERTA, "limite-ao-vivo",
                              f"Mais de {MAXIMO_AO_VIVO} bilhetes ao vivo num dia",
                              [f"{dia}: {n}" for dia, n in ao_vivo]))
    atrasados = conn.execute(
        """
        SELECT b.dia, b.nome, s.jogo, s.inicio, b.criado_em
        FROM bilhetes b JOIN bilhete_selecoes s ON s.dia = b.dia AND s.bilhete = b.ordem
        WHERE b.tipo != 'ao_vivo' AND b.dia >= ?
          AND substr(s.inicio, 1, 19) < substr(b.criado_em, 1, 19)
        """, (desde,)).fetchall()
    if atrasados:
        achados.append(Achado(ALERTA, "bilhete-depois-do-inicio",
                              "Bilhete de antes do jogo montado com o jogo já começado",
                              [f"{dia} {nome}: {jogo} começou {inicio[:16]}, "
                               f"bilhete de {criado[:16]}"
                               for dia, nome, jogo, inicio, criado in atrasados[:8]]))
    curtos = conn.execute(
        """
        SELECT b.dia, b.nome, COUNT(DISTINCT s.fixture_id) AS n
        FROM bilhetes b JOIN bilhete_selecoes s ON s.dia = b.dia AND s.bilhete = b.ordem
        WHERE b.dia >= ? AND b.dia >= ?
        GROUP BY b.dia, b.ordem HAVING n < ?
        """, (desde, SO_MULTIPLAS_DESDE, MINIMO_DE_JOGOS)).fetchall()
    if curtos:
        achados.append(Achado(ALERTA, "bilhete-curto",
                              f"Bilhete com menos de {MINIMO_DE_JOGOS} jogos",
                              [f"{dia} {nome}: {n}" for dia, nome, n in curtos[:8]]))
    if not achados:
        achados.append(Achado(OK, "limites-dos-bilhetes",
                              "Bilhetes dentro dos limites (jogos, repetição, "
                              "ao vivo, horário) nos últimos 3 dias"))
    return achados


def vereditos(bilhetes_json):
    """Selo ou familia com acerto fora do esperado (mais de 2 desvios)."""
    if not bilhetes_json:
        return []
    fora = [(e["estrategia"], e) for e in bilhetes_json.get("estrategias", [])
            if e.get("veredito") in ("acima", "abaixo")]
    fora += [(f["familia"], f) for f in bilhetes_json.get("familias", [])
             if f.get("veredito") in ("acima", "abaixo")]
    if not fora:
        return [Achado(OK, "vereditos",
                       "Selos e famílias de mercado dentro do esperado "
                       "(ou aprendendo)")]
    detalhes = []
    for nome, e in fora:
        if "bateram" in e:
            detalhes.append(f"{nome}: {e['veredito']} do esperado - bateram "
                            f"{e['bateram']} de {e.get('conferidos')}, esperado "
                            f"{e.get('bateram_esperado', 0):.1f}")
        else:
            detalhes.append(f"{nome}: {e['veredito']} do esperado - previsto "
                            f"{e.get('previsto', 0):.0%}, aconteceu "
                            f"{e.get('aconteceu', 0):.0%} "
                            f"({e.get('mercados')} mercados)")
    return [Achado(AVISO, "vereditos",
                   f"{len(fora)} selo(s)/família(s) fora do esperado", detalhes)]


def _dias_recentes(agora):
    hoje = agora_em_brasilia(agora).date()
    return {(hoje + timedelta(days=1)).isoformat(),
            hoje.isoformat(), (hoje - timedelta(days=1)).isoformat()}


def bilhetes_coerentes(bilhetes_json, conn, agora):
    """O estado de cada bilhete bate com a situacao, e o arquivo com o banco."""
    if not bilhetes_json:
        return []
    achados = []
    lista = bilhetes_json.get("bilhetes") or []
    tortos = [f"{b['dia']} {b['nome']}: {b['situacao']} mas mostra "
              f"{b['estado']['resultado']}" for b in lista
              if b.get("situacao") in DECIDIDO and b.get("estado")
              and b["estado"]["resultado"] != DECIDIDO[b["situacao"]]]
    if tortos:
        achados.append(Achado(ALERTA, "estado-dos-bilhetes",
                              f"{len(tortos)} bilhete(s) com a cor errada na tela",
                              tortos[:10]))
    dias = _dias_recentes(agora)
    no_arquivo = Counter(b["dia"] for b in lista
                         if b.get("origem") == "automatico" and b["dia"] in dias)
    marcas = ",".join("?" * len(dias))
    no_banco = Counter(dict(conn.execute(
        f"SELECT dia, COUNT(*) FROM bilhetes WHERE dia IN ({marcas}) "
        "AND origem = 'automatico' GROUP BY dia",
        sorted(dias)).fetchall()))
    if no_arquivo != no_banco:
        achados.append(Achado(ALERTA, "arquivo-x-banco",
                              "O bilhetes.json não tem os bilhetes que o banco tem",
                              [f"{d}: {no_banco[d]} no banco, "
                               f"{no_arquivo[d]} no arquivo" for d in sorted(dias)
                               if no_banco[d] != no_arquivo[d]]))
    limite = agora - timedelta(hours=HORAS_PRESO)
    presos = [f"{b['dia']} {b['nome']}" for b in lista
              if b.get("situacao") == "aguardando" and b.get("selecoes")
              and max(data(s["inicio"]) for s in b["selecoes"]) < limite]
    if presos:
        achados.append(Achado(AVISO, "bilhetes-presos",
                              f"{len(presos)} bilhete(s) aguardando com os jogos "
                              f"encerrados há mais de {HORAS_PRESO}h", presos[:10]))
    if not achados:
        achados.append(Achado(OK, "bilhetes-coerentes",
                              "Bilhetes: tela, banco e conferência batem"))
    return achados


def decididos_que_mudaram(antes, depois):
    """
    Bilhete decidido na execucao anterior que mudou ou sumiu nesta: o que a
    tela mostrou como bateu/caiu nao volta atras. `antes` e o bilhetes.json
    do comeco da execucao (o ramo dados de antes).
    """
    if not antes or not depois:
        return []
    agora_por_id = {b.get("id"): b for b in depois.get("bilhetes") or []}
    mudaram = []
    for b in antes.get("bilhetes") or []:
        if b.get("situacao") not in DECIDIDO:
            continue
        novo = agora_por_id.get(b.get("id"))
        if novo is None:
            mudaram.append(f"{b['dia']} {b['nome']}: era {b['situacao']}, sumiu")
        elif novo.get("situacao") != b["situacao"]:
            mudaram.append(f"{b['dia']} {b['nome']}: era {b['situacao']}, "
                           f"agora {novo.get('situacao')}")
    if mudaram:
        return [Achado(ALERTA, "decididos-mudaram",
                       f"{len(mudaram)} bilhete(s) decidido(s) mudaram desde a "
                       "execução anterior", mudaram[:10])]
    return [Achado(OK, "decididos-mudaram",
                   "Nenhum bilhete decidido mudou desde a execução anterior")]
