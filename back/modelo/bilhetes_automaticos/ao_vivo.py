"""
Os bilhetes ao vivo: montados com o jogo rolando, com a chance do minuto e
do placar (modelo/ao_vivo.py). Um mercado de cada um de tres jogos rolando,
ate MAXIMO_AO_VIVO no dia.
"""

import itertools
import math
from collections import Counter, namedtuple
from datetime import datetime, timedelta

from modelo import bilhetes
from modelo.bilhetes_automaticos.comum import VALOR, Faixa, Usos, _agora_utc
from modelo.mercados_do_app import DE_BILHETE, MINIMO_DE_JOGOS
from nucleo.lista_negra import na_lista_negra

# --------------------------------------------------------------------------
# Os ao vivo
# --------------------------------------------------------------------------
#
# O pipeline leve (atualizar_ao_vivo.py) passa de 10 em 10 minutos e junta os
# jogos que estao num MOMENTO: no 1o tempo (os mercados dele e os do jogo
# inteiro), no comeco do 2o e na reta final (os do jogo inteiro). A chance e a
# de agora - do minuto, do placar e do que ja saiu (modelo.ao_vivo) - e o
# mercado e conferido como os outros. Testa o modelo com o jogo andando, que
# nenhum outro bilhete mede. Ate 23/12/2026 saia tambem uma simples por jogo em
# cada momento.
#
# As vagas dos ao vivo sao so deles: um jogo que ja esta nas multiplas de
# antes do jogo ainda ganha os seus. E ao vivo pode ir contra o que se apostou
# antes do jogo: com o placar novo, mudar de lado e justamente o que o bilhete
# mede.

# Os niveis do ao vivo (a escada de nomes): primeiro o que tem menos bilhetes
# no dia (pelo selo), e os outros se ele nao couber. A chance e o produto
# (jogos diferentes nao dependem um do outro).
NIVEIS_AO_VIVO = (
    ("Ao vivo barbada", Faixa(0.60, 0.85, 0.70, MINIMO_DE_JOGOS)),
    ("Ao vivo equilibrada", Faixa(0.40, 0.595, 0.50, MINIMO_DE_JOGOS)),
    ("Ao vivo zebra", Faixa(0.15, 0.395, 0.25, MINIMO_DE_JOGOS)),
    ("Ao vivo bingo", Faixa(0.07, 0.145, 0.11, MINIMO_DE_JOGOS)),
)
POR_LEITURA = 2
MAXIMO_AO_VIVO = 20
# De meia em meia hora, mesmo com a leitura de 10 em 10 minutos (23/12/2026):
# senao as vagas do dia acabavam nos jogos da manha.
ENTRE_LEITURAS = timedelta(minutes=30)
# Quantos trios de jogos a leitura experimenta por bilhete.
TRIOS_POR_BILHETE = 20
Momento = namedtuple("Momento", "nome minimo maximo primeiro_tempo")
# As janelas tem 15 a 30 minutos de jogo: com uma leitura a cada 10, cada
# jogo passa por cada uma pelo menos uma vez. Nada antes dos 12' (o jogo
# ainda nao disse nada) nem depois dos 86' (quase decidido).
MOMENTOS = (
    Momento("1º tempo", 12, 42, True),
    Momento("2º tempo", 50, 70, False),
    Momento("Reta final", 71, 86, False),
)
STATUS_RODANDO = ("IN_PLAY", "PAUSED")


def momento_do_minuto(minuto):
    """O MOMENTO em que o jogo esta, ou None (fora das janelas, intervalo)."""
    if minuto is None:
        return None
    return next((m for m in MOMENTOS if m.minimo <= minuto <= m.maximo), None)


def _selecao_ao_vivo(fixture_id, previsto, partida, chave, chance, momento):
    minuto = partida["minute"]
    placar = [partida["score"]["fullTime"]["home"] or 0,
              partida["score"]["fullTime"]["away"] or 0]
    rotulo = bilhetes.FRASES.get(chave, chave).format(
        casa=previsto["casa"], fora=previsto["fora"])
    texto = f"aos {minuto}', {placar[0]}x{placar[1]}"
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


def _chances_ao_vivo(partida, previsto, medias):
    """
    chave -> chance agora, dos mercados de bilhete, de um jogo rolando. No 1o
    tempo, os dele JUNTO dos do jogo inteiro: so os do 1o tempo ficam todos
    entre 20% e 55% cedo no jogo, e a barbada (60%+) nunca cabia (28/09/2026:
    os quatro primeiros ao vivo sairam ousados).
    """
    from modelo import ao_vivo

    placar = partida["score"]["fullTime"]
    situacao = (previsto["lambda_casa"], previsto["lambda_fora"], partida["minute"],
                placar["home"] or 0, placar["away"] or 0,
                ao_vivo.media_para_encolher(previsto, medias))
    chances = (ao_vivo.probabilidades(*situacao)
               | ao_vivo.chances_do_primeiro_tempo(*situacao))
    return {c: chances[c] for c in DE_BILHETE if c in chances}


def _mais_perto(opcoes, alvo, usados_no_dia):
    """
    A opcao mais perto do alvo, mas variando: cada vez que o mercado ja saiu
    no ao vivo do dia pesa 5 pontos (28/09/2026: os quatro primeiros foram
    todos "mais de 1.5 no 1o tempo").
    """
    usados = usados_no_dia or {}
    return min(opcoes, key=lambda o: (abs(o[1] - alvo) + 0.05 * usados.get(o[0], 0),
                                      o[0]))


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
    Um bilhete ao vivo de tres jogos: um mercado de cada, no momento em que
    cada um esta, com a chance de cada parte mirando a raiz do alvo do nivel.
    `jogos`: (partida, previsto, chances). None se nenhum trio couber.
    """
    # Um jogo so uma vez, venha a lista como vier (28/09/2026: o mesmo jogo
    # veio duas vezes e o bilhete saiu com a mesma entrada repetida).
    unicos = {jogo[0]["id"]: jogo for jogo in reversed(jogos)}
    na_ordem = list(reversed(unicos.values()))
    trios = itertools.islice(
        itertools.combinations(na_ordem, MINIMO_DE_JOGOS), TRIOS_POR_BILHETE)
    for escolhidos, (nome, faixa) in itertools.product(trios, niveis):
        alvo = faixa.alvo ** (1 / MINIMO_DE_JOGOS)
        partes = []
        for partida, previsto, chances in escolhidos:
            # Cada parte perto do alvo dela, dentro de uma folga larga: o que
            # decide e o produto cair na faixa do nivel.
            opcoes = [(c, ch) for c, ch in chances.items()
                      if 0.08 <= ch <= 0.95 and usos.cabe(partida["id"], c)]
            if not opcoes:
                break
            chave, chance = _mais_perto(opcoes, alvo, usados_no_dia)
            partes.append((partida, previsto, chave, chance))
        if (len(partes) < MINIMO_DE_JOGOS or not
                faixa.minima <= math.prod(p[-1] for p in partes) <= faixa.maxima):
            continue
        jogos_nomes = " + ".join(f"{p['casa']} x {p['fora']}" for _, p, _, _ in partes)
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
                                 momento_do_minuto(partida["minute"]))
                for partida, previsto, chave, chance in partes
            ],
        }
    return None


def na_janela(partidas):
    """Os jogos rolando num minuto de montar ao vivo, um por jogo."""
    return list({
        p["id"]: p for p in partidas
        if p.get("status") in STATUS_RODANDO and momento_do_minuto(p.get("minute"))
    }.values())


def _usados(bilhetes_do_dia):
    return Counter(s["chave"] for b in bilhetes_do_dia for s in b["selecoes"])


def montar_ao_vivo_do_dia(do_dia, janela, previstos, medias, agora):
    """
    Ate POR_LEITURA bilhetes de tres jogos rolando, cada jogo em um so por
    leitura; nada se os ultimos sairam ha menos de ENTRE_LEITURAS.

    `do_dia`: os bilhetes que o dia ja tem (os do banco e os feitos a mao);
    `janela`: na_janela(partidas); `previstos`: fixture_id -> previsao;
    `medias`: liga -> media de gols.
    Devolve a lista dos montados; gravar e com quem chama.
    """
    do_dia = [b for b in do_dia
              if b.get("tipo") == "ao_vivo" and len(b["selecoes"]) > 1]
    if any(agora - datetime.fromisoformat(b["criado_em"]) < ENTRE_LEITURAS
           for b in do_dia if b.get("criado_em")):
        return []
    # As vagas e os mercados ja usados, so entre os ao vivo do jogo.
    usos = Usos(maximo=MAXIMO_AO_VIVO, ao_vivo=True)
    for b in do_dia:
        for s in b["selecoes"]:
            usos.marcar(s["fixture_id"], s["chave"])
    livres = [(p, previstos[p["id"]], _chances_ao_vivo(p, previstos[p["id"]], medias))
              for p in janela if previstos.get(p["id"], {}).get("lambda_casa")
              and not na_lista_negra(previstos[p["id"]]["casa"],
                                     previstos[p["id"]]["fora"])]
    novos: list[dict] = []
    while len(novos) < min(POR_LEITURA, MAXIMO_AO_VIVO - len(do_dia)):
        ate_aqui = do_dia + novos
        bilhete = montar_multipla_ao_vivo(
            livres, agora, len(ate_aqui) + 1,
            _em_ordem_de_uso(NIVEIS_AO_VIVO, ate_aqui),
            usos, _usados(ate_aqui))
        if not bilhete:
            break
        for s in bilhete["selecoes"]:
            usos.marcar(s["fixture_id"], s["chave"])
        no_bilhete = {s["fixture_id"] for s in bilhete["selecoes"]}
        livres = [j for j in livres if j[0]["id"] not in no_bilhete]
        novos.append(bilhete)
    return novos
