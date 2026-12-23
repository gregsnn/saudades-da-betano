"""
Cada mercado como um passo de bilhete, do jeito que um site de apostas
mostra: a linha em destaque ("Menos de 4.5") e o mercado embaixo ("Total de
gols"). Os nomes dos times ficam como {casa} e {fora} - quem mostra poe o
nome curto ou o inteiro, conforme o espaco.

Ate 29/09/2026 esta tabela morava na tela (painel/src/util/passos.ts); agora
o servidor manda o passo pronto junto de cada mercado.
"""

from modelo.conferencia_ao_vivo import linha_extra

GOLS = {
    "over_0_5": ("Mais de 0.5", "Total de gols"),
    "over_1_5": ("Mais de 1.5", "Total de gols"),
    "over_2_5": ("Mais de 2.5", "Total de gols"),
    "over_3_5": ("Mais de 3.5", "Total de gols"),
    "over_4_5": ("Mais de 4.5", "Total de gols"),
    "under_1_5": ("Menos de 1.5", "Total de gols"),
    "under_2_5": ("Menos de 2.5", "Total de gols"),
    "under_3_5": ("Menos de 3.5", "Total de gols"),
    "under_4_5": ("Menos de 4.5", "Total de gols"),
    "total_2_or_3": ("2 ou 3 gols", "Total de gols"),
    "btts": ("Sim", "Ambas marcam"),
    "btts_nao": ("Não", "Ambas marcam"),
    "home_win": ("{casa}", "Resultado final"),
    "draw": ("Empate", "Resultado final"),
    "away_win": ("{fora}", "Resultado final"),
    "draw_with_goals": ("Empate com gols", "Resultado final"),
    "home_or_draw": ("{casa} ou empate", "Chance dupla"),
    "draw_or_away": ("{fora} ou empate", "Chance dupla"),
    "no_draw": ("{casa} ou {fora}", "Chance dupla"),
    "home_win_by_2": ("{casa} por 2 ou mais", "Margem de vitória"),
    "away_win_by_2": ("{fora} por 2 ou mais", "Margem de vitória"),
    "home_win_by_1": ("{casa} por 1 gol", "Margem de vitória"),
    "away_win_by_1": ("{fora} por 1 gol", "Margem de vitória"),
    "decided_by_1": ("Qualquer time por 1 gol", "Margem de vitória"),
    "home_not_lose_by_2": ("{casa} +1.5", "Handicap"),
    "away_not_lose_by_2": ("{fora} +1.5", "Handicap"),
    "home_scores": ("{casa} marca", "Gols do time"),
    "away_scores": ("{fora} marca", "Gols do time"),
    "home_clean_sheet": ("{fora} não marca", "Gols do time"),
    "away_clean_sheet": ("{casa} não marca", "Gols do time"),
    "home_over_1_5": ("{casa}: mais de 1.5", "Gols do time"),
    "away_over_1_5": ("{fora}: mais de 1.5", "Gols do time"),
    "home_over_2_5": ("{casa}: mais de 2.5", "Gols do time"),
    "away_over_2_5": ("{fora}: mais de 2.5", "Gols do time"),
    "home_under_1_5": ("{casa}: menos de 1.5", "Gols do time"),
    "away_under_1_5": ("{fora}: menos de 1.5", "Gols do time"),
    "ht_over_0_5": ("Mais de 0.5", "Gols no 1º tempo"),
    "ht_over_1_5": ("Mais de 1.5", "Gols no 1º tempo"),
    "ht_under_0_5": ("Menos de 0.5", "Gols no 1º tempo"),
    "ht_under_1_5": ("Menos de 1.5", "Gols no 1º tempo"),
    "ht_home_win": ("{casa}", "Resultado do 1º tempo"),
    "ht_draw": ("Empate", "Resultado do 1º tempo"),
    "ht_away_win": ("{fora}", "Resultado do 1º tempo"),
    "sh_over_0_5": ("Mais de 0.5", "Gols no 2º tempo"),
    "sh_over_1_5": ("Mais de 1.5", "Gols no 2º tempo"),
    "gol_nos_dois_tempos": ("Sim", "Gol nos dois tempos"),
}

# familia -> (o mercado, a palavra da contagem ao vivo: "5 de 6 escanteios").
FAMILIAS = {
    "cartoes": ("Cartões amarelos", "amarelos"),
    "escanteios": ("Escanteios", "escanteios"),
    "chutes_no_gol": ("Chutes no gol", "no gol"),
    "chutes": ("Chutes", "chutes"),
    "faltas": ("Faltas", "faltas"),
    "defesas": ("Defesas do goleiro", "defesas"),
}


def passo(chave):
    """
    {chave, linha, mercado} e, nos mercados de numero, o que a contagem ao
    vivo precisa: familia, de quem (total, casa ou fora), o alvo (o numero
    que decide: "mais de 5.5" bate no 6o, "menos de 3.5" cai no 4o), o
    sentido e a palavra da conta.
    """
    if chave in GOLS:
        linha, mercado = GOLS[chave]
        return {"chave": chave, "linha": linha, "mercado": mercado}
    extra = linha_extra(chave)
    if not extra:
        return {"chave": chave, "linha": chave, "mercado": ""}
    familia, quem, valor, mais = extra
    texto = f"{'Mais de' if mais else 'Menos de'} {valor:g}"
    time = {"casa": "{casa}", "fora": "{fora}"}.get(quem)
    mercado, conta = FAMILIAS[familia]
    if familia == "defesas":
        # Defesas sao de um goleiro: "Goleiro do Criciuma: mais de 2.5". O
        # total dos dois (so em bilhetes antigos) diz que e dos dois.
        linha = f"Goleiro do {time}: {texto.lower()}" if time else texto
        mercado = mercado if time else "Defesas dos dois goleiros"
    else:
        linha = f"{time}: {texto.lower()}" if time else texto
    return {"chave": chave, "linha": linha, "mercado": mercado, "familia": familia,
            "quem": quem, "alvo": int(valor) + 1, "mais": mais, "conta": conta}


def passos(chave):
    """Os passos de uma selecao: a chave composta "a+b" vira um passo por parte."""
    return [passo(parte) for parte in chave.split("+")]


def com_nomes(texto, casa, fora):
    """O passo com os nomes dos times no lugar de {casa} e {fora}."""
    return texto.replace("{casa}", casa).replace("{fora}", fora)
