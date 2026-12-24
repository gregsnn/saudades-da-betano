"""
Os bilhetes: simples e multiplas montadas com as chances do modelo, sem
dinheiro nenhum - um jogo de pontos que tambem testa as probabilidades.

Vem de dois lugares: os montados a mao pelo dono (a_mao.py, pela tela ou por
ferramentas/bilhete.py) e os que o pipeline monta sozinho todo dia
(modelo/bilhetes_automaticos/). Os dois ficam na tabela bilhetes do banco; os
a mao de ate 23/12/2026, em bilhetes/AAAA-MM-DD.json. Ler e gravar e
com casos/bilhetes.py; aqui so a conta.

Os pontos: cada bilhete leva um valor em pontos (1, se nao disser); o que
bate devolve valor / (chance combinada), o que nao bate, 0. Uma multipla
de 25% com 10 pontos devolve 40. Se as chances do modelo estiverem certas,
cada bilhete devolve em media o proprio valor - o retorno somado tende ao
total colocado. Bem acima disso, o modelo esta sendo pessimista; bem
abaixo, otimista. E a mesma pergunta da calibracao, feita do jeito que a
gente usaria os numeros.

Regras:
  * uma selecao por jogo em cada bilhete (duas do mesmo jogo andam juntas,
    e multiplicar as chances seria mentir);
  * selecao montada depois do inicio do jogo nao vale (fica "anulada", e
    o bilhete segue com as outras);
  * a conferencia e a do banco (tabela mercados, a mesma da aba
    Desempenho): enquanto o mercado nao tem resultado, a selecao espera.

Cada selecao que falha ganha um porque, pelo xG do jogo (quando a BSD
tem): se o xG concordava com a selecao, foi azar - o jogo deu razao ao
modelo e o placar nao; se discordava, foi leitura errada - o jogo foi
outro. Sem xG, so da para dizer se foi surpresa (chance alta) ou nao.
Somado por meses, e isso que separa a zebra do calculo errado.
"""

from modelo.bilhetes.arquivo import (  # noqa: F401
    arquivo_da_tela,
    completar_escudos,
    pronto_para_a_tela,
    sem_escudo,
)
from modelo.bilhetes.banca import (  # noqa: F401
    BANCA_INICIAL,
    FRACAO_POR_BILHETE,
    aplicar_banca,
)
from modelo.bilhetes.conferencia import (  # noqa: F401
    a_perguntar,
    conferir,
    por_que_falhou,
)
from modelo.bilhetes.cotacao import comparar as comparar_cotacao  # noqa: F401
from modelo.bilhetes.guardados import (  # noqa: F401
    FORMA_DO_NOME,
    MONTADOS_A_MAO,
    RENOMEADOS,
    com_nome_novo,
)
from modelo.bilhetes.niveis import (  # noqa: F401
    FORMAS,
    NIVEIS,
    nivel_de,
    tag_de,
)
from modelo.bilhetes.odd_final import marcar as marcar_odd_final  # noqa: F401
from modelo.bilhetes.placar import (  # noqa: F401
    MINIMO_PARA_JULGAR,
    calibracao_por_familia,
    familia_de,
    por_estrategia,
    por_fase,
    por_tag,
    resumo,
)
from modelo.bilhetes.selecoes import (  # noqa: F401
    FATORES,
    FRASES,
    SEPARADOR,
    chance_conjunta,
    fator_do_par,
    partes,
    selecao_de,
)
