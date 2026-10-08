"""
Os bilhetes de um dia: azar ou erro?

Separa o que o modelo prometeu do que aconteceu, com a variacao normal
junto - para dizer se um dia de muito red e so a moeda caindo do lado errado
ou se ha um erro de verdade (um mercado, uma liga, um tipo de linha que
falha sempre). Le o banco local: traga antes o historico.db do ramo dados do GitHub.

    .venv\\Scripts\\python.exe ferramentas\\revisar_bilhetes_do_dia.py [AAAA-MM-DD]
"""

import math
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from casos import bilhetes as guardados  # noqa: E402
from modelo import bilhetes  # noqa: E402
from nucleo import opcoes  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def _linha(rotulo, casos):
    """rotulo: n, prometido, aconteceu, e a distancia em desvios-padrao."""
    n = len(casos)
    if not n:
        return None
    prometido = sum(p for p, _ in casos)
    aconteceu = sum(y for _, y in casos)
    desvio = math.sqrt(sum(p * (1 - p) for p, _ in casos)) or 1e-9
    z = (aconteceu - prometido) / desvio
    marca = "  <- fora do normal" if abs(z) > 2 else ""
    return (f"  {rotulo:<28} {n:>4}  prometido {prometido:6.1f}  "
            f"aconteceu {aconteceu:4.0f}  ({z:+.1f} dp){marca}")


def _bilhetes_por_tipo(fechados):
    print("Bilhetes, por tipo (chance do bilhete contra o que bateu):")
    por_tipo = defaultdict(list)
    for b in fechados:
        caso = (b["chance"], b["situacao"] == "bateu")
        por_tipo[b.get("tipo") or "manual"].append(caso)
    for tipo, casos in sorted(por_tipo.items()):
        print(_linha(tipo, casos))
    print(_linha("todos", [c for casos in por_tipo.values() for c in casos]))


def _selecoes_conferidas(feitos):
    # Cada selecao conferida, uma vez so (o mesmo mercado em dois bilhetes
    # conta uma vez): e o que diz se a probabilidade esta certa.
    selecoes = {}
    for b in feitos:
        for s in b["selecoes"]:
            if s["situacao"] in ("bateu", "nao_bateu"):
                selecoes[(s["fixture_id"], s["chave"])] = s
    print(f"\nSeleções conferidas (sem repetir): {len(selecoes)}")
    por_faixa = defaultdict(list)
    por_mercado = defaultdict(list)
    por_liga = defaultdict(list)
    for s in selecoes.values():
        caso = (s["prob"], s["situacao"] == "bateu")
        faixa = min(int(s["prob"] * 10), 9)
        por_faixa[f"{faixa * 10}% a {faixa * 10 + 10}%"].append(caso)
        for parte in s["chave"].split("+"):
            por_mercado[bilhetes.familia_de(parte)].append(caso)
        por_liga[s.get("liga") or "?"].append(caso)
    for titulo, grupos in (("por faixa de chance", por_faixa),
                           ("por família de mercado", por_mercado),
                           ("por liga", por_liga)):
        print(f"\nSeleções {titulo}:")
        for rotulo, casos in sorted(grupos.items()):
            linha = _linha(rotulo, casos)
            if linha:
                print(linha)


def _reds_das_seguras(fechados):
    print("\nReds das barbadas e equilibradas (as de risco baixo):")
    motivos = defaultdict(int)
    for b in fechados:
        estrategia = (b.get("estrategia") or "").lower()
        segura = "barbada" in estrategia or "equilibrada" in estrategia
        if b["situacao"] != "nao_bateu" or not segura:
            continue
        for s in b["selecoes"]:
            if s["situacao"] == "nao_bateu":
                motivos[s.get("motivo_tipo") or "sem motivo"] += 1
                nome = b.get("estrategia") or b["nome"]
                print(f"  {nome}: {s['jogo']} · {s['chave']} ({s['prob']:.0%}) - "
                      f"{s.get('motivo') or 'sem motivo'}")
    if motivos:
        print("\nPor que caíram: " + ", ".join(f"{k} {v}" for k, v in motivos.items()))


def main(dia):
    feitos = guardados.conferir(guardados.ler_do_banco(opcoes.BANCO, dia)
                               + [b for b in guardados.ler() if b.get("dia") == dia],
                               opcoes.BANCO)
    fechados = [b for b in feitos if b["situacao"] in ("bateu", "nao_bateu")]
    print(f"Bilhetes de {dia}: {len(feitos)} ({len(fechados)} conferidos, "
          f"{len(feitos) - len(fechados)} esperando)\n")
    _bilhetes_por_tipo(fechados)
    _selecoes_conferidas(feitos)
    _reds_das_seguras(fechados)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat())
