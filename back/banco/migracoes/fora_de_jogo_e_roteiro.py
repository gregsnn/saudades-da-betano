"""Passos 6 e 7: jogos cancelados, adiados ou suspensos, e o roteiro da selecao."""


# Os jogos cancelados, adiados ou suspensos (30/09/2026): a coleta deixava
# de fora, a previsao ficava sem placar para sempre e o bilhete, "em jogo".
# Uma linha por jogo, da primeira vez que foi visto assim: bilhete montado
# antes disso tem a selecao anulada (modelo/bilhetes/conferencia.py); o
# montado depois, com o jogo remarcado, vale.
FORA_DE_JOGO = """
CREATE TABLE jogos_fora_de_jogo (
    fixture_id INTEGER PRIMARY KEY,
    status     TEXT NOT NULL,
    inicio     TEXT,
    visto_em   TEXT NOT NULL
) WITHOUT ROWID;
"""


# O nome do roteiro da selecao (Massacre, Jogo pegado...), que as multiplas
# poem desde antes das tabelas: o passo 4 nao viu nenhum no banco de
# 30/09/2026, e em 01/10/2026 o primeiro roteiro do dia barrou a gravacao de
# todos os bilhetes (os do dia e os ao vivo).
ROTEIRO = """
ALTER TABLE bilhete_selecoes ADD COLUMN roteiro TEXT;
"""
