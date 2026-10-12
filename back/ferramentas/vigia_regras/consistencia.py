"""
A validacao cruzada: o que cada fonte isolada acerta e a juncao estraga
(12/10/2026: o TRA United com dois jogos no mesmo horario; um bilhete com a
mesma perna duas vezes). Os contratos de fontes/contratos.py so conferem o
formato de cada fonte; aqui se cruza o que ja esta no banco.

Sete regras, todas em consulta agregada (nada de consulta por jogo):

  1. jogo_duplicado: mesma liga, mesmo dia (Brasilia) e o mesmo par de times
     (em qualquer ordem) com ids diferentes. Complementa omissao.jogos_duplicados,
     que so pega mesma hora exata e nomes parecidos (nao iguais) dos ultimos 14 dias;
  2. time_em_dois_jogos: o mesmo time, na mesma liga, em dois jogos com menos
     de 2h entre os inicios (um jogo dura mais que isso);
  3. placar_impossivel: gols negativos ou acima de 15, gol de lance maior que o
     placar final (ALERTA); placar de jogo que so comeca mais de 3h adiante (AVISO);
  4. sem_placar_atrasado: jogo comecado entre 3h e 26h atras sem placar e fora de
     jogos_fora_de_jogo. Acima de 26h quem cuida e jogos.jogos_sem_placar (nao
     repetido aqui); o que ficou faltando e a janela anterior, so com 3 ou mais;
  5. bilhete_incoerente: a mesma selecao (jogo + mercado) duas vezes no mesmo
     bilhete, duas selecoes do mesmo jogo num bilhete automatico (a chance
     sairia multiplicada como se fossem independentes) e chance fora de (0, 1];
  6. mercado_x_placar: mercado conferido de jogo sem placar, ou conferido ao
     contrario do que o oraculo (modelo/gols/conferencia.py) diz do placar;
  7. previsao_reescrita: gols so de um lado, ou jogo anterior em mais de 1 dia
     a criacao da previsao que ja tem placar (dado reescrito).

So biblioteca padrao e o oraculo de conferencia (que nao importa mais nada).
"""

import re
import sqlite3
import unicodedata
from collections import defaultdict
from datetime import timedelta

from ferramentas.vigia_regras import (
    ALERTA,
    AVISO,
    BRASILIA,
    OK,
    Achado,
    data,
)
from ferramentas.vigia_regras.omissao import DIAS_PARA_TRAS, FORMATO
from modelo.gols.conferencia import VERIFICADORES, conferir_no_fim

# Os jogos olhados nas regras 1 e 2: dos ultimos 14 dias (omissao.DIAS_PARA_TRAS)
# em diante. As regras 3, 6 e 7 olham os ultimos 30 dias: defeito velho sai da
# conta em vez de manter o alerta aberto para sempre (e a consulta nao cresce).
DIAS_CONFERIDOS = 30
# Mesmo par de times na mesma liga com menos que isto entre os inicios: a mesma
# partida duas vezes (cobre uma fonte em UTC e outra em outro fuso, que viram
# o dia).
DUPLICADO_ATE = timedelta(hours=12)
# Dois jogos do mesmo time com menos que isto entre os inicios nao cabem.
ENTRE_JOGOS_DO_TIME = timedelta(hours=2)
# Placar de um lado acima disto nao e futebol, e dado quebrado.
GOLS_MAXIMOS = 15
# Placar de jogo que so comeca daqui a mais que isto: data errada ou
# placar de outro jogo. (Ao vivo, o jogo ja comecou: data <= agora.)
PLACAR_ADIANTE = timedelta(hours=3)
# Jogo sem placar: janela do "a fonte atrasou" e quantos para avisar.
SEM_PLACAR_DEPOIS_DE = timedelta(hours=3)
SEM_PLACAR_ATE = timedelta(hours=26)
SEM_PLACAR_MINIMO = 3
# Bilhete: alerta se e dos ultimos 3 dias (o gerador acabou de errar), aviso
# se mais velho (ate 21 dias: ja erraram, o historico mostra).
BILHETE_RECENTE_DIAS = 3
BILHETE_ANTIGO_DIAS = 21
# Previsao conferida com jogo anterior a criacao por mais que isto.
JOGO_ANTES_DA_PREVISAO = timedelta(days=1)
MOSTRAR = 8


def _formato(quando):
    return quando.strftime(FORMATO)


def _normal(nome):
    """Nome de time sem acento, caixa nem pontuacao."""
    sem_acento = unicodedata.normalize("NFKD", str(nome)).encode("ascii", "ignore")
    return re.sub(r"[^a-z0-9]", "", sem_acento.decode().lower())


def _lista(linhas, total=None):
    mais = (total or len(linhas)) - MOSTRAR
    return linhas[:MOSTRAR] + ([f"... e mais {mais}"] if mais > 0 else [])


def _jogos_recentes(conn, agora):
    de = _formato(agora - timedelta(days=DIAS_PARA_TRAS))
    return conn.execute(
        "SELECT fixture_id, liga, data_jogo, casa, fora FROM previsoes "
        "WHERE substr(data_jogo, 1, 19) >= ? ORDER BY liga, data_jogo", (de,)
    ).fetchall()


def jogo_duplicado(conn, agora):
    por_par = defaultdict(list)
    for fixture_id, liga, quando, casa, fora in _jogos_recentes(conn, agora):
        par = tuple(sorted((_normal(casa), _normal(fora))))
        por_par[(liga, par)].append((data(quando), fixture_id, casa, fora))
    repetidos = []
    for (liga, _par), jogos in por_par.items():
        jogos.sort()
        grupo = [jogos[0]]
        for jogo in jogos[1:]:
            if jogo[0] - grupo[-1][0] < DUPLICADO_ATE:
                grupo.append(jogo)
                continue
            if len(grupo) > 1:
                repetidos.append((liga, grupo))
            grupo = [jogo]
        if len(grupo) > 1:
            repetidos.append((liga, grupo))
    repetidos.sort(key=lambda x: x[1][0][0])
    return [Achado(AVISO, "consistencia-jogo-duplicado",
                   f"{len(repetidos)} jogo(s) com o mesmo par de times, na mesma "
                   "liga e a menos de 12h, com ids diferentes",
                   _lista([f"{liga}: {g[0][2]} x {g[0][3]} (ids "
                           f"{', '.join(str(x[1]) for x in g)}; "
                           f"{', '.join(f'{x[0]:%d/%m %H:%M}Z' for x in g)})"
                           for liga, g in repetidos])
                   + ["Provável: duas fontes listando a mesma partida, ou data "
                      "errada numa delas (conferência e bilhete contam duas vezes)."])
            ] if repetidos else []


def time_em_dois_jogos(conn, agora):
    por_time = defaultdict(list)
    for _id, liga, quando, casa, fora in _jogos_recentes(conn, agora):
        jogo = (data(quando), f"{casa} x {fora}",
                tuple(sorted((_normal(casa), _normal(fora)))))
        for time in (casa, fora):
            por_time[(liga, _normal(time))].append((*jogo, time))
    colisoes = []
    for (liga, _), lista in por_time.items():
        lista.sort()
        for i, (inicio_b, jogo_b, par_b, time) in enumerate(lista):
            # Todos os anteriores a menos de 2h (nao so o vizinho): tres jogos
            # sobrepostos acusam os tres pares.
            for inicio_a, jogo_a, par_a, _ in reversed(lista[:i]):
                if inicio_b - inicio_a >= ENTRE_JOGOS_DO_TIME:
                    break
                # O mesmo par nos dois sentidos e duplicata (regra 1), nao conflito.
                if par_a != par_b:
                    colisoes.append((
                        inicio_b - inicio_a, inicio_a,
                        f"{liga}: {time} em {jogo_a} ({inicio_a:%d/%m %H:%M}Z) e "
                        f"{jogo_b} ({inicio_b:%d/%m %H:%M}Z)"))
    return [Achado(AVISO, "consistencia-time-em-dois-jogos",
                   f"{len(colisoes)} caso(s) de time em dois jogos a menos de 2h "
                   "um do outro",
                   _lista([texto for _, _, texto in sorted(colisoes)], len(colisoes))
                   + ["Do mais apertado ao mais folgado. Provável: horário provisório "
                      "da fonte (mesma hora para a rodada toda) ou time errado."])
            ] if colisoes else []


def _desde(agora):
    return _formato(agora - timedelta(days=DIAS_CONFERIDOS))


def placar_impossivel(conn, agora):
    achados = []
    desde = _desde(agora)
    absurdos = conn.execute(
        "SELECT liga, casa, fora, data_jogo, gols_casa, gols_fora FROM previsoes "
        "WHERE (gols_casa < 0 OR gols_fora < 0 OR gols_casa > ? OR gols_fora > ?) "
        "AND substr(data_jogo, 1, 19) >= ?", (GOLS_MAXIMOS, GOLS_MAXIMOS, desde)
    ).fetchall()
    # Lance de gol com placar acima do final: o intervalo/andamento nao cabe no fim.
    lances = conn.execute(
        """
        SELECT p.liga, p.casa, p.fora, p.data_jogo, p.gols_casa, p.gols_fora,
               MAX(l.placar_casa), MAX(l.placar_fora)
        FROM lances l JOIN previsoes p ON p.fixture_id = l.fixture_id
        WHERE p.gols_casa IS NOT NULL AND p.gols_fora IS NOT NULL
          AND l.tipo IN ('gol', 'gol_contra') AND substr(p.data_jogo, 1, 19) >= ?
        GROUP BY l.fixture_id
        HAVING MAX(l.placar_casa) > p.gols_casa OR MAX(l.placar_fora) > p.gols_fora
        """, (desde,)).fetchall()
    if absurdos or lances:
        achados.append(Achado(
            ALERTA, "consistencia-placar-impossivel",
            f"{len(absurdos) + len(lances)} jogo(s) com placar impossível",
            _lista([f"{liga}: {casa} x {fora} ({quando[:10]}) placar {gc}x{gf}"
                    for liga, casa, fora, quando, gc, gf in absurdos]
                   + [f"{liga}: {casa} x {fora} ({quando[:10]}) final {gc}x{gf}, mas "
                      f"os lances chegam a {lc}x{lf}"
                      for liga, casa, fora, quando, gc, gf, lc, lf in lances])
            + ["Provável: placar de outro jogo, ou do jogo errado no par de fontes."]))
    limite = _formato(agora + PLACAR_ADIANTE)
    adiante = conn.execute(
        "SELECT liga, casa, fora, data_jogo, gols_casa, gols_fora FROM previsoes "
        "WHERE gols_casa IS NOT NULL AND substr(data_jogo, 1, 19) > ? "
        "ORDER BY data_jogo", (limite,)).fetchall()
    if adiante:
        achados.append(Achado(
            AVISO, "consistencia-placar-adiantado",
            f"{len(adiante)} jogo(s) com placar e data daqui a mais de 3h",
            _lista([f"{liga}: {casa} x {fora} marcado {quando[:16]}Z, placar "
                    f"{gc}x{gf}" for liga, casa, fora, quando, gc, gf in adiante])
            + ["Provável: a data guardada está errada (o jogo já foi), ou a fonte "
               "mandou o placar de outra partida."]))
    return achados


def sem_placar_atrasado(conn, agora):
    de, ate = _formato(agora - SEM_PLACAR_ATE), _formato(agora - SEM_PLACAR_DEPOIS_DE)
    # Mesmo critério de jogos.jogos_sem_placar: cancelado/adiado fica de fora, e o
    # remarcado para depois volta a contar.
    linhas = conn.execute(
        """
        SELECT liga, casa, fora, data_jogo FROM previsoes p
        WHERE gols_casa IS NULL AND substr(data_jogo, 1, 19) >= ?
          AND substr(data_jogo, 1, 19) < ?
          AND NOT EXISTS (SELECT 1 FROM jogos_fora_de_jogo f
                          WHERE f.fixture_id = p.fixture_id AND (f.inicio IS NULL
                          OR substr(f.inicio, 1, 16) >= substr(p.data_jogo, 1, 16)))
        ORDER BY data_jogo DESC
        """, (de, ate)).fetchall()
    if len(linhas) < SEM_PLACAR_MINIMO:
        return []
    return [Achado(AVISO, "consistencia-sem-placar-atrasado",
                   f"{len(linhas)} jogo(s) começaram há mais de 3h e ainda sem placar",
                   _lista([f"{liga}: {casa} x {fora} ({quando[:16]}Z)"
                           for liga, casa, fora, quando in linhas])
                   + ["Passa de 26h e vira o alerta 'sem-placar'. Antes disso é "
                      "fonte atrasada ou jogo adiado que ainda não entrou em "
                      "jogos_fora_de_jogo."])]


def bilhete_incoerente(conn, agora):
    hoje = (agora + BRASILIA).date()
    recente = (hoje - timedelta(days=BILHETE_RECENTE_DIAS - 1)).isoformat()
    desde = (hoje - timedelta(days=BILHETE_ANTIGO_DIAS)).isoformat()
    achados = []
    base = ("FROM bilhete_selecoes s JOIN bilhetes b ON b.dia = s.dia "
            "AND b.ordem = s.bilhete WHERE s.dia >= ? ")
    repetidas = conn.execute(
        f"SELECT s.dia, b.nome, s.jogo, s.chave, COUNT(*) {base} "
        "GROUP BY s.dia, s.bilhete, s.fixture_id, s.chave HAVING COUNT(*) > 1 "
        "ORDER BY s.dia DESC", (desde,)).fetchall()
    # Duas selecoes do mesmo jogo (mercados diferentes) so no automatico: o
    # gerador promete uma por jogo; a "Criar aposta" junta numa selecao so.
    mesmo_jogo = conn.execute(
        f"SELECT s.dia, b.nome, s.jogo, COUNT(*) {base} AND b.origem = 'automatico' "
        "GROUP BY s.dia, s.bilhete, s.fixture_id HAVING COUNT(DISTINCT s.chave) > 1 "
        "ORDER BY s.dia DESC", (desde,)).fetchall()
    itens = ([(d, f"{d} {n}: {j}, {c} ({k}x no mesmo bilhete)")
              for d, n, j, c, k in repetidas]
             + [(d, f"{d} {n}: {j} com {k} seleções do mesmo jogo")
                for d, n, j, k in mesmo_jogo])
    novos = [t for d, t in itens if d >= recente]
    velhos = [t for d, t in itens if d < recente]
    for nivel, grupo, quando in ((ALERTA, novos, "nos últimos 3 dias"),
                                 (AVISO, velhos, "mais velho (até 21 dias)")):
        if grupo:
            achados.append(Achado(
                nivel, "consistencia-bilhete-perna",
                f"Bilhete com a mesma perna repetida ou duas do mesmo jogo, {quando}",
                _lista(grupo) + ["A chance do bilhete multiplica as pernas como "
                                 "independentes; pernas do mesmo jogo andam juntas."]))
    fora = conn.execute(
        f"SELECT s.dia, b.nome, s.jogo, s.chave, s.prob {base} "
        "AND (s.prob IS NULL OR s.prob <= 0 OR s.prob > 1) ORDER BY s.dia DESC",
        (recente,)).fetchall()
    if fora:
        achados.append(Achado(
            ALERTA, "consistencia-bilhete-prob",
            f"{len(fora)} seleção(ões) de bilhete com chance fora de (0, 1]",
            _lista([f"{d} {n}: {j}, {c} chance {p}" for d, n, j, c, p in fora])))
    return achados


def mercado_x_placar(conn, agora):
    desde = _desde(agora)
    sem_placar = conn.execute(
        """
        SELECT p.liga, p.casa, p.fora, p.data_jogo, COUNT(*)
        FROM mercados m JOIN previsoes p ON p.fixture_id = m.fixture_id
        WHERE m.bateu IS NOT NULL AND (p.gols_casa IS NULL OR p.gols_fora IS NULL)
          AND substr(p.data_jogo, 1, 19) >= ?
        GROUP BY m.fixture_id
        """, (desde,)).fetchall()
    # Poucas combinacoes de (mercado, placar, bateu) cobrem as dezenas de milhares
    # de linhas: o oraculo julga cada combinacao uma vez, e so as erradas voltam
    # ao banco para dizer de que jogo sao. So conta o que o placar final decide
    # (mercado de intervalo sem o intervalo volta None do oraculo).
    erradas = [(chave, bateu, gc, gf) for chave, bateu, gc, gf in conn.execute(
        "SELECT DISTINCT m.chave, m.bateu, p.gols_casa, p.gols_fora "
        "FROM mercados m JOIN previsoes p ON p.fixture_id = m.fixture_id "
        "WHERE m.bateu IS NOT NULL AND p.gols_casa IS NOT NULL "
        "AND p.gols_fora IS NOT NULL AND substr(p.data_jogo, 1, 19) >= ?",
        (desde,)) if chave in VERIFICADORES
        and conferir_no_fim(chave, gc, gf) not in (None, bool(bateu))]
    contrarios = defaultdict(list)
    total = 0
    for chave, bateu, gc, gf in erradas:
        for liga, casa, fora, quando in conn.execute(
                "SELECT p.liga, p.casa, p.fora, p.data_jogo FROM mercados m "
                "JOIN previsoes p ON p.fixture_id = m.fixture_id WHERE m.chave = ? "
                "AND m.bateu = ? AND p.gols_casa = ? AND p.gols_fora = ? "
                "AND substr(p.data_jogo, 1, 19) >= ?",
                (chave, bateu, gc, gf, desde)):
            total += 1
            contrarios[(liga, casa, fora, quando[:10], gc, gf)].append(chave)
    achados = []
    if sem_placar:
        achados.append(Achado(
            ALERTA, "consistencia-mercado-sem-placar",
            f"{len(sem_placar)} jogo(s) com mercado conferido e sem placar",
            _lista([f"{liga}: {casa} x {fora} ({quando[:10]}), {n} mercado(s)"
                    for liga, casa, fora, quando, n in sem_placar])
            + ["O placar foi apagado ou trocado depois da conferência."]))
    if contrarios:
        achados.append(Achado(
            ALERTA, "consistencia-mercado-contra-placar",
            f"{total} mercado(s) conferidos ao contrário do placar, em "
            f"{len(contrarios)} jogo(s)",
            _lista([f"{liga}: {casa} x {fora} ({quando}) {gc}x{gf}: "
                    f"{', '.join(chaves[:4])}"
                    for (liga, casa, fora, quando, gc, gf), chaves
                    in contrarios.items()],
                   len(contrarios))
            + ["Comparado com modelo/gols/conferencia.py: o placar mudou depois "
               "de conferir, ou a conferência errou."]))
    return achados


def previsao_reescrita(conn, agora):
    achados = []
    desde = _desde(agora)
    meio = conn.execute(
        "SELECT liga, casa, fora, data_jogo, gols_casa, gols_fora FROM previsoes "
        "WHERE (gols_casa IS NULL) != (gols_fora IS NULL) "
        "AND substr(data_jogo, 1, 19) >= ?", (desde,)).fetchall()
    if meio:
        achados.append(Achado(
            ALERTA, "consistencia-placar-pela-metade",
            f"{len(meio)} jogo(s) com gols de um lado só",
            _lista([f"{liga}: {casa} x {fora} ({quando[:10]}) {gc}x{gf}"
                    for liga, casa, fora, quando, gc, gf in meio])))
    # criado_em e atualizado_em trazem fuso (+00:00); data_jogo termina em Z.
    antes = conn.execute(
        "SELECT liga, casa, fora, data_jogo, criado_em FROM previsoes "
        "WHERE gols_casa IS NOT NULL AND substr(data_jogo, 1, 19) >= ? "
        "AND julianday(substr(data_jogo, 1, 19)) "
        "< julianday(substr(criado_em, 1, 19)) - ? ORDER BY data_jogo DESC",
        (desde, JOGO_ANTES_DA_PREVISAO.days)).fetchall()
    if antes:
        achados.append(Achado(
            AVISO, "consistencia-previsao-reescrita",
            f"{len(antes)} previsão(ões) criada(s) mais de 1 dia depois do jogo",
            _lista([f"{liga}: {casa} x {fora} (jogo {quando[:16]}Z, previsão "
                    f"{criado[:16]})" for liga, casa, fora, quando, criado in antes])
            + ["Previsão feita depois do jogo não prova nada: dado reescrito."]))
    return achados


REGRAS = (jogo_duplicado, time_em_dois_jogos, placar_impossivel,
          sem_placar_atrasado, bilhete_incoerente, mercado_x_placar,
          previsao_reescrita)


def validacao_cruzada(conn, agora):
    """As sete regras; cada uma isolada para um banco antigo nao calar as outras."""
    achados = []
    for regra in REGRAS:
        try:
            achados += regra(conn, agora)
        except sqlite3.OperationalError as erro:
            achados.append(Achado(AVISO, f"consistencia-{regra.__name__}",
                                  f"Não deu para conferir {regra.__name__}",
                                  [str(erro)]))
    return achados or [Achado(OK, "consistencia", "Fontes e bilhetes se cruzam "
                              "sem contradição (7 regras de consistência)")]
