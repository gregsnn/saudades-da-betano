"""
Mede o modelo contra o passado, em vez de esperar o futuro.

O painel guarda as previsoes e confere quando o jogo acaba - mas isso rende
tres ou quatro jogos por dia. Enquanto isso, ha milhares de partidas
encerradas no cache, e cada uma delas pode ser prevista usando apenas o que
se sabia antes dela.

E isso que este modulo faz: percorre o historico em ordem cronologica e, a
cada jogo, pergunta "com o que eu sabia ate ontem, o que eu teria dito?".
Depois compara com o que aconteceu. Nenhuma informacao do futuro entra na
conta - a base so e atualizada depois que a previsao foi registrada.

Rodar:
    .venv\\Scripts\\python.exe backtest.py
"""

import json
import math
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

# Esta ferramenta e rodada direto da linha de comando, de dentro da pasta
# dela. Sem isto o Python nao encontraria os pacotes do projeto, que ficam
# um nivel acima.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modelo import modelo_de_gols as previsao
from nucleo import opcoes
from nucleo.forca_dos_times import HistoricoComPeso

# Meia-vida do peso de um jogo, igual a da coleta.
MEIA_VIDA = opcoes.MEIA_VIDA_EM_DIAS

# Amostra minima, em jogos com peso, para o jogo entrar na avaliacao. Abaixo
# disso a previsao existiria, mas mediria o chute inicial e nao o modelo.
MIN_AMOSTRA = 4.0

# Jogos que a liga precisa ter acumulado para a media dela servir de
# referencia.
MIN_JOGOS_LIGA = 40

# A regra que o painel usa para destacar uma entrada.
ENTRADA_MIN_PROB = opcoes.CHANCE_MINIMA_DA_ENTRADA
ENTRADA_MIN_DESVIO = 0.04

# Mercados avaliados e como se conferem. Reaproveita os verificadores do
# painel, entao previsao e conferencia nunca divergem.
MERCADOS = [
    ("over_1_5", "Mais de 1.5 gols"),
    ("over_2_5", "Mais de 2.5 gols"),
    ("over_3_5", "Mais de 3.5 gols"),
    ("under_2_5", "Menos de 2.5 gols"),
    ("btts", "Ambas equipes marcam"),
    ("btts_nao", "Pelo menos um não marca"),
    ("home_scores", "O mandante marca"),
    ("away_scores", "O visitante marca"),
    ("home_win", "Vitória do mandante"),
    ("draw", "Empate"),
    ("away_win", "Vitória do visitante"),
    ("home_or_draw", "Mandante não perde"),
    ("no_draw", "Sem empate"),
]

EPS = 1e-6


class Base(HistoricoComPeso):
    """
    O acumulador de gols, mais a taxa com que cada coisa vinha acontecendo.

    A maquina de forca de time mora em `forca_dos_times`, compartilhada com
    escanteios e cartoes. O que sobra aqui e o que so o backtest precisa: a
    frequencia observada de cada mercado no campeonato, que e a referencia
    contra a qual o modelo e julgado. Prever sempre a media do campeonato e
    o palpite de quem nao tem modelo nenhum; ganhar dela e o minimo.
    """

    MERCADOS_OBSERVADOS = (
        "over_1_5", "over_2_5", "over_3_5", "btts",
        "home_scores", "away_scores", "home_win", "draw", "away_win",
    )

    def __init__(self, meia_vida=None):
        super().__init__(
            meia_vida=meia_vida or MEIA_VIDA,
            separar_mando=True,
            jogos_minimos_do_time=MIN_AMOSTRA,
            jogos_minimos_da_liga=MIN_JOGOS_LIGA,
        )

    def registrar(self, liga, casa, fora, gols_casa, gols_fora):
        super().registrar(liga, casa, fora, gols_casa, gols_fora)

        acumulado = self.ligas[liga]
        total = gols_casa + gols_fora
        acumulado["over_1_5"] += total >= 2
        acumulado["over_2_5"] += total >= 3
        acumulado["over_3_5"] += total >= 4
        acumulado["btts"] += gols_casa >= 1 and gols_fora >= 1
        acumulado["home_scores"] += gols_casa >= 1
        acumulado["away_scores"] += gols_fora >= 1
        acumulado["home_win"] += gols_casa > gols_fora
        acumulado["draw"] += gols_casa == gols_fora
        acumulado["away_win"] += gols_casa < gols_fora

    def referencia(self, liga):
        """Com que frequencia cada coisa vinha acontecendo nesta liga."""
        acumulado = self.ligas.get(liga)
        if not acumulado or acumulado["peso"] <= 0:
            return None

        peso = acumulado["peso"]
        base = {chave: acumulado[chave] / peso
                for chave in self.MERCADOS_OBSERVADOS}
        base["under_2_5"] = 1 - base["over_2_5"]
        base["btts_nao"] = 1 - base["btts"]
        base["home_or_draw"] = base["home_win"] + base["draw"]
        base["no_draw"] = base["home_win"] + base["away_win"]
        return base


def _quando(texto):
    return datetime.fromisoformat(str(texto).replace("Z", "+00:00"))


def rodar(fixture_rows, meia_vida=MEIA_VIDA):
    """
    Percorre o historico prevendo cada jogo com o que veio antes dele.

    Devolve uma linha por jogo avaliado, com as probabilidades que teriam
    sido mostradas e o que de fato aconteceu.
    """
    jogos = sorted(
        (
            f for f in fixture_rows
            if f.get("home_goals") is not None
            and f.get("away_goals") is not None
        ),
        key=lambda f: _quando(f["date"]),
    )

    base = Base(meia_vida)
    avaliados = []

    for f in jogos:
        quando = _quando(f["date"])
        base.avancar_ate(quando)

        liga, casa, fora = f["league"], f["home"], f["away"]
        gols_casa, gols_fora = f["home_goals"], f["away_goals"]

        lambdas = base.prever(liga, casa, fora)
        referencia = base.referencia(liga)

        if lambdas and referencia:
            probs = previsao.probabilities(*lambdas)
            placar = (
                gols_casa, gols_fora,
                f.get("home_goals_ht"), f.get("away_goals_ht"),
            )
            avaliados.append({
                "fixture_id": f.get("fixture_id"),
                "data": quando,
                "liga": liga,
                "jogo": f"{casa} x {fora}",
                "probs": {chave: probs[chave] for chave, _ in MERCADOS},
                "base": {chave: referencia[chave] for chave, _ in MERCADOS},
                "resultado": {
                    chave: previsao.VERIFICADORES[chave](*placar)
                    for chave, _ in MERCADOS
                },
            })

        # So agora o jogo entra na base: nada do futuro vaza para tras.
        base.registrar(liga, casa, fora, gols_casa, gols_fora)

    return avaliados


def _brier(pares):
    return sum((p - y) ** 2 for p, y in pares) / len(pares)


def _log_loss(pares):
    return -sum(
        y * math.log(min(max(p, EPS), 1 - EPS))
        + (1 - y) * math.log(1 - min(max(p, EPS), 1 - EPS))
        for p, y in pares
    ) / len(pares)


def por_mercado(avaliados):
    """Quanto cada mercado acerta, e se bate o chute da media da liga."""
    saida = []
    for chave, rotulo in MERCADOS:
        pares = [
            (a["probs"][chave], 1.0 if a["resultado"][chave] else 0.0)
            for a in avaliados
            if a["resultado"][chave] is not None
        ]
        if not pares:
            continue

        # O chute preguicoso nao e a taxa do periodo inteiro (que ninguem
        # sabia na hora), e sim a media da liga ate aquele jogo.
        preguicoso = [
            (a["base"][chave], 1.0 if a["resultado"][chave] else 0.0)
            for a in avaliados
            if a["resultado"][chave] is not None
        ]

        brier = _brier(pares)
        brier_base = _brier(preguicoso)
        saida.append({
            "mercado": rotulo,
            "jogos": len(pares),
            "brier": brier,
            "log_loss": _log_loss(pares),
            "brier_liga": brier_base,
            "ganho": 1 - brier / brier_base if brier_base else 0.0,
            "taxa_real": sum(y for _, y in pares) / len(pares),
        })
    return saida


def calibracao(avaliados, chave="over_2_5", passo=0.1):
    """Quando o modelo disse X%, aconteceu quantas vezes?"""
    baldes = defaultdict(list)
    for a in avaliados:
        if a["resultado"][chave] is None:
            continue
        p = a["probs"][chave]
        baldes[min(int(p / passo), int(1 / passo) - 1)].append(
            (p, 1.0 if a["resultado"][chave] else 0.0)
        )

    linhas = []
    for indice in sorted(baldes):
        balde = baldes[indice]
        linhas.append({
            "faixa": f"{indice * passo:.0%} a {(indice + 1) * passo:.0%}",
            "jogos": len(balde),
            "previsto": sum(p for p, _ in balde) / len(balde),
            "aconteceu": sum(y for _, y in balde) / len(balde),
        })
    return linhas


def entradas_destacadas(avaliados, minimo=ENTRADA_MIN_PROB,
                        desvio=ENTRADA_MIN_DESVIO):
    """
    A regra do painel, aplicada ao passado.

    Pega tudo que teria sido destacado - chance acima do piso e desvio acima
    do corte - e mede quanto bateu. E a pergunta que o painel leva semanas
    para responder sozinho.
    """
    selecionadas = []
    for a in avaliados:
        for chave, rotulo in MERCADOS:
            if a["resultado"][chave] is None:
                continue
            p = a["probs"][chave]
            d = p - a["base"][chave]
            if p >= minimo and abs(d) >= desvio:
                selecionadas.append({
                    "mercado": rotulo,
                    "prob": p,
                    "desvio": d,
                    "bateu": 1.0 if a["resultado"][chave] else 0.0,
                })

    if not selecionadas:
        return {"total": 0, "faixas": [], "mercados": []}

    faixas = []
    for inicio in (0.70, 0.80, 0.90):
        fim = inicio + 0.10
        balde = [s for s in selecionadas if inicio <= s["prob"] < fim]
        if balde:
            faixas.append({
                "faixa": f"{inicio:.0%} a {min(fim, 1.0):.0%}",
                "entradas": len(balde),
                "previsto": sum(s["prob"] for s in balde) / len(balde),
                "bateu": sum(s["bateu"] for s in balde) / len(balde),
            })

    por_nome = defaultdict(list)
    for s in selecionadas:
        por_nome[s["mercado"]].append(s)
    mercados = [
        {
            "mercado": nome,
            "entradas": len(lista),
            "previsto": sum(s["prob"] for s in lista) / len(lista),
            "bateu": sum(s["bateu"] for s in lista) / len(lista),
        }
        for nome, lista in sorted(
            por_nome.items(), key=lambda kv: -len(kv[1])
        )
    ]

    return {
        "total": len(selecionadas),
        "faixas": faixas,
        "mercados": mercados,
        "acerto": sum(s["bateu"] for s in selecionadas) / len(selecionadas),
        "previsto": sum(s["prob"] for s in selecionadas) / len(selecionadas),
    }


def carregar_do_cache(pasta=opcoes.CACHE_DA_API):
    """
    Monta a lista de jogos a partir das temporadas guardadas em disco.

    Nao gasta requisicao: o cache ja tem as temporadas encerradas, que sao
    justamente as completas.
    """
    from pathlib import Path

    linhas = []
    for arquivo in sorted(Path(pasta).glob("*.json")):
        payload = json.loads(arquivo.read_text(encoding="utf-8"))
        # A pasta tambem guarda o que nao e temporada: os nomes da reserva
        # do FotMob (nomes_*.json, listas) e o estado do ao vivo.
        if not isinstance(payload, dict) or "matches" not in payload:
            continue
        competicao = (payload.get("competition") or {}).get("name") or arquivo.stem
        for m in payload.get("matches", []):
            if m.get("status") != "FINISHED":
                continue
            ft = m["score"]["fullTime"]
            if ft["home"] is None or ft["away"] is None:
                continue
            ht = m["score"].get("halfTime") or {}
            linhas.append({
                "league": competicao,
                "date": m["utcDate"],
                "home": m["homeTeam"]["name"],
                "away": m["awayTeam"]["name"],
                "home_goals": ft["home"],
                "away_goals": ft["away"],
                "home_goals_ht": ht.get("home"),
                "away_goals_ht": ht.get("away"),
                "fixture_id": m["id"],
            })
    return linhas


def _tabela(titulo, colunas, linhas):
    print()
    print(titulo)
    print("-" * 78)
    print("".join(f"{nome:<{largura}}" for nome, largura in colunas))
    for linha in linhas:
        print("".join(
            f"{valor:<{largura}}"
            for valor, (_, largura) in zip(linha, colunas, strict=True)
        ))


def main():
    jogos = carregar_do_cache()
    print(f"{len(jogos)} jogos encerrados no cache")

    avaliados = rodar(jogos)
    print(f"{len(avaliados)} deles tinham historico suficiente para prever")
    if not avaliados:
        return

    primeiro = min(a["data"] for a in avaliados).date()
    ultimo = max(a["data"] for a in avaliados).date()
    print(f"periodo avaliado: {primeiro} a {ultimo}")

    _tabela(
        "ACERTO POR MERCADO (menor Brier e melhor; ganho compara com a media da liga)",
        [("mercado", 26), ("jogos", 8), ("brier", 9), ("log loss", 10),
         ("ganho", 8), ("acontece", 9)],
        [
            (
                m["mercado"][:25], f"{m['jogos']}", f"{m['brier']:.4f}",
                f"{m['log_loss']:.4f}", f"{m['ganho']:+.1%}",
                f"{m['taxa_real']:.0%}",
            )
            for m in por_mercado(avaliados)
        ],
    )

    _tabela(
        "CALIBRACAO DE 'SAEM 3 GOLS OU MAIS'",
        [("faixa", 16), ("jogos", 9), ("previsto", 11), ("aconteceu", 11)],
        [
            (c["faixa"], f"{c['jogos']}", f"{c['previsto']:.1%}",
             f"{c['aconteceu']:.1%}")
            for c in calibracao(avaliados)
        ],
    )

    destaque = entradas_destacadas(avaliados)
    print()
    print(
        f"ENTRADAS QUE O PAINEL TERIA DESTACADO: {destaque['total']} "
        f"(chance >= {ENTRADA_MIN_PROB:.0%} e desvio >= "
        f"{ENTRADA_MIN_DESVIO:.0%})"
    )
    print(
        f"  prometido {destaque['previsto']:.1%} | "
        f"bateu {destaque['acerto']:.1%}"
    )

    _tabela(
        "POR FAIXA DE CHANCE",
        [("faixa", 16), ("entradas", 11), ("prometido", 12), ("bateu", 10)],
        [
            (f["faixa"], f"{f['entradas']}", f"{f['previsto']:.1%}",
             f"{f['bateu']:.1%}")
            for f in destaque["faixas"]
        ],
    )

    _tabela(
        "POR MERCADO",
        [("mercado", 26), ("entradas", 11), ("prometido", 12), ("bateu", 10)],
        [
            (m["mercado"][:25], f"{m['entradas']}", f"{m['previsto']:.1%}",
             f"{m['bateu']:.1%}")
            for m in destaque["mercados"]
        ],
    )


if __name__ == "__main__":
    main()


def calibrar(avaliados, chaves=None):
    """
    Procura o quanto a convicção do modelo deveria ser reduzida.

    A calibracao mostrou o padrao classico de excesso de confianca: quando o
    modelo diz 75%, acontece menos; quando diz 30%, acontece mais. A correcao
    e puxar a previsao de volta para a media da liga:

        p_ajustado = media_da_liga + k * (p_modelo - media_da_liga)

    Com k = 1 nada muda; com k = 0,7 a convicção encolhe 30%. Este metodo
    testa varios k e devolve o que minimiza o log loss de cada planilhas_publicas.
    """
    chaves = chaves or [chave for chave, _ in MERCADOS]
    rotulos = dict(MERCADOS)
    saida = []

    for chave in chaves:
        amostra = [
            (a["probs"][chave], a["base"][chave],
             1.0 if a["resultado"][chave] else 0.0)
            for a in avaliados
            if a["resultado"][chave] is not None
        ]
        if not amostra:
            continue

        def perda(k, amostra=amostra):
            pares = [
                (min(max(base + k * (p - base), EPS), 1 - EPS), y)
                for p, base, y in amostra
            ]
            return _log_loss(pares)

        candidatos = [i / 20 for i in range(0, 25)]
        melhor_k = min(candidatos, key=perda)
        saida.append({
            "mercado": rotulos.get(chave, chave),
            "chave": chave,
            "jogos": len(amostra),
            "k": melhor_k,
            "log_loss_atual": perda(1.0),
            "log_loss_ajustado": perda(melhor_k),
        })

    return saida
