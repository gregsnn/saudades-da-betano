"""
Os bilhetes do dia, montados sozinhos pelo pipeline.

Uma vez por dia, na primeira execucao depois das 6h de Brasilia (e mesmo
que o dia ja tenha bilhetes feitos a mao), saem:

  * UMA SIMPLES POR JOGO do dia (simples.py), nos quatro niveis da escada:
    quatro de cada cinco procuram um mercado so, com odd das casas; as
    outras juntam condicoes de estatisticas diferentes (gols, chutes,
    cartoes, faltas, escanteios...) ou, no jogo sem elas, so de gols, com a
    chance exata da tabela de placares;
  * as MULTIPLAS de cada nivel, ate a cota do selo (multiplas.py): barbada,
    equilibrada e zebra de selecoes soltas (primeiro so com mercados que tem
    odd das casas), e bingo (uma estrategia cada,
    em rodizio: favoritos, jogo travado, chuva de gols, dupla chance,
    contra a corrente, criar aposta, margem e handicap, gols de cada time,
    escanteios, roteiros, cartoes).

E, com os jogos rolando, os AO VIVO (ao_vivo.py, montar_ao_vivo_do_dia):
uma simples por jogo que passa pela janela, e os de varios jogos, ate
MAXIMO_AO_VIVO por dia. O que os tres usam junto (a faixa, as vagas de cada
jogo, os jogos do dia) mora em comum.py.

Os niveis sao a escada de nomes (bilhetes.NIVEIS): barbada 60%+,
equilibrada 40% a 60%, zebra 15% a 40%, bingo abaixo de 15%. A faixa de
cada gerador fica dentro do degrau do nome dele - um bilhete nunca sai com
o nome de um nivel e a chance de outro - e cada selo (forma e nivel) tem
uma cota no dia (comum.cota_do_selo): o que ainda nao tem os 30 do
veredito acelera, o que ja tem segue devagar.

VALOR pontos cada. Ficam no banco (tabela bilhetes_automaticos), com a
hora; a conferencia, a revisao e a banca sao as mesmas dos montados a mao
(modelo/bilhetes.py). Volume e o que faz a medida chegar: com dezenas de
bilhetes por dia, uma estrategia junta 30 conferencias em dias.

A escolha NAO olha a banca: a mistura e fixa. Um gerador que perseguisse a
banca fugiria das arriscadas (perder custa o dobro), e o aprendizado das
pontas acabaria.

Regras:
  * so jogos que comecam depois de 30 minutos da montagem, no dia; nas
    multiplas, confianca alta ou media primeiro (a baixa so completa o
    nivel que nao coube);
  * um jogo entra em ate MAXIMO_POR_JOGO bilhetes do dia, mas nunca com
    selecoes que se contradizem (um bilhete torcendo contra outro) nem com
    o mesmo mercado repetido (Usos);
  * entre as combinacoes que caem na faixa, a mais curta sem mercado
    repetido; depois, a com mais mercados que tem odd das casas, mais
    confianca alta e mais perto do alvo.

Ate 28/09/2026 era um arquivo so, de 1.150 linhas.
"""

import math

from modelo.bilhetes_automaticos.ao_vivo import (
    STATUS_RODANDO,
    montar_ao_vivo_do_dia,
    na_janela,
)
from modelo.bilhetes_automaticos.comum import (
    BRASILIA,
    HORA_DE_MONTAR,
    MAXIMO_POR_JOGO,
    Usos,
    _jogos_do_dia,
    _lambdas,
)
from modelo.bilhetes_automaticos.multiplas import montar_multiplas
from modelo.bilhetes_automaticos.simples import montar_simples

# O que o pipeline usa daqui (atualizar.py, atualizar_ao_vivo.py).
__all__ = ["BRASILIA", "HORA_DE_MONTAR", "STATUS_RODANDO", "montar",
           "montar_ao_vivo_do_dia", "na_janela", "resumo_para_o_log"]


def montar(previsoes, agora, vereditos=None, ja_no_dia=(), contagem=None):
    """
    Os bilhetes do dia de `agora` (Brasilia), sem gravar nada: as multiplas
    (a cota de cada nivel) e uma simples por jogo. `ja_no_dia`: as selecoes
    que o dia ja tem (os bilhetes feitos a mao), para nada contradizer nem
    repetir. `contagem`: selo -> bilhetes que ele ja tem (a cota do dia).
    """
    dia = agora.astimezone(BRASILIA).date()
    jogos = _jogos_do_dia(previsoes, dia, agora)
    todos = _jogos_do_dia(previsoes, dia, agora, confiancas=None)
    # As multiplas usam ate MAXIMO_POR_JOGO - 1 vagas de cada jogo: a ultima
    # fica para a simples dele.
    usos = Usos(maximo=MAXIMO_POR_JOGO - 1, lambdas=_lambdas(todos))
    for selecao in ja_no_dia:
        usos.marcar(selecao["fixture_id"], selecao["chave"])
    multiplas = montar_multiplas(jogos, todos, usos, dia, agora, vereditos, contagem)
    usos.maximo = MAXIMO_POR_JOGO
    return multiplas + montar_simples(todos, agora, usos, contagem)


def resumo_para_o_log(novos):
    linhas = []
    for b in novos:
        chance = b.get("chance") or math.prod(s["prob"] for s in b["selecoes"])
        linhas.append(f"  {b['nome']} ({b['tipo']}): {len(b['selecoes'])} seleções, "
                      f"{chance:.1%} ({1 / chance:.1f}x)")
    return "\n".join(linhas) or "  nenhum bilhete coube na faixa hoje"
