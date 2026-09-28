"""
Os bilhetes do dia, montados sozinhos pelo pipeline.

Uma vez por dia, na primeira execucao depois das 6h de Brasilia (e mesmo
que o dia ja tenha bilhetes feitos a mao), saem:

  * UMA SIMPLES POR JOGO do dia (simples.py) - um jogo so, com condicoes
    de estatisticas diferentes (gols, chutes, cartoes, faltas,
    escanteios...), nos quatro niveis da escada; jogo sem essas
    estatisticas ganha uma simples so de gols, com a chance exata da tabela
    de placares;
  * MULTIPLAS_POR_NIVEL MULTIPLAS de cada nivel (multiplas.py): barbada,
    equilibrada e zebra de selecoes soltas, e bingo (uma estrategia cada,
    em rodizio: favoritos, jogo travado, chuva de gols, dupla chance,
    contra a corrente, criar aposta, margem e handicap, gols de cada time,
    escanteios, roteiros, cartoes).

E, com os jogos rolando, os AO VIVO (ao_vivo.py, montar_ao_vivo_se_der):
uma simples por jogo que passa pela janela, e os de varios jogos, ate
MAXIMO_AO_VIVO por dia. O que os tres usam junto (a faixa, as vagas de cada
jogo, os jogos do dia) mora em comum.py.

Os niveis sao a escada de nomes (bilhetes.NIVEIS): barbada 60%+,
equilibrada 40% a 60%, zebra 15% a 40%, bingo abaixo de 15%. A faixa de
cada gerador fica dentro do degrau do nome dele - um bilhete nunca sai com
o nome de um nivel e a chance de outro - e cada selo (forma e nivel) mira
MINIMO_POR_SELO bilhetes no dia, para todos chegarem juntos aos 30 do
veredito.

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
  * entre as combinacoes que caem na faixa, a com mais mercados diferentes,
    mais confianca alta e mais perto do alvo.

Ate 28/09/2026 era um arquivo so, de 1.150 linhas.
"""

import json
import math

from modelo import bilhetes
from modelo.bilhetes_automaticos.ao_vivo import RODANDO, montar_ao_vivo_se_der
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
__all__ = ["BRASILIA", "RODANDO", "montar", "montar_ao_vivo_se_der",
           "montar_se_for_a_hora", "resumo_para_o_log"]


def montar(previsoes, agora, vereditos=None, ja_no_dia=()):
    """
    Os bilhetes do dia de `agora` (Brasilia), sem gravar nada: as multiplas
    (MULTIPLAS_POR_NIVEL de cada nivel) e uma simples por jogo. `ja_no_dia`:
    as selecoes que o dia ja tem (os bilhetes feitos a mao), para nada
    contradizer nem repetir.
    """
    dia = agora.astimezone(BRASILIA).date()
    jogos = _jogos_do_dia(previsoes, dia, agora)
    todos = _jogos_do_dia(previsoes, dia, agora, confiancas=None)
    # As multiplas usam ate MAXIMO_POR_JOGO - 1 vagas de cada jogo: a ultima
    # fica para a simples dele.
    usos = Usos(maximo=MAXIMO_POR_JOGO - 1, lambdas=_lambdas(todos))
    for selecao in ja_no_dia:
        usos.marcar(selecao["fixture_id"], selecao["chave"])
    multiplas = montar_multiplas(jogos, todos, usos, dia, agora, vereditos)
    usos.maximo = MAXIMO_POR_JOGO
    return multiplas + montar_simples(todos, agora, usos)


def montar_se_for_a_hora(previsoes, db_path, agora, pasta=bilhetes.PASTA):
    """
    Monta e grava os bilhetes do dia, se ja passou das 6h e o dia ainda nao
    tem os automaticos (os ao vivo e os feitos a mao nao contam). Devolve os
    montados.
    """
    local = agora.astimezone(BRASILIA)
    dia = local.date().isoformat()
    if local.hour < HORA_DE_MONTAR:
        return []
    do_dia = bilhetes.ler_do_banco(db_path, dia)
    if any(b.get("tipo") != "ao_vivo" for b in do_dia):
        return []
    arquivo = pasta / f"{dia}.json"
    feitos_a_mao = (json.loads(arquivo.read_text(encoding="utf-8"))
                    if arquivo.exists() else [])
    ja_no_dia = [s for b in feitos_a_mao + do_dia for s in b["selecoes"]]
    # O que os bilhetes ja ensinaram ordena o rodizio das arriscadas.
    feitos = bilhetes.conferir(bilhetes.ler(pasta) + bilhetes.ler_do_banco(db_path),
                               db_path)
    vereditos = {e["estrategia"]: e["veredito"]
                 for e in bilhetes.por_estrategia(feitos)}
    novos = montar(previsoes, agora, vereditos, ja_no_dia)
    bilhetes.gravar_no_banco(db_path, dia, novos, acrescentar=True)
    return novos


def resumo_para_o_log(novos):
    linhas = []
    for b in novos:
        chance = b.get("chance") or math.prod(s["prob"] for s in b["selecoes"])
        linhas.append(f"  {b['nome']} ({b['tipo']}): {len(b['selecoes'])} seleções, "
                      f"{chance:.1%} ({1 / chance:.1f}x)")
    return "\n".join(linhas) or "  nenhum bilhete coube na faixa hoje"
