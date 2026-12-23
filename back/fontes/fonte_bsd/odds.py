"""
A media das odds das casas (o "consensus" da BSD, que a chave gratis da). Uma
lista so para todos os jogos, pelo que mudou nas ultimas horas: uns dez
pedidos por execucao, e nao um por jogo.
"""

from datetime import UTC, datetime, timedelta

from fontes.fonte_bsd import rede

# A BSD rele o jogo distante a cada 4 horas e grava o fechamento no apito.
# Com 30 horas, uma noite de PC desligado nao perde o fechamento de ninguem.
HORAS_PARA_TRAS = 30

# (mercado, resultado) na BSD -> o nosso nome.
PRECOS = {
    ("1x2", "HOME"): "casa",
    ("1x2", "DRAW"): "empate",
    ("1x2", "AWAY"): "fora",
    ("over_under_25", "over"): "mais_2_5",
    ("over_under_25", "under"): "menos_2_5",
}
MOMENTOS = {"atual": "decimal_odds", "abertura": "opening_decimal_odds",
            "fechamento": "closing_decimal_odds"}


def _juntar(linhas):
    """
    {id do jogo na BSD: {casas, atual, abertura, fechamento}}. `casas` e a menor
    contagem dos dois mercados (o de gols costuma ter menos); None quando a
    leitura nao trouxe os dois.
    """
    jogos: dict = {}
    contagens: dict = {}
    for linha in linhas:
        preco = PRECOS.get((linha.get("market"), linha.get("outcome")))
        if not preco or not linha.get("event_id"):
            continue
        jogo = jogos.setdefault(int(linha["event_id"]), {
            "casas": None, **{momento: {} for momento in MOMENTOS}})
        for momento, campo in MOMENTOS.items():
            if linha.get(campo):
                jogo[momento][preco] = float(linha[campo])
        por_mercado = contagens.setdefault(int(linha["event_id"]), {})
        mercado, quantas = linha["market"], linha.get("bookmaker_count") or 0
        por_mercado[mercado] = min(por_mercado.get(mercado, quantas), quantas)
    for evento, por_mercado in contagens.items():
        if len(por_mercado) == len({m for m, _ in PRECOS}):
            jogos[evento]["casas"] = min(por_mercado.values())
    return jogos


def medias_das_casas(horas=HORAS_PARA_TRAS):
    """As medias que a BSD releu nas ultimas `horas`, por id do jogo la."""
    desde = (datetime.now(UTC) - timedelta(hours=horas)).strftime("%Y-%m-%dT%H:%M:%SZ")
    linhas: list = []
    for mercado in dict.fromkeys(m for m, _ in PRECOS):
        linhas += rede.buscar_tudo("/odds/", {
            "market": mercado, "bookmaker_slug": "consensus",
            "updated_after": desde})
    return _juntar(linhas)
