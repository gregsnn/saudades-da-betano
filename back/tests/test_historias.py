"""Os titulos dos bilhetes: a historia que as selecoes contam."""

from modelo import historias


def _simples(*chaves, jogo="Germany x Greece", tipo="simples", **extra):
    return {"tipo": tipo, "estrategia": "Simples equilibrada",
            "selecoes": [{"fixture_id": 1, "jogo": jogo, "chave": "+".join(chaves),
                          **extra}]}


def test_pre_jogo_conta_a_historia_das_selecoes():
    assert historias.titulo(_simples("over_1_5", "under_3_5")) == "Placar comportado"
    assert historias.titulo(_simples("over_2_5", "btts")) == "Chuva de gols"
    assert historias.titulo(_simples("home_win", "over_2_5")) == "Germany atropela"
    assert historias.titulo(_simples("draw_or_away")) == "Greece não perde"
    truncado = _simples("under_2_5", "cartoes_over_4_5")
    assert historias.titulo(truncado) == "Jogo truncado"


def test_multipla_no_plural_e_bingo_mantem_a_estrategia():
    multipla = {"tipo": "segura", "selecoes": [
        {"fixture_id": 1, "jogo": "A x B", "chave": "home_or_draw"},
        {"fixture_id": 2, "jogo": "C x D", "chave": "under_3_5"}]}
    assert historias.titulo(multipla) == "Mandantes seguram"
    bingo = {"tipo": "arriscada", "estrategia": "Favoritos europeus", "selecoes": []}
    assert historias.titulo(bingo) == "Favoritos europeus"


def test_ao_vivo_de_varios_jogos_conta_a_historia_do_conjunto():
    varios = {"tipo": "ao_vivo", "selecoes": [
        {"fixture_id": 1, "jogo": "A x B", "chave": "over_2_5", "ao_vivo": {}},
        {"fixture_id": 2, "jogo": "C x D", "chave": "btts", "ao_vivo": {}}]}
    assert historias.titulo(varios) == "Chuva de gols"


def test_ao_vivo_le_o_mercado_com_o_placar():
    def vivo(chave, placar):
        return _simples(chave, tipo="ao_vivo", ao_vivo={"placar": placar})
    assert historias.titulo(vivo("home_win", [0, 1])) == "Virada no ar"
    assert historias.titulo(vivo("home_or_draw", [0, 1])) == "Germany busca o empate"
    assert historias.titulo(vivo("home_win", [1, 0])) == "Germany segura a vitória"
    assert historias.titulo(vivo("ht_over_0_5", [0, 0])) == "Gol antes do intervalo"
