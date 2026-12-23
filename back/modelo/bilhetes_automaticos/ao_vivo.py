"""
Os bilhetes ao vivo: montados com o jogo rolando, com a chance do minuto e
do placar (modelo/ao_vivo.py). A simples de cada jogo em cada momento e os
de varios jogos, ate MAXIMO_AO_VIVO no dia.
"""

import logging
import math
from collections import namedtuple
from datetime import datetime, timedelta

from modelo import bilhetes
from modelo.bilhetes_automaticos.comum import VALOR, Faixa, Usos, _agora_utc
from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS, MERCADOS_OFERECIDOS

log = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Os ao vivo
# --------------------------------------------------------------------------
#
# Ate tres simples por jogo, uma em cada MOMENTO: no 1o tempo (gols ate o
# intervalo, mais cartao, escanteio, chute...), no comeco do 2o e na reta
# final (os do jogo inteiro). O pipeline leve (atualizar_ao_vivo.py) passa
# de 10 em 10 minutos e, a cada vez, monta a do momento em que cada jogo
# esta, se ele ainda nao tem, no nivel com menos bilhetes. A chance e a de
# agora - do minuto, do placar e do que ja saiu (modelo.ao_vivo) - e o
# mercado e conferido como os outros. Testa o modelo com o jogo andando, que
# nenhum outro bilhete mede.
#
# As vagas dos ao vivo sao so deles: um jogo que ja esta na simples e em
# duas multiplas de antes do jogo ainda ganha os seus (ate 27/09/2026 as
# tres vagas do dia eram as mesmas, e o ao vivo quase nunca cabia). E ao
# vivo pode ir contra o que se apostou antes do jogo: com o placar novo,
# mudar de lado e justamente o que o bilhete mede.

# Os niveis do ao vivo (a escada de nomes): em cada jogo, o que tem menos
# bilhetes no dia (simples e de varios jogos juntos, pelo selo), e os outros
# se ele nao couber - como nas simples. Os de varios jogos: um mercado de
# cada jogo rolando, a chance e o produto (jogos diferentes nao dependem um
# do outro).
NIVEIS_AO_VIVO = (
    ("Ao vivo barbada", Faixa(0.60, 0.85, 0.70, 1)),
    ("Ao vivo equilibrada", Faixa(0.40, 0.595, 0.50, 1)),
    ("Ao vivo zebra", Faixa(0.15, 0.395, 0.25, 1)),
    ("Ao vivo bingo", Faixa(0.07, 0.145, 0.11, 1)),
)
MULTIPLAS_AO_VIVO_POR_LEITURA = 2
MULTIPLAS_AO_VIVO_NO_DIA = 20
# As de varios jogos seguem de meia em meia hora, mesmo com a leitura de 10 em
# 10 minutos (23/12/2026): senao as vagas do dia acabavam nos jogos da manha.
ENTRE_MULTIPLAS_AO_VIVO = timedelta(minutes=30)
Momento = namedtuple("Momento", "nome minimo maximo primeiro_tempo")
# As janelas tem 15 a 30 minutos de jogo: com uma leitura a cada 10, cada
# jogo passa por cada uma pelo menos uma vez. Nada antes dos 12' (o jogo
# ainda nao disse nada) nem depois dos 86' (quase decidido).
MOMENTOS = (
    Momento("1º tempo", 12, 42, True),
    Momento("2º tempo", 50, 70, False),
    Momento("Reta final", 71, 86, False),
)
# O empate e o mercado mais fragil (qualquer gol derruba): so na reta final.
EMPATE_SO_DEPOIS_DE = 60
MAXIMO_AO_VIVO = 80
STATUS_RODANDO = ("IN_PLAY", "PAUSED")


def momento_do_minuto(minuto):
    """O MOMENTO em que o jogo esta, ou None (fora das janelas, intervalo)."""
    if minuto is None:
        return None
    return next((m for m in MOMENTOS if m.minimo <= minuto <= m.maximo), None)


def _momento_da_selecao(selecao):
    """O momento de uma selecao ao vivo ja montada (as antigas, pelo minuto)."""
    ao_vivo = selecao.get("ao_vivo") or {}
    if ao_vivo.get("momento"):
        return ao_vivo["momento"]
    momento = momento_do_minuto(ao_vivo.get("minuto"))
    return momento.nome if momento else None


def _selecao_ao_vivo(fixture_id, previsto, partida, chave, chance, contagens,
                     momento):
    minuto = partida["minute"]
    placar = [partida["score"]["fullTime"]["home"] or 0,
              partida["score"]["fullTime"]["away"] or 0]
    rotulo = bilhetes.FRASES.get(chave, chave).format(
        casa=previsto["casa"], fora=previsto["fora"])
    texto = f"aos {minuto}', {placar[0]}x{placar[1]}"
    extra = MERCADOS_DOS_EXTRAS.get(chave)
    if extra and extra[0] in contagens:
        familia, quem, _, _ = extra
        par = contagens[familia]
        ja = {"total": par[0] + par[1], "casa": par[0], "fora": par[1]}[quem]
        texto += f", {ja} até agora"
    return {
        "fixture_id": fixture_id,
        "chave": chave,
        "jogo": f"{previsto['casa']} x {previsto['fora']}",
        "liga": previsto["liga"],
        "inicio": previsto["data"],
        "mercado": f"{rotulo} ({texto})",
        "prob": round(chance, 4),
        "escudos": [
            (previsto.get("escudos") or [None, None])[0]
            or (partida.get("homeTeam") or {}).get("crest") or None,
            (previsto.get("escudos") or [None, None])[1]
            or (partida.get("awayTeam") or {}).get("crest") or None,
        ],
        # Montada com o jogo rolando: nao e anulada por ser depois do inicio.
        "ao_vivo": {"minuto": minuto, "placar": placar, "momento": momento.nome},
    }


def _chances_ao_vivo(partida, previsto, medias, detalhe, momento=None):
    """
    (chave -> chance agora, contagens) de um jogo rolando. No 1o tempo, os
    gols sao os do 1o tempo; depois, os do jogo inteiro. Cartao, escanteio,
    chute, falta e defesa, sempre os do jogo inteiro.
    """
    from modelo import ao_vivo

    placar = partida["score"]["fullTime"]
    minuto = partida["minute"]
    momento = momento or momento_do_minuto(minuto)
    gols_casa, gols_fora = placar["home"] or 0, placar["away"] or 0
    media = ao_vivo.media_para_encolher(previsto, medias)
    chances = ao_vivo.probabilidades(
        previsto["lambda_casa"], previsto["lambda_fora"], minuto,
        gols_casa, gols_fora, media)
    chaves = [c for _, _, c in ao_vivo.MERCADOS_AO_VIVO]
    # No 1o tempo, os gols ate o intervalo JUNTO dos do jogo inteiro: so os
    # do 1o tempo ficam todos entre 20% e 55% cedo no jogo, e a barbada (60%+)
    # nunca cabia (28/09/2026: os quatro primeiros ao vivo sairam ousados).
    if momento and momento.primeiro_tempo:
        do_primeiro = ao_vivo.chances_do_primeiro_tempo(
            previsto["lambda_casa"], previsto["lambda_fora"], minuto,
            gols_casa, gols_fora, media)
        chances.update(do_primeiro)
        chaves = list(do_primeiro) + chaves
    contagens = ao_vivo.contagens(detalhe or {})
    chances.update(ao_vivo.chances_dos_extras(previsto.get("extras") or {}, minuto,
                                              contagens))
    saida = {}
    for chave in chaves + list(MERCADOS_OFERECIDOS):
        if chave == "draw" and minuto < EMPATE_SO_DEPOIS_DE:
            continue
        if isinstance(chances.get(chave), float):
            saida[chave] = chances[chave]
    return saida, contagens


def _opcoes_ao_vivo(partida, chances, faixa, usos):
    return [
        (chave, chance) for chave, chance in chances.items()
        if faixa.minima <= chance <= faixa.maxima
        and (usos is None or usos.cabe(partida["id"], chave))
    ]


def _mais_perto(opcoes, alvo, usados_no_dia):
    """
    A opcao mais perto do alvo, mas variando: cada vez que o mercado ja saiu
    no ao vivo do dia pesa 5 pontos (28/09/2026: os quatro primeiros foram
    todos "mais de 1.5 no 1o tempo").
    """
    usados = usados_no_dia or {}
    return min(opcoes, key=lambda o: (abs(o[1] - alvo) + 0.05 * usados.get(o[0], 0),
                                      o[0]))


def montar_ao_vivo(partida, previsto, medias, agora, detalhe=None, numero=1,
                   usos=None, niveis=NIVEIS_AO_VIVO, usados_no_dia=None):
    """
    A simples ao vivo de um jogo rolando no momento em que ele esta, ou
    None: o primeiro nivel de `niveis` que couber (quem chama poe na frente o
    que tem menos no dia). A selecao mais perto do alvo da faixa.
    """
    minuto = partida.get("minute")
    momento = momento_do_minuto(minuto)
    if (partida.get("status") not in STATUS_RODANDO or momento is None
            or not previsto or not previsto.get("lambda_casa")):
        return None
    chances, contagens = _chances_ao_vivo(partida, previsto, medias, detalhe,
                                          momento)
    for nome, faixa in niveis:
        opcoes = _opcoes_ao_vivo(partida, chances, faixa, usos)
        if not opcoes:
            continue
        chave, chance = _mais_perto(opcoes, faixa.alvo, usados_no_dia)
        return {
            "nome": f"Ao vivo {numero} · {momento.nome} · "
                    f"{previsto['casa']} x {previsto['fora']}",
            "estrategia": nome,
            "tipo": "ao_vivo",
            "origem": "automatico",
            "criado_em": _agora_utc(agora),
            "comentario": "Montado com o jogo rolando: a chance é a do minuto, do "
                          "placar e do que já saiu de cartão, escanteio e chute.",
            "valor": VALOR,
            "selecoes": [_selecao_ao_vivo(partida["id"], previsto, partida, chave,
                                          chance, contagens, momento)],
        }
    return None


def _em_ordem_de_uso(niveis, bilhetes_do_dia):
    """
    Os niveis do com menos bilhetes no dia para o com mais - contados pelo
    selo (a chance), nao pelo nome: os gravados antes de 28/09/2026 tem nome
    de outra escada.
    """
    contagem = {nome: 0 for nome, _ in niveis}
    for b in bilhetes_do_dia:
        chance = math.prod(s["prob"] for s in b["selecoes"])
        nome = "Ao vivo " + bilhetes.nivel_de(chance)
        if nome in contagem:
            contagem[nome] += 1
    return sorted(niveis, key=lambda n: contagem[n[0]])


def montar_multipla_ao_vivo(jogos, agora, numero, niveis, usos, usados_no_dia):
    """
    Um bilhete ao vivo de varios jogos: um mercado de cada (2 ou 3 jogos,
    cada um no momento em que esta), com a chance de cada parte mirando a
    raiz do alvo do nivel. `jogos`: (partida, previsto, chances, contagens).
    None se nenhum nivel couber.
    """
    # Um jogo so uma vez, venha a lista como vier (28/09/2026: o mesmo jogo
    # veio duas vezes e o bilhete saiu com a mesma entrada repetida).
    vistos, unicos = set(), []
    for jogo in jogos:
        if jogo[0]["id"] not in vistos:
            vistos.add(jogo[0]["id"])
            unicos.append(jogo)
    jogos = unicos
    for tamanho in (3, 2):
        if len(jogos) < tamanho:
            continue
        escolhidos = jogos[:tamanho]
        for nome, faixa in niveis:
            alvo = faixa.alvo ** (1 / tamanho)
            partes = []
            for partida, previsto, chances, contagens in escolhidos:
                # Cada parte perto do alvo dela, dentro de uma folga larga: o
                # que decide e o produto cair na faixa do nivel.
                opcoes = [(c, ch) for c, ch in chances.items()
                          if 0.08 <= ch <= 0.95 and usos.cabe(partida["id"], c)]
                if not opcoes:
                    break
                chave, chance = _mais_perto(opcoes, alvo, usados_no_dia)
                partes.append((partida, previsto, chave, chance, contagens))
            if len(partes) < tamanho:
                continue
            produto = math.prod(ch for _, _, _, ch, _ in partes)
            if not faixa.minima <= produto <= faixa.maxima:
                continue
            jogos_nomes = " + ".join(f"{p['casa']} x {p['fora']}"
                                     for _, p, _, _, _ in partes)
            return {
                "nome": f"Ao vivo {numero} · {jogos_nomes}",
                "estrategia": nome,
                "tipo": "ao_vivo",
                "origem": "automatico",
                "criado_em": _agora_utc(agora),
                "comentario": "Vários jogos rolando, um mercado de cada: a chance é "
                              "o produto (jogos diferentes não dependem um do outro).",
                "valor": VALOR,
                "selecoes": [
                    _selecao_ao_vivo(partida["id"], previsto, partida, chave, chance,
                                     contagens, momento_do_minuto(partida["minute"]))
                    for partida, previsto, chave, chance, contagens in partes
                ],
            }
    return None


class _LeituraAoVivo:
    """
    Uma leitura dos jogos rolando (o que casos/bilhetes_automaticos.py leu
    do banco): o que o dia ja tem (as vagas, os mercados
    usados, que jogo ja tem a simples de cada momento), os jogos na janela
    com previsao, e os bilhetes montados nesta leitura.
    """

    def __init__(self, do_dia, janela, previstos, medias, agora, detalhar):
        self.agora = agora
        self.detalhar = detalhar
        self.do_dia = [b for b in do_dia if b.get("tipo") == "ao_vivo"]
        self.vagas = MAXIMO_AO_VIVO - len(self.do_dia)
        # So a simples conta para "este jogo ja tem o do momento": um jogo que
        # entrou num de varios ainda ganha a sua.
        self.feitos = {(s["fixture_id"], _momento_da_selecao(s))
                       for b in self.do_dia if len(b["selecoes"]) == 1
                       for s in b["selecoes"]}
        varios = [b for b in self.do_dia if len(b["selecoes"]) > 1]
        self.varios_no_dia = len(varios)
        self.varios_agora_nao = any(
            agora - datetime.fromisoformat(b["criado_em"]) < ENTRE_MULTIPLAS_AO_VIVO
            for b in varios if b.get("criado_em"))
        self.previstos = previstos
        self.na_janela = [p for p in janela if p["id"] in self.previstos
                          and self.previstos[p["id"]].get("lambda_casa")]
        # As vagas e os mercados ja usados, so entre os ao vivo do jogo: sem
        # repetir mercado.
        self.usos = Usos(maximo=len(MOMENTOS) + MULTIPLAS_AO_VIVO_NO_DIA)
        for b in self.do_dia:
            for s in b["selecoes"]:
                self.usos.marcar(s["fixture_id"], s["chave"])
        self.medias = medias
        self._detalhes: dict = {}
        self.novos: list[dict] = []

    def _detalhe_de(self, partida):
        """O detalhe ao vivo da BSD, lido uma vez por jogo nesta leitura."""
        if partida["id"] not in self._detalhes:
            self._detalhes[partida["id"]] = None
            if self.detalhar:
                try:
                    self._detalhes[partida["id"]] = self.detalhar(partida)
                except Exception as erro:  # BSD fora: segue so com gols
                    log.warning(f"  (sem detalhe ao vivo de {partida['id']}: {erro})")
        return self._detalhes[partida["id"]]

    def _usados_ate_aqui(self):
        usados: dict[str, int] = {}
        for b in self.do_dia + self.novos:
            for s in b["selecoes"]:
                usados[s["chave"]] = usados.get(s["chave"], 0) + 1
        return usados

    def _proximo_numero(self):
        return len(self.do_dia) + len(self.novos) + 1

    def _niveis(self):
        return _em_ordem_de_uso(NIVEIS_AO_VIVO, self.do_dia + self.novos)

    def _guardar(self, bilhete):
        for s in bilhete["selecoes"]:
            self.usos.marcar(s["fixture_id"], s["chave"])
        self.novos.append(bilhete)

    def montar_simples(self):
        """A simples de cada jogo que ainda nao tem a do momento em que esta."""
        for partida in self.na_janela:
            momento = momento_do_minuto(partida["minute"])
            ja_tem = (partida["id"], momento.nome) in self.feitos
            if len(self.novos) >= self.vagas or ja_tem:
                continue
            bilhete = montar_ao_vivo(
                partida, self.previstos[partida["id"]], self.medias, self.agora,
                self._detalhe_de(partida), numero=self._proximo_numero(),
                usos=self.usos,
                niveis=self._niveis(), usados_no_dia=self._usados_ate_aqui())
            if bilhete:
                self._guardar(bilhete)

    def montar_de_varios_jogos(self):
        """
        Ate MULTIPLAS_AO_VIVO_POR_LEITURA de varios jogos: cada jogo em um so
        por leitura, os que estao na janela ha menos tempo primeiro. Nada se as
        ultimas sairam ha menos de ENTRE_MULTIPLAS_AO_VIVO.
        """
        if self.varios_agora_nao:
            return
        livres = list(self.na_janela)
        feitos = 0
        while (len(livres) >= 2 and len(self.novos) < self.vagas
               and feitos < MULTIPLAS_AO_VIVO_POR_LEITURA
               and self.varios_no_dia + feitos < MULTIPLAS_AO_VIVO_NO_DIA):
            jogos = []
            for partida in livres:
                chances, contagens = _chances_ao_vivo(
                    partida, self.previstos[partida["id"]], self.medias,
                    self._detalhe_de(partida))
                previsto = self.previstos[partida["id"]]
                jogos.append((partida, previsto, chances, contagens))
            bilhete = montar_multipla_ao_vivo(
                jogos, self.agora, self._proximo_numero(), self._niveis(), self.usos,
                self._usados_ate_aqui())
            if not bilhete:
                break
            usados = {s["fixture_id"] for s in bilhete["selecoes"]}
            livres = [p for p in livres if p["id"] not in usados]
            self._guardar(bilhete)
            feitos += 1


def na_janela(partidas):
    """Os jogos rolando num minuto de montar ao vivo, um por jogo."""
    return list({
        p["id"]: p for p in partidas
        if p.get("status") in STATUS_RODANDO and momento_do_minuto(p.get("minute"))
    }.values())


def montar_ao_vivo_do_dia(do_dia, janela, previstos, medias, agora, detalhar=None):
    """
    Os ao vivo dos jogos rolando: a simples de cada jogo que ainda nao tem a
    do momento em que esta, e ate MULTIPLAS_AO_VIVO_POR_LEITURA de varios
    jogos (um mercado de cada) - tudo ate MAXIMO_AO_VIVO no dia.

    `do_dia`: os bilhetes que o dia ja tem (os do banco e os feitos a mao);
    `janela`: na_janela(partidas); `previstos`: fixture_id -> previsao;
    `medias`: liga -> media de gols. `detalhar(partida)`: o detalhe ao vivo
    da BSD (lances e estatisticas) - sem ele, so mercados de gol.
    Devolve a lista dos montados; gravar e com quem chama.
    """
    leitura = _LeituraAoVivo(do_dia, janela, previstos, medias, agora, detalhar)
    if leitura.vagas <= 0:
        return []
    leitura.montar_simples()
    leitura.montar_de_varios_jogos()
    return leitura.novos
