"""
O pipeline leve do ao vivo: so os bilhetes ao vivo do dia.

    python atualizar_ao_vivo.py

O pipeline completo (atualizar.py) roda de 2 em 2 horas, e o bilhete ao
vivo so vale em janelas de ~25 minutos do jogo - que uma execucao de 2 em 2
horas pega pouco. Este roda de 30 em 30 minutos nos horarios de jogo
(.github/workflows/ao_vivo.yml) e faz so isto: le os jogos rolando no
FotMob (de todas as ligas, coleta.do_fotmob.partidas_ao_vivo), monta os
bilhetes ao vivo que der (casos/bilhetes_automaticos.montar_ao_vivo_se_der: uma
simples por momento de cada jogo - 1o tempo, 2o tempo, reta final -, ate
60 por dia, com cartoes, escanteios e chutes do detalhe ao vivo) e
reescreve dados/bilhetes.json.
Conferir e o resto ficam com o pipeline completo.

E a rede de seguranca dos bilhetes do dia: se ja passou das 6h e o
pipeline completo ainda nao os montou (o agendamento do GitHub atrasa, e as
vezes pula), monta aqui, com as previsoes da ultima execucao dele
(dados/jogos.json) - basta um dos dois rodar depois das 6h.

Quando monta, deixa o arquivo MONTADO para o workflow saber que ha o que
guardar; sem ele, nada sobe para o ramo dados.
"""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from casos import bilhetes
from casos import bilhetes_automaticos as casos_automaticos
from coleta.do_fotmob import detalhe_ao_vivo, partidas_ao_vivo
from modelo import bilhetes_automaticos
from nucleo import opcoes, registro
from saida import dados_json

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MONTADO = Path("ao_vivo_montado")


def os_do_dia_se_faltarem(agora):
    """Os bilhetes do dia, se o pipeline completo ainda nao os montou."""
    arquivo = Path(opcoes.PASTA_DADOS) / "jogos.json"
    if not arquivo.exists():
        return []
    previsoes = json.loads(arquivo.read_text(encoding="utf-8"))
    # Um erro aqui nao leva junto os ao vivo (ate 01/10/2026 levava).
    try:
        return casos_automaticos.montar_se_for_a_hora(previsoes, opcoes.BANCO, agora)
    except Exception as erro:
        print(f"Sem os bilhetes do dia desta vez: {erro}")
        return []


def main():
    agora = datetime.now(UTC)
    do_dia = os_do_dia_se_faltarem(agora)
    if do_dia:
        print(f"Bilhetes do dia (o pipeline completo ainda não tinha montado): "
              f"{len(do_dia)}")
        print(bilhetes_automaticos.resumo_para_o_log(do_dia))
    partidas = partidas_ao_vivo(agora, opcoes.BANCO)
    rolando = [
        p for p in partidas
        if p.get("status") in bilhetes_automaticos.STATUS_RODANDO
    ]
    novos = casos_automaticos.montar_ao_vivo_se_der(
        partidas, opcoes.BANCO, agora, detalhar=detalhe_ao_vivo,
    )
    local = agora.astimezone(bilhetes_automaticos.BRASILIA).strftime("%d/%m %H:%M")
    if not novos:
        print(f"{local}: {len(rolando)} jogos rolando, nenhum bilhete ao vivo novo.")
        if not do_dia:
            return
    dados_json._escrever(Path(opcoes.PASTA_DADOS), "bilhetes.json",
                         bilhetes.montar_arquivo())
    if novos:
        print(f"{local}: {len(novos)} bilhetes ao vivo montados.")
        print(bilhetes_automaticos.resumo_para_o_log(novos))
    MONTADO.write_text("sim", encoding="utf-8")


if __name__ == "__main__":
    registro.configurar()
    main()
