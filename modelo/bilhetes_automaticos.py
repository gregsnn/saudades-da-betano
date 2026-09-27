"""
Os bilhetes do dia, montados sozinhos pelo pipeline.

Uma vez por dia, na primeira execucao depois das 6h de Brasilia, se o dia
ainda nao tem bilhete nenhum (nem montado a mao), sai um bilhete por
estrategia - de 3 a 5 -, cada um com VALOR pontos e pagando de 8x a 10x
(chance combinada de 10% a 12,5%). Ficam no banco (tabela
bilhetes_automaticos), com a hora; a conferencia e a revisao sao as mesmas
dos montados a mao (modelo/bilhetes.py).

Cada estrategia e uma pergunta diferente para o modelo - favoritos, jogo
travado, chuva de gols, dupla chance, contra a corrente. Com meses de
bilhetes, o retorno de cada uma contra o esperado diz onde as chances do
modelo se sustentam e onde nao: e dai que sai o que ajustar.

Regras:
  * so jogos que comecam depois de 30 minutos da montagem, no dia;
  * so confianca alta ou media (a baixa e amostra pequena demais);
  * cada jogo entra em um bilhete so no dia: nada de um bilhete torcer
    contra o outro, e os bilhetes ficam independentes entre si;
  * de 2 a 6 selecoes; entre as combinacoes que caem na faixa, a com mais
    jogos de confianca alta e mais perto de 9x.
"""

import itertools
import math
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from modelo import bilhetes

BRASILIA = ZoneInfo("America/Sao_Paulo")
HORA_DE_MONTAR = 6
VALOR = 10.0
CHANCE_MINIMA, CHANCE_MAXIMA = 0.10, 0.125
ALVO = 1 / 9
MAXIMO_DE_BILHETES = 5
FOLGA_ANTES_DO_JOGO = timedelta(minutes=30)
# Ate 6 selecoes: a dupla chance (65% a 80% cada) precisa de 6 para chegar
# a 8x. Quantos candidatos entram na busca: C(12, 6) = 924 combinacoes.
MAXIMO_DE_SELECOES = 6
CANDIDATOS = 12


def _entre(minimo, maximo, *chaves):
    def escolher(jogo):
        return [(c, jogo[c]) for c in chaves
                if isinstance(jogo.get(c), float) and minimo <= jogo[c] <= maximo]
    return escolher


# (nome, o que ela testa, quais mercados de um jogo servem)
ESTRATEGIAS = [
    ("Favoritos", "Quem o modelo vê vencendo, em casa ou fora.",
     _entre(0.5, 0.9, "home_win", "away_win")),
    ("Jogo travado", "Poucos gols: menos de 2.5 ou um time sem marcar.",
     _entre(0.55, 0.85, "under_2_5", "btts_nao")),
    ("Chuva de gols", "Mais de 2.5 gols ou os dois times marcando.",
     _entre(0.45, 0.85, "over_2_5", "btts")),
    ("Dupla chance", "Um lado não perde: mais seleções, cada uma mais provável.",
     _entre(0.62, 0.85, "home_or_draw", "draw_or_away")),
    ("Contra a corrente", "Vitórias possíveis, mas não favoritas.",
     _entre(0.38, 0.5, "home_win", "away_win")),
]


def _inicio(jogo):
    return datetime.fromisoformat(jogo["utc_date"].replace("Z", "+00:00"))


def _jogos_do_dia(previsoes, dia, agora):
    return [
        j for j in previsoes
        if _inicio(j).astimezone(BRASILIA).date() == dia
        and _inicio(j) > agora + FOLGA_ANTES_DO_JOGO
        and j.get("confidence") in ("alta", "media")
    ]


def _melhor_combinacao(candidatos):
    """
    candidatos: (jogo, chave, chance). A combinacao de 2 a 6, um por jogo,
    com a chance na faixa; entre elas, mais confianca alta e mais perto do
    alvo. None se nenhuma cai na faixa.
    """
    melhor, nota_melhor = None, None
    for tamanho in range(2, MAXIMO_DE_SELECOES + 1):
        for combo in itertools.combinations(candidatos, tamanho):
            chance = math.prod(c[2] for c in combo)
            if not CHANCE_MINIMA <= chance <= CHANCE_MAXIMA:
                continue
            altas = sum(c[0]["confidence"] == "alta" for c in combo)
            nota = (altas, -abs(chance - ALVO))
            if nota_melhor is None or nota > nota_melhor:
                melhor, nota_melhor = combo, nota
    return melhor


def montar(previsoes, agora):
    """Os bilhetes do dia de `agora` (Brasilia), sem gravar nada."""
    dia = agora.astimezone(BRASILIA).date()
    jogos = _jogos_do_dia(previsoes, dia, agora)
    usados, saida = set(), []
    for nome, descricao, escolher in ESTRATEGIAS:
        if len(saida) >= MAXIMO_DE_BILHETES:
            break
        candidatos = []
        for jogo in jogos:
            if jogo["fixture_id"] in usados:
                continue
            opcoes = escolher(jogo)
            if opcoes:
                chave, chance = max(opcoes, key=lambda o: o[1])
                candidatos.append((jogo, chave, chance))
        candidatos.sort(key=lambda c: (-c[2], c[0]["fixture_id"]))
        combo = _melhor_combinacao(candidatos[:CANDIDATOS])
        if not combo:
            continue
        usados.update(c[0]["fixture_id"] for c in combo)
        saida.append({
            "nome": nome,
            "estrategia": nome,
            "origem": "automatico",
            "criado_em": agora.astimezone(ZoneInfo("UTC")).isoformat(
                timespec="seconds").replace("+00:00", "Z"),
            "comentario": descricao,
            "valor": VALOR,
            "selecoes": [bilhetes.selecao_de(j, chave) for j, chave, _ in combo],
        })
    return saida


def montar_se_for_a_hora(previsoes, db_path, agora, pasta=bilhetes.PASTA):
    """
    Monta e grava os bilhetes do dia, se ja passou das 6h e o dia ainda nao
    tem nenhum (nem automatico, nem feito a mao). Devolve os montados.
    """
    local = agora.astimezone(BRASILIA)
    dia = local.date().isoformat()
    if local.hour < HORA_DE_MONTAR:
        return []
    if (pasta / f"{dia}.json").exists() or bilhetes.ler_do_banco(db_path, dia):
        return []
    novos = montar(previsoes, agora)
    bilhetes.gravar_no_banco(db_path, dia, novos)
    return novos


def resumo_para_o_log(novos):
    linhas = []
    for b in novos:
        chance = math.prod(s["prob"] for s in b["selecoes"])
        linhas.append(f"  {b['nome']}: {len(b['selecoes'])} seleções, "
                      f"{chance:.1%} ({1 / chance:.1f}x)")
    return "\n".join(linhas) or "  nenhum bilhete coube na faixa hoje"

