"""
Os bilhetes: simples e multiplas montadas com as chances do modelo, sem
dinheiro nenhum - um jogo de pontos que tambem testa as probabilidades.

Cada bilhete mora num arquivo do repositorio (bilhetes/AAAA-MM-DD.json),
escrito por ferramentas/bilhete.py com a hora em que foi montado. O Git
guarda quando cada um entrou: da para provar que foi antes dos jogos.

Os pontos: cada bilhete leva um valor em pontos (1, se o arquivo nao
disser); o que bate devolve valor / (chance combinada), o que nao bate, 0.
Uma multipla de 25% com 10 pontos devolve 40. Se as chances do modelo
estiverem certas, cada bilhete devolve em media o proprio valor - o
retorno somado tende ao total colocado. Bem acima disso, o modelo esta
sendo pessimista; bem abaixo, otimista. E a mesma pergunta da
calibracao, feita do jeito que a gente usaria os numeros.

Regras:
  * uma selecao por jogo em cada bilhete (duas do mesmo jogo andam juntas,
    e multiplicar as chances seria mentir);
  * selecao montada depois do inicio do jogo nao vale (fica "anulada", e
    o bilhete segue com as outras);
  * a conferencia e a do banco (tabela mercados, a mesma da aba
    Desempenho): enquanto o mercado nao tem resultado, a selecao espera.
"""

import json
import math
import sqlite3
from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent / "bilhetes"


def ler(pasta=PASTA):
    """Todos os bilhetes, de todos os dias, na ordem em que foram montados."""
    bilhetes = []
    for arquivo in sorted(Path(pasta).glob("*.json")):
        for b in json.loads(arquivo.read_text(encoding="utf-8")):
            bilhetes.append({**b, "dia": arquivo.stem})
    return bilhetes


def _resultados(db_path, pares):
    """(fixture_id, chave) -> True/False/None, do banco."""
    if not pares or not Path(db_path).exists():
        return {}
    conn = sqlite3.connect(db_path)
    try:
        saida = {}
        for fixture_id, chave in pares:
            try:
                linha = conn.execute(
                    "SELECT bateu FROM mercados WHERE fixture_id = ? AND chave = ?",
                    (fixture_id, chave),
                ).fetchone()
            except sqlite3.OperationalError:
                return {}
            saida[(fixture_id, chave)] = (
                None if not linha or linha[0] is None else bool(linha[0])
            )
        return saida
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


def conferir(bilhetes, db_path):
    """Cada bilhete com a situacao de cada selecao, a chance e os pontos."""
    pares = {(s["fixture_id"], s["chave"]) for b in bilhetes for s in b["selecoes"]}
    resultados = _resultados(db_path, pares)
    conferidos = []
    for b in bilhetes:
        selecoes = [
            {**s, "situacao": _situacao(
                s, b["criado_em"], resultados.get((s["fixture_id"], s["chave"]))
            )}
            for s in b["selecoes"]
        ]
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
            "valor": valor,
            "dia": b["dia"],
            "criado_em": b["criado_em"],
            "comentario": b.get("comentario"),
            "selecoes": selecoes,
            "chance": chance,
            "situacao": situacao,
            "pontos": (valor / chance if situacao == "bateu" else 0.0)
            if situacao in ("bateu", "nao_bateu") else None,
        })
    return conferidos


def resumo(conferidos):
    """
    O placar geral. Os pontos esperados sao o numero de bilhetes conferidos
    (cada um vale 1 em media, se as chances estiverem certas); o desvio diz
    quanto de diferenca e so sorte.
    """
    fechados = [b for b in conferidos if b["pontos"] is not None]
    selecoes = [
        s for b in conferidos for s in b["selecoes"]
        if s["situacao"] in ("bateu", "nao_bateu")
    ]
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
        "selecoes": len(selecoes),
        "selecoes_bateram": sum(s["situacao"] == "bateu" for s in selecoes),
        "selecoes_esperado": sum(s["prob"] for s in selecoes),
    }


def montar_arquivo(db_path=None, pasta=PASTA):
    """O conteudo de dados/bilhetes.json: o resumo e os bilhetes, do mais novo."""
    from nucleo import opcoes

    conferidos = conferir(ler(pasta), db_path or opcoes.BANCO)
    return {
        "resumo": resumo(conferidos),
        "bilhetes": sorted(conferidos, key=lambda b: b["criado_em"], reverse=True),
    }
