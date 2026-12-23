"""
Um jogo, cinco fontes: quem e quem, e qual placar vale.

Cada fonte da um id ao mesmo jogo (football-data.org: centenas de milhares;
planilha da football-data.co.uk: 900 milhoes e o hash; FotMob, ate 12/2026: 3
bilhoes e o id de la; BSD: 8 bilhoes e o id de la; Flashscore: texto). A
previsao nasce com o id da fonte que listou o jogo, e o placar pode
chegar por outra - a planilha parou em 20/09/2026 e 36 horas de jogos
ficaram sem placar que o FotMob ja tinha. Aqui mora o que liga as fontes (o
casamento por liga, dia e nomes) e a regra de quem tem razao
quando duas fontes tem o mesmo jogo (a precedencia). So calcula: quem le e
grava no banco e banco/identidade.py.

Uma observacao e um dict:

    fonte        a fonte do ID (football-data.org, planilha, bsd, fotmob, flashscore)
    id           o id nessa fonte (texto)
    liga         o nome da liga no projeto (igual em todas as fontes)
    casa, fora   os nomes como a fonte escreve
    data         ISO, em UTC
    gols         (casa, fora) no fim do jogo, ou None se a fonte nao tem placar
    gols_ht      (casa, fora) no intervalo, ou None
    placar_de    quem de fato deu o placar, se nao for a fonte do id (o
                 calendario do FotMob dava placar com id de planilha)

Os grupos saem sempre dos dados de agora (nada de "ja estava ligado"): um
casamento errado se desfaz sozinho quando os dados mudam.
"""

from datetime import UTC, date, datetime, timedelta

from fontes import fonte_bsd as bsd
from fontes import fonte_football_data_uk as planilhas
from fontes import pares_bsd
from nucleo.nomes_de_times import limpar, semelhanca

FOOTBALL_DATA_ORG = "football-data.org"
BSD = "bsd"
FOTMOB = "fotmob"
PLANILHA = "planilha"
FLASHSCORE = "flashscore"

# Os jogos que vieram do FotMob (ate 12/2026) seguem no banco com este id.
BASE_DO_FOTMOB = 3_000_000_000

# Quem tem razao no placar, do primeiro ao ultimo: a football-data.org e a
# fonte oficial; a BSD traz o mesmo jogo minutos depois do apito, e o FotMob so
# aparece nos jogos de ate 12/2026; a planilha chega dias depois; o
# Flashscore so entra quando as outras nao tem nada.
PRECEDENCIA_DO_PLACAR = (FOOTBALL_DATA_ORG, BSD, FOTMOB, PLANILHA, FLASHSCORE)
# Chutes, escanteios, cartoes, faltas e defesas: a BSD tem o jogo inteiro; o
# Flashscore completa onde ela so tem o placar; a planilha e a ultima (so as
# ligas europeias, e chega atrasada). O Flashscore chega dentro do resumo da
# BSD (coleta/da_bsd/historico.completar_com_flashscore, que so completa o que
# ela nao tem): na hora de conferir ele ja e "a BSD".
PRECEDENCIA_DAS_ESTATISTICAS = (BSD, FOTMOB, FLASHSCORE, PLANILHA)

# Duas observacoes sao o mesmo jogo se cada time de uma tem esta semelhanca
# (nucleo.nomes_de_times.semelhanca) com o da outra; e, se os placares
# diferem, so com nomes quase iguais (nao se junta dois jogos diferentes para
# depois reclamar que discordam).
NOTA_MINIMA = 0.5
NOTA_MINIMA_SE_OS_PLACARES_DIFEREM = 0.85
# Apelido conferido a mao (o Atletico Mineiro da BSD e o CA Mineiro): quase
# certeza, abaixo do nome igual.
APELIDO_VALE = 0.95
# Nota a partir da qual um time conta como o mesmo (nome igual ou um dentro do
# outro: "Lens" em "Racing Club de Lens"), e o tamanho
# minimo da palavra que prova alguma coisa ("FC" e "AC" nao provam).
NOTA_DO_IGUAL = 0.7
PALAVRA_MINIMA = 4
# Dia em Brasilia com um dia de folga (o fuso muda o dia do jogo da noite), e
# a distancia maxima entre os horarios quando as duas fontes dao a hora.
DIAS_DE_FOLGA = 1
HORAS_DE_FOLGA = 36

BRASILIA = timedelta(hours=-3)


def fonte_do_id(fixture_id):
    """A fonte de um id do projeto, pela faixa dele."""
    numero = int(fixture_id)
    if numero >= bsd.BASE_ID:
        return BSD
    if numero >= BASE_DO_FOTMOB:
        return FOTMOB
    if numero >= planilhas.BASE_ID:
        return PLANILHA
    return FOOTBALL_DATA_ORG


def fonte_do_placar(linha):
    """De onde veio o placar de uma linha de resultado: a marca, ou a faixa do id."""
    return linha.get("fonte_do_placar") or fonte_do_id(linha["fixture_id"])


def observacao(fonte, id_, liga, casa, fora, data, gols=None, gols_ht=None,
               placar_de=None):
    """Uma observacao no formato do cabecalho deste modulo."""
    return {"fonte": fonte, "id": str(id_), "liga": liga, "casa": casa, "fora": fora,
            "data": str(data), "gols": gols, "gols_ht": gols_ht,
            "placar_de": placar_de}


def instante(texto):
    quando = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    return quando if quando.tzinfo else quando.replace(tzinfo=UTC)


def dia_em_brasilia(texto) -> date:
    return (instante(texto) + BRASILIA).date()


def _tem_hora(obs):
    """A planilha so da o dia (meia-noite); as outras dao a hora do jogo."""
    return obs["fonte"] != PLANILHA


def nota_do_par(a, b):
    """
    O quanto duas observacoes de fontes diferentes sao o mesmo jogo, de 0 a
    1 (0: nao sao). Mesma liga, dia (com folga), horario (quando os dois tem)
    e os dois times parecidos; o pior dos dois times e a nota.
    """
    if a["liga"] != b["liga"] or a["fonte"] == b["fonte"]:
        return 0.0
    dias = abs((dia_em_brasilia(a["data"]) - dia_em_brasilia(b["data"])).days)
    if dias > DIAS_DE_FOLGA:
        return 0.0
    if _tem_hora(a) and _tem_hora(b):
        horas = abs((instante(a["data"]) - instante(b["data"])).total_seconds()) / 3600
        if horas > HORAS_DE_FOLGA:
            return 0.0
    lados = (("casa", "fora"), ("fora", "casa"))
    nota_casa = _nota_do_time(a["casa"], b["casa"])
    nota_fora = _nota_do_time(a["fora"], b["fora"])
    nota = min(nota_casa, nota_fora)
    # Um dos times e o mesmo sem duvida e o outro so abrevia ("Brest" e "Stade
    # Brestois 29", "Lyon" e "Olympique Lyonnais"): na mesma liga um time nao
    # joga duas vezes no mesmo dia, entao basta o outro nome ter uma palavra
    # parecida.
    for certo, duvidoso in lados:
        if (nota < NOTA_MINIMA and _nota_do_time(a[certo], b[certo]) >= NOTA_DO_IGUAL
                and _palavra_parecida(a[duvidoso], b[duvidoso])):
            nota = NOTA_MINIMA
    minimo = NOTA_MINIMA
    if a.get("gols") and b.get("gols") and tuple(a["gols"]) != tuple(b["gols"]):
        minimo = NOTA_MINIMA_SE_OS_PLACARES_DIFEREM
    return nota if nota >= minimo else 0.0


def _palavra_parecida(x, y):
    """Uma palavra em comum, ou que comeca a outra (de 4 letras ou mais)."""
    return any(
        len(p) >= PALAVRA_MINIMA and len(q) >= PALAVRA_MINIMA
        and (p.startswith(q) or q.startswith(p))
        for p in limpar(x).split() for q in limpar(y).split())


def _nota_do_time(x, y):
    """A semelhanca dos nomes, ou o apelido escrito a mao (pares_bsd.APELIDOS)."""
    nota = semelhanca(x, y)
    if nota < APELIDO_VALE and (
            semelhanca(pares_bsd.APELIDOS.get(x, ""), y) == 1.0
            or semelhanca(pares_bsd.APELIDOS.get(y, ""), x) == 1.0):
        return APELIDO_VALE
    return nota


class _Grupos:
    """Uniao de grupos, com a regra de uma observacao por fonte em cada um."""

    def __init__(self, tamanho, fontes):
        self.pai = list(range(tamanho))
        self.fontes = [{fonte} for fonte in fontes]

    def raiz(self, i):
        while self.pai[i] != i:
            self.pai[i] = self.pai[self.pai[i]]
            i = self.pai[i]
        return i

    def pode_unir(self, i, j):
        a, b = self.raiz(i), self.raiz(j)
        return a != b and not (self.fontes[a] & self.fontes[b])

    def unir(self, i, j):
        a, b = self.raiz(i), self.raiz(j)
        self.pai[b] = a
        self.fontes[a] |= self.fontes[b]


def agrupar(observacoes):
    """
    Os grupos de observacoes que sao o mesmo jogo: lista de listas de
    posicoes, na ordem da primeira de cada uma. Junta primeiro os pares de
    nota mais alta, e um grupo tem no maximo uma observacao por fonte - e por
    isso o nome igual vence o que so contem o outro. Sai sempre dos dados que
    recebe: nada fica ligado de uma vez para outra.
    """
    grupos = _Grupos(len(observacoes), (o["fonte"] for o in observacoes))
    por_liga: dict = {}
    for i, o in enumerate(observacoes):
        por_liga.setdefault(o["liga"], []).append(i)
    pares = []
    for posicoes in por_liga.values():
        for n, i in enumerate(posicoes):
            for j in posicoes[n + 1:]:
                if grupos.pode_unir(i, j):
                    nota = nota_do_par(observacoes[i], observacoes[j])
                    if nota:
                        pares.append((-nota, i, j))
    for _, i, j in sorted(pares):
        if grupos.pode_unir(i, j):
            grupos.unir(i, j)
    saida: dict = {}
    for i in range(len(observacoes)):
        saida.setdefault(grupos.raiz(i), []).append(i)
    return sorted(saida.values())


def _quem_deu(obs):
    return obs.get("placar_de") or obs["fonte"]


def _posicao(obs):
    quem = _quem_deu(obs)
    return (PRECEDENCIA_DO_PLACAR.index(quem) if quem in PRECEDENCIA_DO_PLACAR
            else len(PRECEDENCIA_DO_PLACAR))


def escolher_placar(membros):
    """
    O placar de um jogo entre as observacoes dele: o da fonte de maior
    precedencia que tem placar. Devolve None se nenhuma tem, ou
    {gols, gols_ht, fonte, id, divergencias} (id: o da observacao escolhida
    na fonte dela): o intervalo e o da primeira fonte
    que o tem (nao precisa ser a do placar - a football-data.org nao o da
    nas ligas do FotMob), e `divergencias` lista [(fonte, gols)] das que
    discordam do final - quem chama registra, nunca escolhe calado.
    """
    com_placar = sorted((m for m in membros if m.get("gols")), key=_posicao)
    if not com_placar:
        return None
    escolhida = com_placar[0]
    gols = tuple(escolhida["gols"])
    com_intervalo = next((m for m in com_placar if m.get("gols_ht")), None)
    return {
        "gols": gols,
        "gols_ht": tuple(com_intervalo["gols_ht"]) if com_intervalo else None,
        "fonte": _quem_deu(escolhida),
        "id": escolhida["id"],
        "divergencias": [(_quem_deu(m), tuple(m["gols"])) for m in com_placar[1:]
                         if tuple(m["gols"]) != gols],
    }


def por_precedencia(candidatos, ordem=PRECEDENCIA_DAS_ESTATISTICAS):
    """
    (fonte, valor) do primeiro candidato da `ordem` que tem valor, de um
    dict {fonte: valor ou None}; None se nenhum tem. Fonte fora da ordem
    nao vale.
    """
    for fonte in ordem:
        if candidatos.get(fonte) is not None:
            return fonte, candidatos[fonte]
    return None
