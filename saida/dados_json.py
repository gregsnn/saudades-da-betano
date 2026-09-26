"""
Os dados do painel em arquivos JSON, um por aba - o que o servidor entrega.

O jogos.html embute tudo numa pagina so (3,8 MB, carregada inteira). Estes
arquivos tem o mesmo conteudo, separado, para cada tela pedir so o dela:

    meta.json        quando rodou, quantos jogos, quantas ligas
    jogos.json       os proximos jogos, com todos os mercados
    destaques.json   as opcoes mais provaveis de cada jogo (a antiga aba
                     Entradas; sem odd - apostar nao e o uso do projeto)
    resultados.json  as ultimas rodadas de cada campeonato
    revisao.json     previsto x aconteceu, por liga e rodada
    desempenho.json  acerto, calibracao e recalibracao do modelo

Enquanto a tela nova nao cobre tudo, os dois saem juntos: jogos.html e
estes arquivos, do mesmo resultado.
"""

import json
from datetime import datetime
from pathlib import Path

from saida.painel_html import (
    CAMPOS_DO_JOGO,
    CAMPOS_INTERNOS,
    _rotulo_do_mercado,
    compacto,
)

# Muda quando o formato de algum arquivo mudar de um jeito que a tela
# precise saber (campo renomeado ou removido; campo novo nao conta).
VERSAO_DO_FORMATO = 1


def _escrever(pasta, nome, conteudo):
    arquivo = pasta / nome
    arquivo.write_text(
        json.dumps(compacto(conteudo), ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    return arquivo


def escrever(pasta, resultado, minimo):
    """Grava os arquivos de `resultado` (o dict de prever_os_jogos)."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    previsoes = resultado["previsoes"]

    _escrever(pasta, "meta.json", {
        "formato": VERSAO_DO_FORMATO,
        "atualizado_em": datetime.now().astimezone().isoformat(timespec="minutes"),
        "jogos": len(previsoes),
        "ligas": len({p["league"] for p in previsoes}),
        "ignorados": len(resultado["ignorados"] or []),
    })
    _escrever(pasta, "jogos.json", [
        {k: v for k, v in p.items() if k not in CAMPOS_INTERNOS}
        for p in previsoes
    ])
    _escrever(pasta, "destaques.json", {
        "minimo": minimo,
        "destaques": [
            {k: v for k, v in e.items() if k not in CAMPOS_DO_JOGO}
            for e in resultado["entradas"]
        ],
        "acerto": resultado["acerto_das_entradas"],
    })
    _escrever(pasta, "resultados.json", resultado["rodadas"] or {"campeonatos": []})
    _escrever(pasta, "revisao.json", resultado["revisao"] or {"ligas": [], "jogos": 0})
    # Cada mercado vai com o nome de tela ("Mandante marca"), para a tela
    # nao precisar da tabela de nomes que mora no modelo.
    mercados = resultado["acerto_dos_mercados"]
    if mercados:
        mercados = {**mercados, "mercados": [
            {**m, "rotulo": _rotulo_do_mercado(m["chave"])}
            for m in mercados.get("mercados") or []
        ]}
    _escrever(pasta, "desempenho.json", {
        "metricas": resultado["metricas"],
        "calibracao": resultado["calibracao"],
        "mercados": mercados,
        "recalibracao": resultado["recalibracao"],
    })
    return pasta
