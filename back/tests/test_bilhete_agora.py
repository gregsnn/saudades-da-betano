"""
Em que pe cada bilhete esta (modelo/bilhetes/agora.py). Os casos vieram dos
testes da tela (painel/src/util/bilhetes.test.ts).
"""

from datetime import UTC, datetime

from modelo.bilhetes.agora import agora_do_bilhete, id_do_bilhete, selo

AGORA = datetime(2026, 9, 28, 15, 0, tzinfo=UTC)


def _bilhete(**mudar):
    bilhete = {
        "nome": "B", "dia": "2026-09-28", "criado_em": "2026-09-28T09:00:00Z",
        "valor": 10, "chance": 0.5, "situacao": "aguardando", "tipo": "simples",
        "origem": "automatico",
        "selecoes": [{"fixture_id": 1, "chave": "over_2_5", "prob": 0.5,
                      "situacao": "aguardando", "inicio": "2099-01-01T12:00:00Z"}],
    }
    bilhete.update(mudar)
    return bilhete


def _resultado(bilhete, jogos=None):
    return agora_do_bilhete(bilhete, jogos or {}, AGORA)["resultado"]


def test_nivel_pela_escada_e_forma_pelo_tipo():
    niveis = [selo(_bilhete(chance=c))["nivel"] for c in (0.7, 0.5, 0.2, 0.1, None)]
    assert niveis == ["barbada", "equilibrada", "zebra", "bingo", "bingo"]
    assert selo(_bilhete(tipo="arriscada"))["forma"] == "múltipla"
    assert selo(_bilhete(tipo="ao_vivo"))["forma"] == "ao vivo"


def test_resultado_oficial_e_anulado_nem_verde_nem_vermelho():
    assert _resultado(_bilhete(situacao="bateu")) == "bateu"
    # Ate 30/09/2026 o anulado contava como bateu e o card ficava verde.
    assert _resultado(_bilhete(situacao="anulado")) == "anulado"
    assert _resultado(_bilhete(situacao="nao_bateu")) == "caiu"
    assert _resultado(_bilhete()) == "esperando"


def test_sem_o_jogo_no_ao_vivo_vale_o_horario_marcado():
    [s] = _bilhete()["selecoes"]
    comecou = _bilhete(selecoes=[{**s, "inicio": "2026-09-28T14:00:00Z"}])
    assert agora_do_bilhete(comecou, {}, AGORA)["fase"] == "rolando"


def test_o_ao_vivo_decide_antes_da_conferencia_oficial():
    jogo = {"id": 1, "fase": "2t", "placar": [2, 1]}
    agora = agora_do_bilhete(_bilhete(), {1: jogo}, AGORA)
    assert agora == {"resultado": "bateu", "fase": "decidido", "provisorio": "bateu",
                     "decidido_em": "2099-01-01T12:00:00Z",
                     "colocado": 0.0, "voltou": 0.0}
    menos = _bilhete(selecoes=[{**_bilhete()["selecoes"][0], "chave": "under_2_5"}])
    assert _resultado(menos, {1: jogo}) == "caiu"
    rolando = {1: {"id": 1, "fase": "2t", "placar": [1, 0]}}
    assert _resultado(_bilhete(), rolando) == "rolando"


def test_o_id_e_estavel_e_muda_com_o_bilhete():
    assert id_do_bilhete(_bilhete()) == id_do_bilhete(_bilhete())
    assert id_do_bilhete(_bilhete()) != id_do_bilhete(_bilhete(nome="Outro"))


def test_jogo_adiado_no_ao_vivo_ja_anula_a_selecao():
    adiado = {1: {"id": 1, "fase": "adiado"}}
    estado = agora_do_bilhete(_bilhete(), adiado, AGORA)
    assert estado["resultado"] == "anulado"
    assert estado["provisorio"] == "anulado"
    assert estado["fase"] == "decidido"


def test_multipla_com_um_jogo_adiado_segue_com_os_outros():
    [s] = _bilhete()["selecoes"]
    multipla = _bilhete(selecoes=[s, {**s, "fixture_id": 2}])
    jogos = {1: {"id": 1, "fase": "adiado"}, 2: {"id": 2, "fase": "antes"}}
    assert agora_do_bilhete(multipla, jogos, AGORA)["resultado"] == "esperando"


def test_o_ao_vivo_manda_o_estado_dos_conferidos_de_ontem_e_hoje():
    # 01/10/2026: so os que aguardavam iam, e a tela com o bilhetes.json de
    # antes (ate 5 min) via o recem-conferido voltar a "em jogo".
    from casos.ao_vivo import para_a_tela
    bateu = _bilhete(id="b", situacao="bateu")
    aberto = _bilhete(id="a")
    velho = _bilhete(id="v", dia="2026-09-20", situacao="nao_bateu")
    estados = para_a_tela({"jogos": []}, [bateu, aberto, velho], AGORA)["bilhetes"]
    assert set(estados) == {"b", "a"}
    assert estados["b"]["resultado"] == "bateu"


def test_a_banca_do_bilhete_vem_pronta_para_a_tela_somar():
    """So bateu e caiu contam; o que voltou e a aposta dividida pela chance."""
    def banca(**mudar):
        estado = agora_do_bilhete(_bilhete(aposta=2.0, **mudar), {}, AGORA)
        return estado["colocado"], estado["voltou"]

    assert banca(situacao="bateu", chance=0.5) == (2.0, 4.0)
    assert banca(situacao="nao_bateu") == (2.0, 0.0)
    assert banca(situacao="anulado") == (0.0, 0.0)      # a aposta volta, fora da banca
    assert banca(situacao="aguardando") == (0.0, 0.0)
    assert banca(situacao="bateu", chance=None) == (2.0, 0.0)
    estado = agora_do_bilhete(_bilhete(), {}, AGORA)    # sem aposta: zero, nao erro
    assert (estado["colocado"], estado["voltou"]) == (0.0, 0.0)


def test_o_arquivo_da_tela_sai_com_a_banca_de_cada_bilhete():
    """12/10/2026: o estado era calculado antes da aposta e saia tudo zerado."""
    from modelo.bilhetes.arquivo import arquivo_da_tela

    bateu = _bilhete(situacao="bateu", chance=0.5, pontos=20.0, falharam=0,
                     criado_em="2026-09-28T09:00:00Z")
    caiu = _bilhete(situacao="nao_bateu", pontos=0.0, falharam=1,
                    criado_em="2026-09-28T09:01:00Z")
    arquivo = arquivo_da_tela([bateu, caiu], [], AGORA)

    por_resultado = {b["estado"]["resultado"]: b["estado"]
                     for b in arquivo["bilhetes"]}
    assert por_resultado["bateu"]["colocado"] > 0
    assert por_resultado["bateu"]["voltou"] == por_resultado["bateu"]["colocado"] / 0.5
    assert por_resultado["caiu"]["colocado"] > 0
    assert por_resultado["caiu"]["voltou"] == 0.0
