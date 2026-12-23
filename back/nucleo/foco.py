"""
As competicoes que o painel mostra: as grandes ligas e copas (decisao do dono
em 23/12/2026). So os jogos delas viram previsao e bilhete.

As outras ligas que se coletam (Championship, Turquia, Argentina...) sao de
apoio: os resultados delas dizem a forca de quem joga as copas, e nada mais.
O nome tem que ser exatamente o da competicao na fonte dela.
"""

EM_FOCO = frozenset({
    # Ligas (football-data.org)
    "Premier League",
    "Primera Division",
    "Serie A",
    "Bundesliga",
    "Ligue 1",
    "Primeira Liga",
    "Eredivisie",
    "Campeonato Brasileiro Série A",
    # Copas continentais (as duas primeiras, da football-data.org)
    "UEFA Champions League",
    "Copa Libertadores",
    "Europa League",
    "Conference League",
    "Copa Sul-Americana",
    # Copas nacionais
    "Copa do Brasil",
    "Copa da Inglaterra",
    "Copa da Liga Inglesa",
    "Copa do Rei",
    "Copa da Itália",
    "Copa da Alemanha",
    "Copa da França",
    # Selecoes (as duas primeiras, da football-data.org)
    "FIFA World Cup",
    "European Championship",
    "Copa América",
    "Liga das Nações UEFA",
    "Eliminatórias Europeias da Copa",
    "Eliminatórias Sul-Americanas da Copa",
})


def em_foco(competicao):
    return competicao in EM_FOCO
