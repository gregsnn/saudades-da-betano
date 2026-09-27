"""O leitor do feed do Flashscore e o par de cada jogo, sem rede."""

from fontes import fonte_flashscore as flashscore

# O formato do feed de numeros de um jogo (df_st_1_<id>), resumido.
FEED = (
    "SE÷Match¬~SG÷Ball possession¬SH÷59%¬SI÷41%¬~SG÷Corner kicks¬SH÷12¬SI÷4¬~"
    "SG÷Yellow cards¬SH÷2¬SI÷3¬~SE÷1st Half¬~SG÷Corner kicks¬SH÷7¬SI÷2¬~"
    "SE÷2nd Half¬~SG÷Corner kicks¬SH÷5¬SI÷2¬~"
)


def test_numeros_do_jogo_com_cada_tempo(monkeypatch):
    monkeypatch.setattr(flashscore, "_buscar", lambda _caminho: FEED)
    numeros = flashscore.numeros_do_jogo("46iV3Arg")
    assert numeros["escanteios"] == [12, 4]
    assert numeros["posse"] == [59, 41]
    assert numeros["amarelos"] == [2, 3]
    assert numeros["por_tempo"]["1t"]["escanteios"] == [7, 2]
    assert numeros["por_tempo"]["2t"]["escanteios"] == [5, 2]


def test_par_pelo_placar_horario_e_nome_abreviado():
    jogos = [
        {"id": "a", "inicio": "2026-09-27T18:00:00+00:00", "casa": "Central Esp.",
         "fora": "Liverpool M.", "gols": [1, 2]},
        {"id": "b", "inicio": "2026-09-27T18:00:00+00:00", "casa": "Penarol",
         "fora": "Boston River", "gols": [1, 2]},
    ]
    par = flashscore.par_do_jogo(jogos, "2026-09-27T18:00:00Z", "Central Español",
                                 "Liverpool FC", [1, 2])
    assert par["id"] == "a"
    # Outro placar, ou outro dia: sem par.
    assert flashscore.par_do_jogo(jogos, "2026-09-27T18:00:00Z", "Central Español",
                                  "Liverpool FC", [0, 0]) is None
    assert flashscore.par_do_jogo(jogos, "2026-09-20T18:00:00Z", "Central Español",
                                  "Liverpool FC", [1, 2]) is None
