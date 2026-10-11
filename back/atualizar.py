"""
O ponto de entrada: roda tudo, na ordem certa, e conta o que aconteceu.

    .venv\\Scripts\\python.exe atualizar.py

Este arquivo nao calcula nada. Ele chama, na ordem, as pecas que calculam:

    coletar_tudo()          junta as fontes de jogos num formato so
    montar_os_times()       transforma placar em estatistica por time
    prever_os_jogos()       transforma estatistica em probabilidade
    dados_json.escrever()   os dados de cada aba do painel

Cada fase entrega o que a proxima precisa e nada mais. Se uma delas ficar
grande de novo, e sinal de que virou duas.

Produz:

    dados/*.json        os dados do painel, um arquivo por aba: o servidor
                        (servidor/app.py) entrega, a tela (web/) desenha

E guarda cada previsao em `historico.db`, que e o que permite, algumas
rodadas depois, responder se o modelo acerta - em vez de so afirmar que sim.
"""

import sys
import time

from fontes import fonte_football_data_org as api
from modelo import modelo_de_gols as previsao
from nucleo import opcoes, registro
from pipeline import (
    avisar_se_o_principal_e_o_github,
    coletar_tudo,
    contar_o_que_aconteceu,
    montar_os_times,
    prever_os_jogos,
)
from saida import dados_json

# Sem isto o console do Windows (cp1252) imprime "S?rie" e pode quebrar.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main():
    inicio = time.monotonic()
    avisar_se_o_principal_e_o_github()
    api.exigir_chave()

    jogos_por_time, resultados, marcados, resultados_so_para_conferir = coletar_tudo()
    times, quadro, partidas_da_understat = montar_os_times(
        jogos_por_time, resultados
    )

    # Ficha de cada arbitro, sempre contra a media do campeonato dele.
    arbitros = previsao.referee_stats(resultados)

    resultado = prever_os_jogos(
        times, quadro, resultados, marcados, arbitros, partidas_da_understat,
        resultados_so_para_conferir,
    )

    dados_json.escrever(
        opcoes.PASTA_DADOS, resultado
    )
    contar_o_que_aconteceu(resultado)
    # Os minutos do GitHub Actions saem daqui: cada execucao conta.
    print(f"Tempo desta execução: {(time.monotonic() - inicio) / 60:.1f} min")


if __name__ == "__main__":
    registro.configurar()
    main()
