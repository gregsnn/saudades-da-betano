"""
O relatorio final no terminal (e no log do GitHub).
"""

import logging
import os
from datetime import date

from fontes import fonte_football_data_org as api
from modelo import (
    revisao,
)
from nucleo import opcoes

log = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# O relatorio final
# --------------------------------------------------------------------------


def contar_o_que_aconteceu(resultado):
    """O resumo no terminal. E o unico lugar onde o projeto fala sozinho."""
    log.info("")
    log.info(
        f"{len(resultado['previsoes'])} jogos previstos para os próximos "
        f"{opcoes.DIAS_A_FRENTE} dias."
    )

    ignorados = resultado["ignorados"]
    if ignorados:
        verbo = "ficou" if len(ignorados) == 1 else "ficaram"
        log.info(
            f"  {len(ignorados)} {verbo} de fora: campeonato sem histórico "
            "coletado."
        )
    if resultado["conferidos"]:
        log.info(
            f"  {resultado['conferidos']} previsões antigas foram conferidas "
            "com o resultado real."
        )
    # O balanco da rodada: o que foi conferido e se ficou dentro do que o
    # modelo esperava. Vai para o log do .bat - da para ler sem abrir o
    # painel.
    if resultado["conferidos"] or resultado["mercados_conferidos"]:
        log.info(
            f"  Conferidos agora: {resultado['conferidos']} jogos, "
            f"{resultado['mercados_conferidos']} mercados."
        )
    linhas = revisao.balanco(
        resultado["revisao"], resultado["acerto_dos_mercados"], date.today()
    )
    if linhas:
        log.info("")
        log.info("Balanço da rodada (a aba Revisão tem o detalhe)")
        for linha in linhas:
            log.info(linha)
        log.info("")

    novo = resultado["recalibracao"]["novo"]
    if novo:
        log.info(
            "  Recalibrado (vale a partir da próxima execução): "
            + ", ".join(novo["mercados"])
        )
    if resultado["metricas"]:
        log.info("  Acerto acumulado (ganho: sobre chutar a taxa histórica)")
    for metrica in resultado["metricas"]:
        log.info(
            f"  {metrica['mercado']:<16} Brier {metrica['brier']:.3f} | "
            f"log loss {metrica['log_loss']:.3f} | "
            f"ganho {metrica['ganho']:+.1%} ({metrica['jogos']} jogos)"
        )
    log.info(f"  {len(resultado['previsoes'])} jogos previstos nesta execução.")
    log.info("")
    log.info(f"Dados do painel em: {opcoes.PASTA_DADOS.resolve()}")
    log.info(f"Requisições usadas nesta execução: {api.ritmo.total}")


def avisar_se_o_principal_e_o_github():
    """
    O pipeline principal roda no GitHub Actions. Rodado no PC, ele grava no
    banco local - que o baixar_do_github.bat substitui na busca seguinte. Nao
    e erro (serve para testar), mas precisa estar dito.
    """
    if os.getenv("GITHUB_ACTIONS"):
        return
    log.warning(
        "[AVISO] Rodando no PC. O pipeline principal roda no GitHub, e o "
        "banco e os dados daqui não vão para o painel na nuvem."
    )
    log.info("")
