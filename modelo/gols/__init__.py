"""
O modelo de gols por partes. modelo/modelo_de_gols.py junta tudo e segue
sendo a porta de entrada (`from modelo import modelo_de_gols as previsao`);
aqui mora cada parte, num arquivo proprio.

    probabilidades  gols esperados -> matriz de placares -> mercados
    tempos          primeiro e segundo tempo
    combinadas      duas coisas ao mesmo tempo
    incerteza       a faixa de cada chance
    entradas        os mercados de cada jogo numa lista
    conferencia     como conferir cada mercado com o placar
    calibracao      o encolhimento de cada mercado
    arbitros        a ficha dos arbitros
    nomes           o nome dos campeonatos
"""
