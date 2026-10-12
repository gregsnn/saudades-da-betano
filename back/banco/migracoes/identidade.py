"""Passo 8: o mesmo jogo em varias fontes, e de onde veio cada placar."""

# Uma linha por jogo VISTO por uma fonte (a previsao, o resultado, o jogo do
# Flashscore); as linhas de jogos que sao o mesmo dividem o jogo_id. O placar
# fica aqui, por fonte, para o dia em que uma fonte some da lista e outra
# ainda tem o jogo - e para as fontes discordarem a vista de todos.
# placar_de: quem deu o placar quando nao e a fonte do id (o calendario K
# traz o placar do FotMob com id de planilha). id_na_fonte e texto porque o
# id do Flashscore e texto. A coluna nova de previsoes diz de onde veio o
# placar conferido; as conferidas antes deste passo ficam sem ela (nao se
# sabe, e inventar seria pior).
JOGOS_EM_VARIAS_FONTES = """
CREATE TABLE jogos_fontes (
    fonte        TEXT NOT NULL,
    id_na_fonte  TEXT NOT NULL,
    jogo_id      INTEGER NOT NULL,
    liga         TEXT NOT NULL,
    casa         TEXT NOT NULL,
    fora         TEXT NOT NULL,
    data_jogo    TEXT NOT NULL,
    gols_casa    INTEGER,
    gols_fora    INTEGER,
    gols_casa_ht INTEGER,
    gols_fora_ht INTEGER,
    placar_de    TEXT,
    mudou_em     TEXT NOT NULL,
    PRIMARY KEY (fonte, id_na_fonte)
) WITHOUT ROWID;
CREATE INDEX jogos_fontes_por_jogo ON jogos_fontes (jogo_id);
CREATE INDEX jogos_fontes_por_data ON jogos_fontes (substr(data_jogo, 1, 19));

ALTER TABLE previsoes ADD COLUMN fonte_do_placar TEXT;
"""
