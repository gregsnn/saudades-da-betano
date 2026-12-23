"""
O titulo de cada bilhete: a historia que as selecoes contam.

O selo do card ja diz a forma e o nivel ("simples · zebra"); o titulo diz
o que o bilhete aposta que vai acontecer - "Chuva de gols", "Jogo travado",
"Germany confirma", "Virada no ar". Sai das proprias selecoes, entao vale
para qualquer bilhete, novo ou ja gravado, sem mexer no que se mede (o
placar por estrategia segue pelo nivel).

As multiplas bingo ja tem nome de historia (a estrategia delas: Favoritos,
Chuva de gols...), e os feitos a mao, o nome que quem montou deu.
"""

from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS

# Cada parte de uma selecao vira um tema. O lado forte (vence, marca 2+,
# nao sofre gol) e diferente do lado leve (nao perde); gols do jogo, mais ou
# menos; e os numeros do jogo (MERCADOS_DOS_EXTRAS).
_MAIS_GOLS = {"over_0_5", "over_1_5", "over_2_5", "over_3_5", "over_4_5", "btts",
              "home_scores", "away_scores", "gol_nos_dois_tempos", "sh_over_0_5",
              "sh_over_1_5", "draw_with_goals", "ht_over_0_5", "ht_over_1_5"}
_MENOS_GOLS = {"under_1_5", "under_2_5", "under_3_5", "under_4_5", "btts_nao",
               "home_under_1_5", "away_under_1_5", "ht_under_0_5", "ht_under_1_5"}
_CASA = {"home_win", "ht_home_win",
         "home_over_1_5", "home_over_2_5", "home_clean_sheet"}
_FORA = {"away_win", "ht_away_win",
         "away_over_1_5", "away_over_2_5", "away_clean_sheet"}
_CASA_LEVE = {"home_or_draw", "home_not_lose_by_2", "home_win_by_1"}
_FORA_LEVE = {"draw_or_away", "away_not_lose_by_2", "away_win_by_1"}
_ATROPELO = {"home_win_by_2", "away_win_by_2"}
_APERTADO = {"draw", "decided_by_1", "no_draw", "total_2_or_3"}

# (temas presentes) -> titulo, do mais especifico para o mais geral: o de
# um jogo so (com o nome do time) e o de varios (no plural).
_COMBINADOS = [
    ({"casa", "mais_gols"}, "{casa} atropela", "Mandantes atropelam"),
    ({"fora", "mais_gols"}, "{fora} atropela", "Visitantes atropelam"),
    ({"casa", "menos_gols"}, "{casa} no controle", "Mandantes no controle"),
    ({"fora", "menos_gols"}, "{fora} no controle", "Visitantes no controle"),
    ({"casa_leve", "menos_gols"}, "{casa} segura", "Mandantes seguram"),
    ({"fora_leve", "menos_gols"}, "{fora} segura", "Visitantes seguram"),
    ({"casa_leve", "mais_gols"}, "{casa} não perde", "Mandantes não perdem"),
    ({"fora_leve", "mais_gols"}, "{fora} não perde", "Visitantes não perdem"),
    ({"menos_gols", "cartoes"}, "Jogo truncado", "Jogos truncados"),
    ({"mais_gols", "escanteios"}, "Jogo aberto", "Jogos abertos"),
    ({"mais_gols", "menos_gols"}, "Placar comportado", "Placares comportados"),
]
_SOZINHOS = [
    ("atropelo", "Atropelo", "Atropelos"),
    ("casa", "{casa} confirma", "Mandantes confirmam"),
    ("fora", "{fora} confirma", "Visitantes confirmam"),
    ("casa_leve", "{casa} não perde", "Mandantes não perdem"),
    ("fora_leve", "{fora} não perde", "Visitantes não perdem"),
    ("apertado", "Jogo apertado", "Jogos apertados"),
    ("mais_gols", "Chuva de gols", "Chuva de gols"),
    ("menos_gols", "Jogo travado", "Jogos travados"),
    ("cartoes", "Jogo pegado", "Jogos pegados"),
    ("sem_cartoes", "Jogo limpo", "Jogos limpos"),
    ("escanteios", "Pressão pelas pontas", "Pressão pelas pontas"),
    ("chutes", "Goleiro vai trabalhar", "Goleiros vão trabalhar"),
    ("faltas", "Jogo truncado", "Jogos truncados"),
    ("esfria", "Jogo esfria", "Jogos esfriam"),
]


def _tema(parte):
    for grupo, tema in ((_MAIS_GOLS, "mais_gols"), (_MENOS_GOLS, "menos_gols"),
                        (_ATROPELO, "atropelo"), (_CASA, "casa"), (_FORA, "fora"),
                        (_CASA_LEVE, "casa_leve"), (_FORA_LEVE, "fora_leve"),
                        (_APERTADO, "apertado")):
        if parte in grupo:
            return tema
    extra = MERCADOS_DOS_EXTRAS.get(parte)
    if extra:
        familia, _, _, mais = extra
        if familia == "cartoes":
            return "cartoes" if mais else "sem_cartoes"
        if not mais:
            return "esfria"
        return {"escanteios": "escanteios", "faltas": "faltas"}.get(familia, "chutes")
    return None


def _times(selecao):
    casa, _, fora = (selecao.get("jogo") or "").partition(" x ")
    return casa or "Mandante", fora or "Visitante"


def _pre_jogo(bilhete):
    temas = []
    for s in bilhete["selecoes"]:
        temas += [t for t in map(_tema, s["chave"].split("+")) if t]
    presentes = set(temas)
    um_jogo = len({s["fixture_id"] for s in bilhete["selecoes"]}) == 1
    casa, fora = _times(bilhete["selecoes"][0])
    # Varios jogos com lados diferentes favorecidos: a historia e dos
    # favoritos, de casa ou fora.
    lados = (presentes & {"casa", "casa_leve"}, presentes & {"fora", "fora_leve"})
    if not um_jogo and all(lados):
        return "Favoritos confirmam"
    for precisa, de_um, de_varios in _COMBINADOS:
        if precisa <= presentes:
            return de_um.format(casa=casa, fora=fora) if um_jogo else de_varios
    if temas:
        # O tema que mais aparece; no empate, o da ordem de _SOZINHOS.
        ordem = [t for t, _, _ in _SOZINHOS]
        tema = max(presentes, key=lambda t: (temas.count(t), -ordem.index(t)))
        _, de_um, de_varios = _SOZINHOS[ordem.index(tema)]
        return de_um.format(casa=casa, fora=fora) if um_jogo else de_varios
    return None


def _ao_vivo(selecao):
    """O titulo de um ao vivo: o mercado lido com o placar e o momento."""
    chave = selecao["chave"]
    placar = (selecao.get("ao_vivo") or {}).get("placar") or [0, 0]
    casa, fora = _times(selecao)
    na_frente = ("casa" if placar[0] > placar[1]
                 else "fora" if placar[1] > placar[0] else None)
    if chave == "ht_over_0_5" or chave == "ht_over_1_5":
        return "Gol antes do intervalo"
    if chave == "ht_under_0_5":
        return "Zero até o intervalo"
    if chave in ("ht_home_win", "ht_away_win"):
        return f"{casa if chave == 'ht_home_win' else fora} vence o 1º tempo"
    lado = ("casa" if chave in {"home_win", "home_or_draw", "home_win_by_2"}
            else "fora" if chave in {"away_win", "draw_or_away", "away_win_by_2"}
            else None)
    if lado:
        time = casa if lado == "casa" else fora
        if na_frente is None:
            return f"{time} decide"
        if na_frente == lado:
            return f"{time} segura a vitória"
        vence = chave in ("home_win", "away_win", "home_win_by_2", "away_win_by_2")
        return "Virada no ar" if vence else f"{time} busca o empate"
    if chave == "draw":
        return "Termina empatado" if na_frente is None else "Empate no ar"
    tema = _tema(chave)
    return {
        "mais_gols": "Ainda tem gol",
        "menos_gols": "Fecha a porta",
        "cartoes": "Vai sair cartão",
        "sem_cartoes": "Jogo esfria",
        "escanteios": "Pressão até o fim",
        "chutes": "Goleiro vai trabalhar",
        "faltas": "Jogo truncado",
        "esfria": "Jogo esfria",
    }.get(tema)


def titulo(bilhete):
    """O titulo do card: a historia do bilhete, ou o nome que ele ja tem."""
    if bilhete.get("tipo") == "arriscada" or bilhete.get("origem") == "manual" \
            or not bilhete.get("selecoes"):
        return bilhete.get("estrategia") or bilhete.get("nome")
    if bilhete.get("tipo") == "ao_vivo" and len(bilhete["selecoes"]) == 1:
        historia = _ao_vivo(bilhete["selecoes"][0])
    else:
        historia = _pre_jogo(bilhete)
    return historia or bilhete.get("estrategia") or bilhete.get("nome")
