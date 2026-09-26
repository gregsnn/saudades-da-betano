"""
A chance de cada mercado com o jogo rolando.

Pega os gols esperados que o painel calculou antes do jogo (gravados em
historico.db) e projeta o resto a partir do minuto e do placar de agora.

Rodar, da pasta do projeto:
    .venv\\Scripts\\python.exe ferramentas\\ao_vivo.py "Arsenal" "Chelsea" 60 1 1
    .venv\\Scripts\\python.exe ferramentas\\ao_vivo.py "Arsenal" "Chelsea" 45+2 0 0

Jogo que o painel nao previu (selecao, liga fora da base): informe os gols
esperados na mao, e se souber, a media de gols da liga:
    ... ao_vivo.py "Haiti" "Trinidad" 34 1 1 --lambdas 2.7 0.8 --media 2.6

Para saber se um cashout esta bom, diga quanto a aposta paga e em que
mercado ela esta:
    ... ao_vivo.py "Haiti" "Trinidad" 34 1 1 --lambdas 2.7 0.8 \\
        --retorno 3660 --mercado over_2_5
"""

import argparse
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modelo import ao_vivo, banco
from nucleo import opcoes
from nucleo.nomes_de_times import casar, montar_indice


def buscar_previsao(banco, casa, fora):
    """
    A previsao gravada para este confronto, a de data mais proxima de agora.
    None se o painel nunca previu este jogo.
    """
    conn = sqlite3.connect(banco)
    try:
        linhas = conn.execute(
            "SELECT casa, fora, liga, data_jogo, lambda_casa, lambda_fora "
            "FROM previsoes"
        ).fetchall()
    finally:
        conn.close()

    nome_casa = casar(casa, montar_indice({linha[0] for linha in linhas}))
    nome_fora = casar(fora, montar_indice({linha[1] for linha in linhas}))
    candidatas = [
        linha for linha in linhas
        if linha[0] == nome_casa and linha[1] == nome_fora
    ]
    if not candidatas:
        return None

    agora = datetime.now(UTC)

    def distancia(linha):
        quando = datetime.fromisoformat(linha[3].replace("Z", "+00:00"))
        return abs((quando - agora).total_seconds())

    casa, fora, liga, data_jogo, lambda_casa, lambda_fora = min(
        candidatas, key=distancia
    )
    return {"casa": casa, "fora": fora, "liga": liga, "data": data_jogo,
            "lambda_casa": lambda_casa, "lambda_fora": lambda_fora}


def _odd_justa(chance):
    return f"{1 / chance:.2f}" if chance > 0.001 else "-"


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Chance de cada mercado com o jogo rolando."
    )
    parser.add_argument("casa")
    parser.add_argument("fora")
    parser.add_argument("minuto", help='como aparece na tela: 34, 45+2, 90+3')
    parser.add_argument("gols_casa", type=int)
    parser.add_argument("gols_fora", type=int)
    parser.add_argument("--lambdas", nargs=2, type=float,
                        metavar=("CASA", "FORA"),
                        help="gols esperados antes do jogo, se o painel nao previu")
    parser.add_argument("--media", type=float,
                        help="media de gols por jogo da liga (casa + fora)")
    parser.add_argument("--retorno", type=float,
                        help="quanto a aposta paga se bater")
    parser.add_argument("--mercado",
                        help="chave do mercado da aposta: over_2_5, btts, home_win...")
    args = parser.parse_args(argv)

    casa, fora, media = args.casa, args.fora, args.media
    if args.lambdas:
        lambda_casa, lambda_fora = args.lambdas
        origem = "informados na mão"
    else:
        previsto = buscar_previsao(opcoes.BANCO, args.casa, args.fora)
        if not previsto:
            print(f"O painel não tem previsão para {args.casa} x {args.fora}.")
            print("Informe os gols esperados com --lambdas CASA FORA.")
            return 1
        casa, fora = previsto["casa"], previsto["fora"]
        lambda_casa, lambda_fora = previsto["lambda_casa"], previsto["lambda_fora"]
        origem = f"previsão do painel, {previsto['liga']}"
        if media is None:
            media = banco.media_de_gols_da_liga(opcoes.BANCO, previsto["liga"])

    probs = ao_vivo.probabilidades(
        lambda_casa, lambda_fora, args.minuto,
        args.gols_casa, args.gols_fora, media,
    )

    print(f"\n{casa} {args.gols_casa} x {args.gols_fora} {fora}  ({args.minuto}')")
    print(
        f"Gols esperados antes do jogo: {lambda_casa:.2f} x "
        f"{lambda_fora:.2f} ({origem})"
    )
    if media:
        print(f"Total encolhido para a média da liga: {media:.2f} gols por jogo")
    print(
        f"Ainda devem sair {probs['gols_restantes']:.2f} gols "
        f"({probs['gols_restantes_casa']:.2f} x {probs['gols_restantes_fora']:.2f})"
    )
    print(
        f"Próximo gol: {casa} {probs['proximo_gol_casa']:.0%} · "
        f"{fora} {probs['proximo_gol_fora']:.0%} · "
        f"não sai mais gol {probs['sem_mais_gols']:.0%}"
    )

    grupo_atual = None
    for grupo, frase, chave in ao_vivo.MERCADOS_AO_VIVO:
        if grupo != grupo_atual:
            print(f"\n{grupo}")
            grupo_atual = grupo
        chance = probs[chave]
        texto = frase.format(casa=casa, fora=fora)
        print(f"  {texto:<42}{chance:>6.0%}   odd justa {_odd_justa(chance)}")

    if args.retorno and args.mercado:
        if args.mercado not in probs:
            chaves = ", ".join(chave for _, _, chave in ao_vivo.MERCADOS_AO_VIVO)
            print(f"\nMercado desconhecido: {args.mercado}. Use um de: {chaves}")
            return 1
        chance = probs[args.mercado]
        justo = ao_vivo.valor_justo(args.retorno, chance)
        print(
            f"\nSua aposta paga R$ {args.retorno:,.2f} e bate em {chance:.0%}: "
            f"vale hoje R$ {justo:,.2f}."
        )
        print(
            "Cashout acima disso: a casa está pagando bem. "
            "Abaixo: segurar vale mais, em média."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
