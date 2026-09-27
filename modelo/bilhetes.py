"""
Os bilhetes: simples e multiplas montadas com as chances do modelo, sem
dinheiro nenhum - um jogo de pontos que tambem testa as probabilidades.

Vem de dois lugares: os montados a mao (bilhetes/AAAA-MM-DD.json, por
ferramentas/bilhete.py; o Git guarda quando cada um entrou) e os que o
pipeline monta sozinho todo dia (modelo/bilhetes_automaticos.py, tabela
bilhetes_automaticos do banco).

Os pontos: cada bilhete leva um valor em pontos (1, se nao disser); o que
bate devolve valor / (chance combinada), o que nao bate, 0. Uma multipla
de 25% com 10 pontos devolve 40. Se as chances do modelo estiverem certas,
cada bilhete devolve em media o proprio valor - o retorno somado tende ao
total colocado. Bem acima disso, o modelo esta sendo pessimista; bem
abaixo, otimista. E a mesma pergunta da calibracao, feita do jeito que a
gente usaria os numeros.

Regras:
  * uma selecao por jogo em cada bilhete (duas do mesmo jogo andam juntas,
    e multiplicar as chances seria mentir);
  * selecao montada depois do inicio do jogo nao vale (fica "anulada", e
    o bilhete segue com as outras);
  * a conferencia e a do banco (tabela mercados, a mesma da aba
    Desempenho): enquanto o mercado nao tem resultado, a selecao espera.

Cada selecao que falha ganha um porque, pelo xG do jogo (quando o FotMob
tem): se o xG concordava com a selecao, foi azar - o jogo deu razao ao
modelo e o placar nao; se discordava, foi leitura errada - o jogo foi
outro. Sem xG, so da para dizer se foi surpresa (chance alta) ou nao.
Somado por meses, e isso que separa a zebra do calculo errado.
"""

import json
import math
import sqlite3
from pathlib import Path

from modelo.gols.entradas import ENTRADAS

PASTA = Path(__file__).resolve().parent.parent / "bilhetes"
FRASES = {chave: frase for _, frase, chave in ENTRADAS}

ESTRUTURA = """
CREATE TABLE IF NOT EXISTS bilhetes_automaticos (
    dia     TEXT NOT NULL,
    ordem   INTEGER NOT NULL,
    bilhete TEXT NOT NULL,
    PRIMARY KEY (dia, ordem)
);
"""

MONTADOS_A_MAO = "Montados à mão"


def selecao_de(jogo, chave):
    """Uma selecao de um jogo previsto, com a chance de agora."""
    return {
        "fixture_id": int(jogo["fixture_id"]),
        "chave": chave,
        "jogo": f"{jogo['home']} x {jogo['away']}",
        "liga": jogo["league"],
        "inicio": jogo["utc_date"],
        "mercado": FRASES.get(chave, chave).format(
            casa=jogo.get("home_short") or jogo["home"],
            fora=jogo.get("away_short") or jogo["away"],
        ),
        "prob": round(float(jogo[chave]), 4),
    }


def ler(pasta=PASTA):
    """Os bilhetes montados a mao, de todos os dias."""
    bilhetes = []
    for arquivo in sorted(Path(pasta).glob("*.json")):
        for b in json.loads(arquivo.read_text(encoding="utf-8")):
            bilhetes.append({**b, "dia": arquivo.stem, "origem": "manual"})
    return bilhetes


def _conectar(db_path):
    conn = sqlite3.connect(db_path)
    conn.executescript(ESTRUTURA)
    return conn


def ler_do_banco(db_path, dia=None):
    """Os bilhetes automaticos (de um dia, ou todos)."""
    if not Path(db_path).exists():
        return []
    conn = _conectar(db_path)
    try:
        if dia:
            linhas = conn.execute(
                "SELECT dia, bilhete FROM bilhetes_automaticos WHERE dia = ? "
                "ORDER BY ordem", (dia,),
            )
        else:
            linhas = conn.execute(
                "SELECT dia, bilhete FROM bilhetes_automaticos ORDER BY dia, ordem"
            )
        return [{**json.loads(b), "dia": d} for d, b in linhas]
    finally:
        conn.close()


def gravar_no_banco(db_path, dia, bilhetes):
    conn = _conectar(db_path)
    with conn:
        for ordem, b in enumerate(bilhetes):
            conn.execute(
                "INSERT OR REPLACE INTO bilhetes_automaticos VALUES (?, ?, ?)",
                (dia, ordem, json.dumps(b, ensure_ascii=False)),
            )
    conn.close()


def _uma(conn, sql, parametros):
    try:
        return conn.execute(sql, parametros).fetchone()
    except sqlite3.OperationalError:  # tabela que o banco velho nao tem
        return None


def _do_banco(db_path, pares):
    """(fixture_id, chave) -> bateu, e fixture_id -> (placar, xg)."""
    if not pares or not Path(db_path).exists():
        return {}, {}
    conn = sqlite3.connect(db_path)
    try:
        resultados = {}
        for fixture_id, chave in pares:
            linha = _uma(
                conn, "SELECT bateu FROM mercados WHERE fixture_id = ? AND chave = ?",
                (fixture_id, chave),
            )
            resultados[(fixture_id, chave)] = (
                None if not linha or linha[0] is None else bool(linha[0])
            )
        jogos = {}
        for fixture_id in {f for f, _ in pares}:
            placar = _uma(conn, "SELECT gols_casa, gols_fora FROM previsoes "
                                "WHERE fixture_id = ?", (fixture_id,))
            depois = _uma(conn, "SELECT estatisticas FROM depois_do_jogo "
                                "WHERE fixture_id = ?", (fixture_id,))
            estatisticas = json.loads(depois[0]) if depois and depois[0] else None
            jogos[fixture_id] = (placar, (estatisticas or {}).get("xg"))
        return resultados, jogos
    finally:
        conn.close()


def _situacao(selecao, criado_em, bateu):
    # Os dois em UTC; os 19 primeiros caracteres (ate os segundos) comparam
    # certo mesmo com milissegundos num e nao no outro.
    if selecao["inicio"][:19] <= criado_em[:19]:
        return "anulada"
    if bateu is None:
        return "aguardando"
    return "bateu" if bateu else "nao_bateu"


def _xg_concordava(chave, xc, xf):
    """
    O xG do jogo concordava com a selecao? True, False, ou None quando ficou
    no meio. As margens sao largas de proposito: so conta o que o xG mostra
    com folga.
    """
    total, diferenca, menor = xc + xf, xc - xf, min(xc, xf)
    regras = {
        "home_win": (diferenca >= 0.4, diferenca <= 0),
        "away_win": (-diferenca >= 0.4, -diferenca <= 0),
        "home_or_draw": (diferenca >= -0.2, diferenca <= -0.6),
        "draw_or_away": (diferenca <= 0.2, diferenca >= 0.6),
        "no_draw": (abs(diferenca) >= 0.6, abs(diferenca) <= 0.2),
        "draw": (abs(diferenca) <= 0.3, abs(diferenca) >= 0.8),
        "over_1_5": (total >= 1.8, total <= 1.3),
        "over_2_5": (total >= 2.7, total <= 2.2),
        "over_3_5": (total >= 3.7, total <= 3.0),
        "under_1_5": (total <= 1.2, total >= 1.7),
        "under_2_5": (total <= 2.2, total >= 2.8),
        "under_3_5": (total <= 3.0, total >= 3.6),
        "btts": (menor >= 0.8, menor <= 0.4),
        "btts_nao": (menor <= 0.5, menor >= 0.9),
        "home_scores": (xc >= 1.0, xc <= 0.5),
        "away_scores": (xf >= 1.0, xf <= 0.5),
        "home_clean_sheet": (xf <= 0.5, xf >= 1.0),
        "away_clean_sheet": (xc <= 0.5, xc >= 1.0),
    }
    if chave not in regras:
        return None
    sim, nao = regras[chave]
    return True if sim else False if nao else None


def por_que_falhou(selecao, placar, xg):
    """(tipo, texto) de uma selecao que nao bateu: azar, leitura, indefinido, sem_xg."""
    gols = f" ({placar[0]}x{placar[1]})" if placar and placar[0] is not None else ""
    if xg:
        xc, xf = xg
        numeros = f"xG {xc:.1f} × {xf:.1f}".replace(".", ",")
        concordava = _xg_concordava(selecao["chave"], xc, xf)
        if concordava is True:
            return "azar", (f"Azar: pelo {numeros}, o jogo deu razão ao modelo; "
                            f"o placar{gols}, não.")
        if concordava is False:
            return "leitura", f"Leitura errada: pelo {numeros}, o jogo foi outro{gols}."
        return "indefinido", (f"Jogo equilibrado no {numeros}{gols}: "
                              "nem azar claro, nem erro claro.")
    chance = f"{selecao['prob']:.0%}"
    if selecao["prob"] >= 0.65:
        return "sem_xg", f"Surpresa: tinha {chance} de chance{gols}. Sem xG deste jogo."
    return "sem_xg", f"Dentro do esperado: tinha {chance}{gols}. Sem xG deste jogo."


def conferir(bilhetes, db_path):
    """Cada bilhete com a situacao de cada selecao, a chance, os pontos e o porque."""
    pares = {(s["fixture_id"], s["chave"]) for b in bilhetes for s in b["selecoes"]}
    resultados, jogos = _do_banco(db_path, pares)
    conferidos = []
    for b in bilhetes:
        selecoes = []
        for s in b["selecoes"]:
            situacao = _situacao(
                s, b["criado_em"], resultados.get((s["fixture_id"], s["chave"]))
            )
            selecao = {**s, "situacao": situacao}
            if situacao == "nao_bateu":
                placar, xg = jogos.get(s["fixture_id"], (None, None))
                tipo, texto = por_que_falhou(s, placar, xg)
                selecao["motivo_tipo"], selecao["motivo"] = tipo, texto
            selecoes.append(selecao)
        validas = [s for s in selecoes if s["situacao"] != "anulada"]
        chance = math.prod(s["prob"] for s in validas) if validas else None
        situacoes = {s["situacao"] for s in validas}
        if not validas:
            situacao = "anulado"
        elif "nao_bateu" in situacoes:
            situacao = "nao_bateu"
        elif "aguardando" in situacoes:
            situacao = "aguardando"
        else:
            situacao = "bateu"
        valor = float(b.get("valor", 1))
        conferidos.append({
            "nome": b["nome"],
            "estrategia": b.get("estrategia"),
            "origem": b.get("origem", "manual"),
            "valor": valor,
            "dia": b["dia"],
            "criado_em": b["criado_em"],
            "comentario": b.get("comentario"),
            "selecoes": selecoes,
            "chance": chance,
            "situacao": situacao,
            # Quantas selecoes falharam: "caiu por uma" tambem e informacao.
            "falharam": sum(s["situacao"] == "nao_bateu" for s in selecoes),
            "pontos": (valor / chance if situacao == "bateu" else 0.0)
            if situacao in ("bateu", "nao_bateu") else None,
        })
    return conferidos


def _placar(conferidos):
    fechados = [b for b in conferidos if b["pontos"] is not None]
    # Variancia do retorno de um bilhete de valor v e chance p: v^2 (1-p)/p.
    variancia = sum(
        b["valor"] ** 2 * (1 - b["chance"]) / b["chance"] for b in fechados
    )
    return {
        "bilhetes": len(conferidos),
        "conferidos": len(fechados),
        "bateram": sum(b["situacao"] == "bateu" for b in fechados),
        "bateram_esperado": sum(b["chance"] for b in fechados),
        "pontos": sum(b["pontos"] for b in fechados),
        # Com as chances certas, cada bilhete devolve o proprio valor.
        "pontos_esperados": sum(b["valor"] for b in fechados),
        "desvio": math.sqrt(variancia),
    }


def resumo(conferidos):
    """
    O placar geral (retorno contra o total colocado, com o desvio que a
    sorte explica), as selecoes e o porque de cada falha.
    """
    selecoes = [
        s for b in conferidos for s in b["selecoes"]
        if s["situacao"] in ("bateu", "nao_bateu")
    ]
    falhas = [s for s in selecoes if s["situacao"] == "nao_bateu"]
    return {
        **_placar(conferidos),
        "selecoes": len(selecoes),
        "selecoes_bateram": sum(s["situacao"] == "bateu" for s in selecoes),
        "selecoes_esperado": sum(s["prob"] for s in selecoes),
        "falhas": {
            tipo: sum(s.get("motivo_tipo") == tipo for s in falhas)
            for tipo in ("azar", "leitura", "indefinido", "sem_xg")
        },
    }


def por_estrategia(conferidos):
    """O placar de cada estrategia: onde as chances se sustentam e onde nao."""
    def nome(b):
        return b["estrategia"] or MONTADOS_A_MAO

    return [
        {"estrategia": n, **_placar([b for b in conferidos if nome(b) == n])}
        for n in sorted({nome(b) for b in conferidos})
    ]


def montar_arquivo(db_path=None, pasta=PASTA):
    """O conteudo de dados/bilhetes.json: o resumo e os bilhetes, do mais novo."""
    from nucleo import opcoes

    db_path = db_path or opcoes.BANCO
    conferidos = conferir(ler(pasta) + ler_do_banco(db_path), db_path)
    return {
        "resumo": resumo(conferidos),
        "estrategias": por_estrategia(conferidos),
        "bilhetes": sorted(conferidos, key=lambda b: b["criado_em"], reverse=True),
    }
