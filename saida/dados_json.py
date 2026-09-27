"""
Os dados do painel em arquivos JSON, um por aba - o que o servidor entrega
e a tela (web/) desenha. Cada tela pede so o arquivo dela:

    meta.json        quando rodou, quantos jogos, quantas ligas
    jogos.json       os proximos jogos, com todos os mercados
    destaques.json   as opcoes mais provaveis de cada jogo (a antiga aba
                     Entradas; sem odd - apostar nao e o uso do projeto)
    resultados.json  as ultimas rodadas de cada campeonato
    revisao.json     previsto x aconteceu, por liga e rodada
    desempenho.json  acerto, calibracao e recalibracao do modelo

Ate 26/09/2026 o pipeline tambem montava o jogos.html, com tudo embutido
numa pagina so (3,8 MB). Saiu quando a tela nova passou a cobrir as seis
abas.
"""

import json
from datetime import datetime
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from modelo import bilhetes
from modelo.escanteios_e_cartoes import ROTULOS_DOS_EXTRAS
from modelo.gols.do_placar import ROTULOS_DO_PLACAR
from modelo.modelo_de_gols import ENTRADAS
from saida.contrato import ARQUIVOS

# Os nomes dos mercados que nao moram em ENTRADAS: margem e handicap
# (modelo/gols/do_placar.py), cartoes e escanteios.
FRASES_EXTRAS = ROTULOS_DO_PLACAR | ROTULOS_DOS_EXTRAS

# Quantas casas decimais os numeros levam. Probabilidade nao tem
# significado nenhum na decima quinta casa, e guardar todas elas triplicava
# o tamanho dos arquivos.
CASAS = 4

# O que cada destaque repetiria do jogo: a tela consulta pelo id.
CAMPOS_DO_JOGO = {
    "utc_date", "league", "league_code", "league_curto", "league_nome",
    "jogo", "confidence", "confidence_text", "expected_total",
}

# Estes a tela nao usa: servem so para montar os destaques, no Python.
CAMPOS_INTERNOS = {"base_completa", "combinadas", "referee_stats"}


def compacto(valor):
    """Arredonda os numeros antes de virarem JSON, recursivamente."""
    if isinstance(valor, float):
        return round(valor, CASAS)
    if isinstance(valor, dict):
        return {k: compacto(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [compacto(v) for v in valor]
    return valor


def rotulo_do_mercado(chave):
    """O nome do mercado na tela, com mandante/visitante no lugar dos times."""
    frase = next((f for _, f, c in ENTRADAS if c == chave), None) or FRASES_EXTRAS.get(
        chave, chave
    )
    return frase.format(casa="Mandante", fora="Visitante")


# Muda quando o formato de algum arquivo mudar de um jeito que a tela
# precise saber (campo renomeado ou removido; campo novo nao conta).
VERSAO_DO_FORMATO = 1


class ForaDoContrato(RuntimeError):
    """Um arquivo do painel saiu diferente do que a tela espera."""


def _escrever(pasta, nome, conteudo):
    """
    Grava um arquivo do painel - depois de conferir contra o contrato
    (saida/contrato.py). Fora dele, a execucao para aqui, com o campo que
    faltou: e melhor o painel ficar com os dados da execucao anterior do que
    publicar um arquivo que quebra a tela.
    """
    # Confere o texto que vai para o disco, e nao o dict: no Python a linha
    # de escanteio e a chave 8.5 (numero); no JSON, "8.5" (texto).
    texto = json.dumps(compacto(conteudo), ensure_ascii=False, separators=(",", ":"))
    try:
        TypeAdapter(ARQUIVOS[nome.removesuffix(".json")]).validate_json(texto)
    except ValidationError as erro:
        raise ForaDoContrato(
            f"{nome} fora do contrato (saida/contrato.py):\n{erro}"
        ) from erro
    arquivo = pasta / nome
    arquivo.write_text(texto, encoding="utf-8")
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
            {**m, "rotulo": rotulo_do_mercado(m["chave"])}
            for m in mercados.get("mercados") or []
        ]}
    # Os bilhetes (modelo/bilhetes.py): conferidos com o banco ja em dia.
    _escrever(pasta, "bilhetes.json", bilhetes.montar_arquivo())
    _escrever(pasta, "desempenho.json", {
        "metricas": resultado["metricas"],
        "calibracao": resultado["calibracao"],
        "mercados": mercados,
        "recalibracao": resultado["recalibracao"],
        "regua": resultado.get("regua"),
    })
    return pasta
