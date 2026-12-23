"""
Os dados do painel em arquivos JSON, um por aba - o que o servidor entrega
e a tela (web/) desenha. Cada tela pede so o arquivo dela:

    meta.json        quando rodou, quantos jogos, quantas ligas
    jogos.json       os proximos jogos, com todos os mercados
    resultados.json  as ultimas rodadas de cada campeonato
    revisao.json     previsto x aconteceu, por liga e rodada
    desempenho.json  acerto, calibracao e recalibracao do modelo

Ate 26/09/2026 o pipeline tambem montava o jogos.html, com tudo embutido
numa pagina so (3,8 MB). Saiu quando a tela nova passou a cobrir as seis
abas.
"""

import json
import os
import time
from datetime import datetime
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from casos import bilhetes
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

# Estes a tela nao usa: servem ao Python (o gerador de bilhetes le a
# base_completa, o normal do campeonato).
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


TENTATIVAS_DE_TROCA = 25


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
    # De uma vez so: o servidor le esta mesma pasta, e nao pode pegar o arquivo
    # pela metade (o nome leva o processo: a central e o pipeline gravam os
    # bilhetes ao mesmo tempo). No Windows a troca falha enquanto alguem o esta lendo.
    novo = arquivo.with_suffix(f".{os.getpid()}.novo")
    novo.write_text(texto, encoding="utf-8")
    for tentativa in range(TENTATIVAS_DE_TROCA):
        try:
            os.replace(novo, arquivo)
            break
        except PermissionError:
            if tentativa == TENTATIVAS_DE_TROCA - 1:
                raise
            time.sleep(0.2)
    return arquivo


def campeonatos_do_menu(previsoes, rodadas, revisao):
    """Os campeonatos de cada aba e quantos jogos cada um tem, para o menu."""
    curtos = {p["league"]: p.get("league_curto") for p in previsoes}
    por_liga: dict = {}
    for p in previsoes:
        por_liga[p["league"]] = por_liga.get(p["league"], 0) + 1

    def item(liga, n):
        return {"liga": liga, "curto": curtos.get(liga), "n": n}

    return {
        "jogos": [item(liga, n) for liga, n in por_liga.items()],
        "resultados": [
            item(c["liga"], sum(len(r["jogos"]) for r in c["rodadas"]))
            for c in (rodadas or {}).get("campeonatos") or []
        ],
        "revisao": [
            item(liga["liga"], liga["acumulado"]["jogos"])
            for liga in (revisao or {}).get("ligas") or []
        ],
    }


def escrever(pasta, resultado):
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
        "campeonatos": campeonatos_do_menu(previsoes, resultado["rodadas"],
                                           resultado["revisao"]),
    })
    _escrever(pasta, "jogos.json", [
        {k: v for k, v in p.items() if k not in CAMPOS_INTERNOS}
        for p in previsoes
    ])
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
    # Os bilhetes (casos/bilhetes.py): conferidos com o banco ja em dia.
    _escrever(pasta, "bilhetes.json", bilhetes.montar_arquivo())
    _escrever(pasta, "desempenho.json", {
        "metricas": resultado["metricas"],
        "metricas_por_origem": resultado.get("metricas_por_origem"),
        "calibracao": resultado["calibracao"],
        "mercados": mercados,
        "recalibracao": resultado["recalibracao"],
        "regua": resultado.get("regua"),
    })
    # O arquivo de uma aba que saiu (destaques.json, 27/09/2026): fora daqui,
    # senao ele fica na pasta para sempre.
    for velho in pasta.glob("*.json"):
        if velho.stem not in ARQUIVOS:
            velho.unlink()
    return pasta
