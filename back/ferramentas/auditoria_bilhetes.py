"""
A auditoria dos bilhetes (05/10/2026, virou ferramenta em 07/10): refaz do
zero, com os dados de producao, cada conta da cadeia dos bilhetes e compara
com o que o app gravou.

    python ferramentas/auditoria_bilhetes.py <pasta com historico.db e dados/>

  1. a chance de cada bilhete = o produto das selecoes validas
  2. cada selecao decidida = a conferencia do banco (tabela mercados)
  3. o resultado do bilhete = o das selecoes dele
  4. a banca refeita dia a dia (aposta de 0,1% da banca do dia, retorno pela
     chance) = a do bilhetes.json, e o apostado/voltou
  5. os selos: bateram x esperado, com o z e a chance exata de ficar tao
     longe por sorte (Poisson-binomial), e o veredito do app ao lado (que e
     pelos pontos, nao pela contagem)
  6. as pernas de cada selo de multipla e ao vivo: previsto x bateu

Sai com 1 se alguma conta (1 a 4) nao bater.
"""

import json
import math
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from modelo.bilhetes import tag_de  # noqa: E402
from modelo.bilhetes.banca import BANCA_INICIAL, FRACAO_POR_BILHETE  # noqa: E402

DECIDIDO = ("bateu", "nao_bateu")


def _cauda(chances, k, acima):
    """P(bateram >= k) (acima) ou <= k, se cada bilhete bate com a sua chance."""
    d = [1.0]
    for q in chances:
        novo = [0.0] * (len(d) + 1)
        for i, v in enumerate(d):
            novo[i] += v * (1 - q)
            novo[i + 1] += v * q
        d = novo
    return sum(d[k:]) if acima else sum(d[: k + 1])


def chances(bilhetes):
    erros = []
    for b in bilhetes:
        validas = [s for s in b["selecoes"] if s.get("situacao") != "anulada"]
        if b["situacao"] == "anulado" or not validas:
            continue
        produto = math.prod(s["prob"] for s in validas)
        if b["chance"] is None or abs(produto - b["chance"]) > 1e-4:
            erros.append(
                f"{b['dia']} {b['nome']}: produto {produto:.4f}, gravada {b['chance']}"
            )
    return erros


def conferencia(bilhetes, mercados):
    erros = []
    for b in bilhetes:
        for s in b["selecoes"]:
            if s.get("situacao") not in DECIDIDO:
                continue
            valores = [
                mercados.get((s["fixture_id"], k)) for k in s["chave"].split("+")
            ]
            if any(v is None for v in valores):
                continue  # compactado: ja nao esta linha a linha no banco
            esperado = "bateu" if all(valores) else "nao_bateu"
            if s["situacao"] != esperado:
                erros.append(
                    f"{b['dia']} {b['nome']} / {s['jogo']} {s['chave']}: "
                    f"{s['situacao']}, o banco diz {esperado}"
                )
    return erros


def resultado(bilhetes):
    erros = []
    for b in bilhetes:
        st = [
            s.get("situacao") for s in b["selecoes"] if s.get("situacao") != "anulada"
        ]
        if not st:
            esperado = "anulado"
        elif "nao_bateu" in st:
            esperado = "nao_bateu"
        elif all(v == "bateu" for v in st):
            esperado = "bateu"
        else:
            esperado = "aguardando"
        if esperado != b["situacao"]:
            erros.append(
                f"{b['dia']} {b['nome']}: {b['situacao']}, as selecoes dizem {esperado}"
            )
    return erros


def banca(arquivo):
    erros = []
    bilhetes = arquivo["bilhetes"]
    decidido, em_jogo = BANCA_INICIAL, 0.0
    for dia in sorted({b["dia"] for b in bilhetes}):
        aposta = round(decidido * FRACAO_POR_BILHETE, 4)
        for b in sorted(
            (b for b in bilhetes if b["dia"] == dia), key=lambda b: b["criado_em"]
        ):
            if abs((b.get("aposta") or 0) - aposta) > 1e-9:
                erros.append(
                    f"{dia} {b['nome']}: aposta {b.get('aposta')}, devia {aposta}"
                )
            if b["situacao"] == "bateu" and b["chance"]:
                decidido += aposta / b["chance"] - aposta
            elif b["situacao"] == "nao_bateu":
                decidido -= aposta
            elif b["situacao"] == "aguardando":
                em_jogo += aposta
    atual = round(decidido - em_jogo, 2)
    if abs(atual - arquivo["banca"]["atual"]) > 0.011:
        erros.append(f"banca refeita {atual}, o app tem {arquivo['banca']['atual']}")
    decididos = [b for b in bilhetes if b["situacao"] in DECIDIDO]
    apostado = sum(b.get("aposta") or 0 for b in decididos)
    voltou = sum(
        (b.get("aposta") or 0) / b["chance"]
        for b in decididos
        if b["situacao"] == "bateu" and b["chance"]
    )
    for nome, refeito in (("apostado", apostado), ("voltou", voltou)):
        if abs(refeito - arquivo["resumo"][nome]) > 0.011:
            erros.append(
                f"{nome} refeito {refeito:.2f}, o app tem {arquivo['resumo'][nome]:.2f}"
            )
    return erros, atual


def selos(arquivo):
    grupos = defaultdict(list)
    for b in arquivo["bilhetes"]:
        if b["situacao"] in DECIDIDO:
            grupos[tag_de(b)].append(b)
    do_app = {e["estrategia"]: e for e in arquivo["estrategias"]}
    linhas = []
    for tag, lista in sorted(grupos.items()):
        cs = [b["chance"] for b in lista]
        k = sum(b["situacao"] == "bateu" for b in lista)
        esperado = sum(cs)
        desvio = math.sqrt(sum(c * (1 - c) for c in cs)) or 1.0
        z = (k - esperado) / desvio
        p = _cauda(cs, k, k > esperado)
        linhas.append(
            f"  {tag:24} {len(lista):4} bilhetes, bateram {k:4} "
            f"(esperado {esperado:6.1f}), z {z:+.2f}, p {p:.3f} | app: "
            f"{do_app.get(tag, {}).get('veredito')}"
        )
    return linhas


def pernas(arquivo):
    grupos = defaultdict(list)
    for b in arquivo["bilhetes"]:
        if (
            b["situacao"] in DECIDIDO
            and b["selecoes"]
            and (len(b["selecoes"]) > 1 or b.get("tipo") == "ao_vivo")
        ):
            grupos[tag_de(b)] += [
                s for s in b["selecoes"] if s.get("situacao") in DECIDIDO
            ]
    linhas = []
    for tag, ps in sorted(grupos.items()):
        previsto = sum(s["prob"] for s in ps)
        bateram = sum(s["situacao"] == "bateu" for s in ps)
        desvio = math.sqrt(sum(s["prob"] * (1 - s["prob"]) for s in ps)) or 1.0
        linhas.append(
            f"  {tag:24} {len(ps):4} pernas: previsto {previsto / len(ps):.1%}, "
            f"bateram {bateram / len(ps):.1%}, z {(bateram - previsto) / desvio:+.2f}"
        )
    return linhas


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    pasta = Path(argv[1])
    arquivo = json.loads(
        (pasta / "dados" / "bilhetes.json").read_text(encoding="utf-8")
    )
    conn = sqlite3.connect(pasta / "historico.db")
    mercados = {
        (f, k): v
        for f, k, v in conn.execute(
            "SELECT fixture_id, chave, bateu FROM mercados WHERE bateu IS NOT NULL"
        )
    }
    conn.close()
    bilhetes = arquivo["bilhetes"]
    print(f"Auditoria de {len(bilhetes)} bilhetes\n")
    erros_banca, atual = banca(arquivo)
    contas = [
        ("1. chance = produto das selecoes", chances(bilhetes)),
        ("2. selecao = conferencia do banco", conferencia(bilhetes, mercados)),
        ("3. bilhete = suas selecoes", resultado(bilhetes)),
        (f"4. banca refeita ({atual:.2f}), apostado e voltou", erros_banca),
    ]
    falhou = False
    for titulo, erros in contas:
        falhou |= bool(erros)
        print(
            f"{'ok  ' if not erros else 'ERRO'} {titulo}"
            + (f": {len(erros)}" if erros else "")
        )
        for e in erros[:10]:
            print(f"       {e}")
    print("\n5. selos (o veredito do app e pelos pontos):")
    print("\n".join(selos(arquivo)))
    print("\n6. pernas por selo (multiplas e ao vivo):")
    print("\n".join(pernas(arquivo)))
    return 1 if falhou else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv))
