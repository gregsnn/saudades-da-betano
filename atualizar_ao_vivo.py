"""
O pipeline leve do ao vivo: so os bilhetes ao vivo do dia.

    python atualizar_ao_vivo.py

O pipeline completo (atualizar.py) roda de 2 em 2 horas, e o bilhete ao
vivo so vale com o jogo entre os minutos 35 e 80 - uma janela que uma
execucao de 2 em 2 horas pega pouco. Este roda de 30 em 30 minutos nos
horarios de jogo (.github/workflows/ao_vivo.yml) e faz so isto: le os jogos
rolando no FotMob, monta um bilhete ao vivo se der
(bilhetes_automaticos.montar_ao_vivo_se_der: uma simples por jogo que passa
pela janela, ate 20 por dia, com cartoes, escanteios e chutes do detalhe ao
vivo) e reescreve dados/bilhetes.json.
Conferir e o resto ficam com o pipeline completo.

Quando monta, deixa o arquivo MONTADO para o workflow saber que ha o que
guardar; sem ele, nada sobe para o ramo dados.
"""

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fontes import fonte_fotmob as fotmob
from modelo import bilhetes, bilhetes_automaticos
from nucleo import opcoes
from saida import dados_json

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MONTADO = Path("ao_vivo_montado")


def main():
    agora = datetime.now(UTC)
    # Jogo da noite no Brasil ja e o dia seguinte em UTC: de madrugada (UTC)
    # le os dois dias.
    dias = {agora.date()}
    if agora.hour < 6:
        dias.add(agora.date() - timedelta(days=1))
    partidas = []
    for dia in sorted(dias):
        partidas += fotmob.jogos_do_dia(
            dia, fotmob.ler_ligas_escolhidas(), fotmob.ler_competicoes_de_selecoes()
        )
    rolando = [p for p in partidas if p.get("status") in bilhetes_automaticos.RODANDO]
    novos = bilhetes_automaticos.montar_ao_vivo_se_der(
        partidas, opcoes.BANCO, agora,
        detalhar=lambda fixture_id: fotmob.ao_vivo(fixture_id - fotmob.BASE_ID),
    )
    local = agora.astimezone(bilhetes_automaticos.BRASILIA).strftime("%d/%m %H:%M")
    if not novos:
        print(f"{local}: {len(rolando)} jogos rolando, nenhum bilhete ao vivo novo.")
        return
    dados_json._escrever(Path(opcoes.PASTA_DADOS), "bilhetes.json",
                         bilhetes.montar_arquivo())
    print(f"{local}: {len(novos)} bilhetes ao vivo montados.")
    print(bilhetes_automaticos.resumo_para_o_log(novos))
    MONTADO.write_text("sim", encoding="utf-8")


if __name__ == "__main__":
    main()
