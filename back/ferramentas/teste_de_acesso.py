r"""
Confere se cada fonte de dados responde a partir desta máquina.

Para separar "a fonte caiu" de "o código quebrou". Cada fonte é
pedida do mesmo jeito que o pipeline pede - mesmos endereços, mesmos
cabeçalhos -, uma vez só, sem gravar nada em cache.

Rodar:
    .venv\Scripts\python.exe ferramentas\teste_de_acesso.py

Sai com erro (código 1) se alguma fonte essencial falhar.
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fontes import fonte_bsd as bsd
from fontes import fonte_eloratings as eloratings
from fontes import fonte_football_data_org as api
from fontes import fonte_understat as understat
from fontes.fonte_bsd import rede
from nucleo import opcoes

CHAVE_DA_BSD = {"Authorization": f"Token {opcoes.CHAVE_DA_BSD}"}

# (nome, sessão ou None, endereço, parâmetros, cabeçalhos extras, essencial?)
PEDIDOS = [
    ("football-data.org (jogos)", api.sessao,
     f"{api.ENDERECO}/competitions/PL/matches", {"season": opcoes.TEMPORADA_ATUAL - 1},
     {}, True),
    ("football-data.co.uk (planilhas)", None,
     "https://www.football-data.co.uk/fixtures.csv", {}, {}, True),
    ("BSD (liga)", rede.sessao,
     f"{rede.ENDERECO}/leagues/9/", {}, CHAVE_DA_BSD, False),
    ("BSD (jogos do dia)", rede.sessao,
     f"{rede.ENDERECO}/events/", {"date_from": time.strftime("%Y-%m-%d"),
                                  "date_to": time.strftime("%Y-%m-%d")},
     CHAVE_DA_BSD, False),
    ("BSD (escudo)", rede.sessao, bsd.escudo(1), {}, {}, False),
    ("eloratings.net (ranking)", eloratings.sessao,
     f"{eloratings.ENDERECO}/World.tsv", {}, {}, False),
    ("eloratings.net (resultados)", eloratings.sessao,
     f"{eloratings.ENDERECO}/{opcoes.TEMPORADA_ATUAL - 1}_results.tsv", {}, {},
     False),
    ("eloratings.net (nomes)", eloratings.sessao,
     f"{eloratings.ENDERECO}/en.teams.tsv", {}, {}, False),
    ("Understat (xG)", None,
     understat.URL.format(liga="EPL", ano=opcoes.TEMPORADA_ATUAL - 1), {},
     {**understat.CABECALHO,
      "Referer": f"https://understat.com/league/EPL/{opcoes.TEMPORADA_ATUAL - 1}"},
     False),
]


def testar(sessao, url, parametros, cabecalhos):
    import requests

    inicio = time.monotonic()
    try:
        resposta = (sessao or requests).get(
            url, params=parametros, headers=cabecalhos or None, timeout=30
        )
    except requests.RequestException as erro:
        return None, 0, f"sem resposta: {type(erro).__name__}"
    tempo = time.monotonic() - inicio
    tipo = resposta.headers.get("Content-Type", "").split(";")[0]
    detalhe = f"{len(resposta.content):,} bytes, {tipo}"
    if resposta.status_code == 200 and url.endswith(".tsv"):
        # 200 nao basta: um bloqueio pode devolver uma pagina HTML com 200.
        linhas = [li for li in resposta.text.splitlines() if "	" in li]
        detalhe += f", {len(linhas)} linhas com tabulação"
        if not linhas:
            return 0, tempo, detalhe + f" - começa com: {resposta.text[:120]!r}"
    if resposta.status_code != 200 and "json" in tipo:
        # A mensagem da fonte diz o motivo (chave invalida, limite...).
        detalhe += f" - {resposta.text[:200]}"
    return resposta.status_code, tempo, detalhe


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    # O tamanho, nunca o valor: diz se veio cortada ou com sobra.
    chave = (
        f"presente ({len(opcoes.CHAVE_DA_API)} caracteres; o normal e 32)"
        if opcoes.CHAVE_DA_API else "AUSENTE"
    )
    print(f"Chave da football-data.org: {chave}")
    print()
    falhas_essenciais = 0
    for nome, sessao, url, parametros, cabecalhos, essencial in PEDIDOS:
        status, tempo, detalhe = testar(sessao, url, parametros, cabecalhos)
        ok = status == 200
        marca = "OK  " if ok else "FALHOU"
        print(f"  {marca} {nome:<32} {status or '-':>4}  {tempo:5.1f}s  {detalhe}")
        if not ok and essencial:
            falhas_essenciais += 1
        time.sleep(1)
    print()
    if falhas_essenciais:
        print(f"{falhas_essenciais} fonte(s) essencial(is) falharam.")
        return 1
    print("As fontes essenciais responderam.")
    return 0


if __name__ == "__main__":
    from nucleo import registro

    registro.configurar()
    sys.exit(main())
