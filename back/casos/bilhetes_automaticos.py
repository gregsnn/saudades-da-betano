"""
Os bilhetes que o pipeline monta sozinho: le o que o dia ja tem (banco e
bilhetes/), monta (modelo/bilhetes_automaticos) e grava no banco.
"""

from collections import Counter
from collections.abc import Callable
from datetime import datetime
from typing import Any

import banco
from banco.conexao import Caminho, Dado
from casos import bilhetes
from modelo import bilhetes_automaticos as automaticos
from modelo.bilhetes import por_estrategia, tag_de


def montar_se_for_a_hora(previsoes: list[Dado], db_path: Caminho, agora: datetime,
                         pasta: Caminho = bilhetes.PASTA) -> list[Dado]:
    """
    Monta e grava os bilhetes do dia, se ja passou das 6h e o dia ainda nao
    tem os automaticos (os ao vivo e os feitos a mao nao contam). Devolve os
    montados.
    """
    local = agora.astimezone(automaticos.BRASILIA)
    dia = local.date().isoformat()
    if local.hour < automaticos.HORA_DE_MONTAR:
        return []
    do_dia = bilhetes.ler_do_banco(db_path, dia)
    if any(b.get("tipo") != "ao_vivo" for b in do_dia):
        return []
    feitos_a_mao = bilhetes.feitos_a_mao_no_dia(dia, pasta)
    ja_no_dia = [s for b in feitos_a_mao + do_dia for s in b["selecoes"]]
    # O que os bilhetes ja ensinaram ordena o rodizio das arriscadas.
    feitos = bilhetes.conferir(bilhetes.ler(pasta) + bilhetes.ler_do_banco(db_path),
                               db_path, agora)
    vereditos = {e["estrategia"]: e["veredito"] for e in por_estrategia(feitos)}
    # Quantos cada selo ja tem (os conferidos e os que aguardam): a cota do
    # dia (bilhetes_automaticos.comum.cota_do_selo).
    contagem = Counter(tag_de(b) for b in feitos if b["situacao"] != "anulado")
    novos = automaticos.montar(previsoes, agora, vereditos, ja_no_dia, contagem)
    bilhetes.gravar_no_banco(db_path, dia, novos, acrescentar=True)
    return novos


def montar_ao_vivo_se_der(partidas: list[Dado], db_path: Caminho, agora: datetime,
                          pasta: Caminho = bilhetes.PASTA,
                          detalhar: Callable[..., Any] | None = None) -> list[Dado]:
    """
    Monta e grava os ao vivo dos jogos rolando
    (modelo.bilhetes_automaticos.montar_ao_vivo_do_dia). Devolve os montados.
    """
    dia = agora.astimezone(automaticos.BRASILIA).date().isoformat()
    do_dia = (bilhetes.ler_do_banco(db_path, dia)
              + bilhetes.feitos_a_mao_no_dia(dia, pasta))
    janela = automaticos.na_janela(partidas)
    previstos = banco.previsoes_dos_jogos(db_path, [p["id"] for p in janela])
    medias = {
        liga: banco.media_de_gols_da_liga(db_path, liga)
        for liga in {v["liga"] for v in previstos.values()}
    }
    novos = automaticos.montar_ao_vivo_do_dia(do_dia, janela, previstos, medias, agora,
                                              detalhar)
    if novos:
        bilhetes.gravar_no_banco(db_path, dia, novos, acrescentar=True)
    return novos
