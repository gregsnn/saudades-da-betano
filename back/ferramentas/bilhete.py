r"""
Monta os bilhetes (modelo/bilhetes.py) a partir das chances do painel.

    Os jogos do dia e a chance de cada mercado:
    .venv\Scripts\python.exe ferramentas\bilhete.py candidatos [--dia 2026-09-27]
        [--min 0.55] [--max 0.92] [--liga Série]

    Um bilhete ("fixture_id:chave"):
    .venv\Scripts\python.exe ferramentas\bilhete.py montar --nome "Múltipla 1" \
        --comentario "por que" 3005181827:over_1_5 543210:home_win

As chances vem de dados/jogos.json, as da ultima atualizacao. A chance fica
gravada no bilhete como estava na hora de montar, junto com a hora - e e ela
que vale nos pontos.
Vai para o banco, no dia (de Brasilia) do primeiro jogo, e entra na aba na
atualizacao seguinte. O dono monta pela tela (aba Bilhetes > Montar o meu).
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from casos import bilhete_a_mao  # noqa: E402
from modelo.bilhetes import a_mao  # noqa: E402
from modelo.gols.conferencia import VERIFICADORES  # noqa: E402
from modelo.mercados_do_app import DE_BILHETE  # noqa: E402
from modelo.modelo_de_gols import ENTRADAS  # noqa: E402
from nucleo import opcoes  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BRASILIA = opcoes.BRASILIA
FRASES = {chave: frase for _, frase, chave in ENTRADAS}


def _jogos():
    arquivo = Path(opcoes.PASTA_DADOS) / "jogos.json"
    return {j["fixture_id"]: j for j in json.loads(arquivo.read_text(encoding="utf-8"))}


def _inicio(jogo):
    return datetime.fromisoformat(jogo["utc_date"].replace("Z", "+00:00"))


def _mercados(jogo):
    """(chave, rotulo, chance, diferenca para o normal da liga)."""
    deltas = jogo.get("deltas") or {}
    saida = []
    for chave in VERIFICADORES:
        prob = jogo.get(chave)
        if isinstance(prob, float):
            rotulo = FRASES.get(chave, chave).format(
                casa=jogo["home_short"], fora=jogo["away_short"]
            )
            saida.append((chave, rotulo, prob, deltas.get(chave)))
    return saida


def candidatos(dia, minimo, maximo, liga):
    agora = datetime.now(BRASILIA)
    jogos = [
        j for j in _jogos().values()
        if _inicio(j).astimezone(BRASILIA).date().isoformat() == dia
        and _inicio(j) > agora
        and (not liga or liga.lower() in j["league"].lower())
    ]
    for j in sorted(jogos, key=_inicio):
        hora = _inicio(j).astimezone(BRASILIA).strftime("%H:%M")
        print(f"\n{hora} {j['home']} x {j['away']} ({j['league_nome']}) "
              f"id {j['fixture_id']} · confiança {j['confidence']} · "
              f"{j['expected_total']:.2f} gols esperados")
        for chave, rotulo, prob, delta in sorted(_mercados(j), key=lambda m: -m[2]):
            if chave in DE_BILHETE and minimo <= prob <= maximo:
                extra = f" ({delta * 100:+.0f} vs liga)" if delta is not None else ""
                print(f"   {prob:5.1%}  {chave:<18} {rotulo}{extra}")
    print(f"\n{len(jogos)} jogos ainda por começar em {dia}.")


def montar(nome, comentario, pedidos):
    escolhas = [(int(fixture), chave) for fixture, _, chave in
                (p.partition(":") for p in pedidos)]
    try:
        dia, bilhete = a_mao.montar(escolhas, _jogos(), datetime.now(UTC), nome,
                                    comentario)
        bilhete_a_mao.guardar(opcoes.BANCO, dia, bilhete)
    except a_mao.EscolhaInvalida as erro:
        sys.exit(str(erro))
    for s in bilhete["selecoes"]:
        print(f"  {s['prob']:5.1%}  {s['jogo']}: {s['mercado']}")
    chance = a_mao.chance_de(bilhete)
    print(f"{nome}: chance {chance:.1%} ({1 / chance:.1f}x), no dia {dia}")


def main():
    args = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = args.add_subparsers(dest="comando", required=True)
    c = sub.add_parser("candidatos")
    c.add_argument("--dia", default=datetime.now(BRASILIA).date().isoformat())
    c.add_argument("--min", type=float, default=0.55)
    c.add_argument("--max", type=float, default=0.92)
    c.add_argument("--liga")
    m = sub.add_parser("montar")
    m.add_argument("--nome", required=True)
    m.add_argument("--comentario")
    m.add_argument("selecoes", nargs="+", help="fixture_id:chave")
    a = args.parse_args()
    if a.comando == "candidatos":
        candidatos(a.dia, a.min, a.max, a.liga)
    else:
        montar(a.nome, a.comentario, a.selecoes)


if __name__ == "__main__":
    main()
