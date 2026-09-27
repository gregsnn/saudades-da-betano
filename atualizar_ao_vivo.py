"""
O pipeline leve do ao vivo: so os bilhetes ao vivo do dia.

    python atualizar_ao_vivo.py

O pipeline completo (atualizar.py) roda de 2 em 2 horas, e o bilhete ao
vivo so vale em janelas de ~25 minutos do jogo - que uma execucao de 2 em 2
horas pega pouco. Este roda de 30 em 30 minutos nos horarios de jogo
(.github/workflows/ao_vivo.yml) e faz so isto: le os jogos rolando no
FotMob (de todas as ligas, coleta.do_fotmob.partidas_ao_vivo), monta os
bilhetes ao vivo que der (bilhetes_automaticos.montar_ao_vivo_se_der: uma
simples por momento de cada jogo - 1o tempo, 2o tempo, reta final -, ate
60 por dia, com cartoes, escanteios e chutes do detalhe ao vivo) e
reescreve dados/bilhetes.json.
Conferir e o resto ficam com o pipeline completo.

Quando monta, deixa o arquivo MONTADO para o workflow saber que ha o que
guardar; sem ele, nada sobe para o ramo dados.
"""

import sys
from datetime import UTC, datetime
from pathlib import Path

from coleta.do_fotmob import detalhe_ao_vivo, partidas_ao_vivo
from modelo import bilhetes, bilhetes_automaticos
from nucleo import opcoes
from saida import dados_json

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MONTADO = Path("ao_vivo_montado")


def main():
    agora = datetime.now(UTC)
    partidas = partidas_ao_vivo(agora, opcoes.BANCO)
    rolando = [p for p in partidas if p.get("status") in bilhetes_automaticos.RODANDO]
    novos = bilhetes_automaticos.montar_ao_vivo_se_der(
        partidas, opcoes.BANCO, agora, detalhar=detalhe_ao_vivo,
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
