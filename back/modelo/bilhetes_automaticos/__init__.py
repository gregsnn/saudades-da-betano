"""
Os bilhetes do dia, montados sozinhos pelo pipeline.

Na primeira execucao depois das 6h de Brasilia saem os de AMANHA, um dia antes
dos jogos, como o dono aposta (23/12/2026; ate ali saiam na manha do proprio
dia). Uma vez por dia, mesmo que ele ja tenha bilhetes feitos a mao:

  * UMA SIMPLES POR JOGO do dia (simples.py): um mercado so, nos quatro
    niveis da escada;
  * as MULTIPLAS de cada nivel, ate a cota do selo (multiplas.py): barbada,
    equilibrada e zebra (primeiro so com mercados que tem odd das casas), e
    bingo (uma estrategia cada, em rodizio).

So os quatro mercados do app (modelo/mercados_do_app.py), decisao do dono em
23/12/2026: total de gols e vitoria, no jogo e no 1o tempo.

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
)
from modelo.bilhetes_automaticos.multiplas import montar_multiplas
from modelo.bilhetes_automaticos.simples import montar_simples

# O que o pipeline usa daqui (atualizar.py, atualizar_ao_vivo.py).
__all__ = ["BRASILIA", "HORA_DE_MONTAR", "STATUS_RODANDO", "montar",
           "montar_ao_vivo_do_dia", "na_janela", "resumo_para_o_log", "tem_jogo"]


def tem_jogo(previsoes, dia, agora):
    """Se o dia tem jogo que ainda da para por num bilhete."""
    return bool(_jogos_do_dia(previsoes, dia, agora, confiancas=None))


def montar(previsoes, agora, vereditos=None, ja_no_dia=(), contagem=None, dia=None):
    """
    Os bilhetes de `dia` (sem ele, o de `agora`), sem gravar nada: as multiplas
    (a cota de cada nivel) e uma simples por jogo. `ja_no_dia`: as selecoes
    que o dia ja tem (os bilhetes feitos a mao), para nada contradizer nem
    repetir. `contagem`: selo -> bilhetes que ele ja tem (a cota do dia).
    """
    dia = dia or agora.astimezone(BRASILIA).date()
    jogos = _jogos_do_dia(previsoes, dia, agora)
    todos = _jogos_do_dia(previsoes, dia, agora, confiancas=None)
    # As multiplas usam ate MAXIMO_POR_JOGO - 1 vagas de cada jogo: a ultima
    # fica para a simples dele.
    usos = Usos(maximo=MAXIMO_POR_JOGO - 1)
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
    return "\n".join(linhas) or "  nenhum bilhete coube na faixa"
