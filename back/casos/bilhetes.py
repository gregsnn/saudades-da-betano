"""
Os bilhetes guardados: os feitos a mao (bilhetes/*.json, na raiz) e os
automaticos (o banco). Ler, conferir contra o banco e gravar; a conta e do
modelo (modelo/bilhetes).
"""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import banco
from banco.conexao import Caminho, Dado
from modelo.bilhetes import (
    a_perguntar,
    arquivo_da_tela,
    calibracao_por_familia,
    com_nome_novo,
    completar_escudos,
    marcar_odd_final,
    sem_escudo,
)
from modelo.bilhetes import conferir as conferir_com
from modelo.bilhetes.tipos import Bilhete
from nucleo import opcoes

# Os bilhetes feitos a mao ate 23/12/2026 (os novos vao para o banco).
PASTA = Path(__file__).resolve().parents[1] / "bilhetes"


def ler(pasta: Caminho = PASTA) -> list[Dado]:
    """Os bilhetes montados a mao, de todos os dias."""
    bilhetes = []
    for arquivo in sorted(Path(pasta).glob("*.json")):
        for b in json.loads(arquivo.read_text(encoding="utf-8")):
            bilhetes.append({**b, "dia": arquivo.stem, "origem": "manual"})
    return bilhetes


def feitos_a_mao_no_dia(dia: str, pasta: Caminho = PASTA) -> list[Dado]:
    """Os bilhetes montados a mao em `dia` (AAAA-MM-DD), como estao no arquivo."""
    arquivo = Path(pasta) / f"{dia}.json"
    return json.loads(arquivo.read_text(encoding="utf-8")) if arquivo.exists() else []


def ler_do_banco(db_path: Caminho, dia: str | None = None) -> list[Dado]:
    """Os bilhetes automaticos (de um dia, ou todos), com os nomes de hoje."""
    return [com_nome_novo({**b, "dia": d})
            for d, b in banco.bilhetes_gravados(db_path, dia)]


def gravar_no_banco(db_path: Caminho, dia: str, bilhetes: list[Dado],
                   acrescentar: bool = False) -> None:
    """Grava os bilhetes do dia; `acrescentar` poe depois dos que ja estao la."""
    banco.gravar_bilhetes(db_path, dia, bilhetes, acrescentar)


def jogos_em_bilhetes(db_path: Caminho, pasta: Caminho = PASTA) -> set[int]:
    """Os fixture_id de todos os bilhetes: os mercados deles ficam linha a linha."""
    return {s["fixture_id"] for b in ler(pasta) + ler_do_banco(db_path)
            for s in b["selecoes"]}


def conferir(bilhetes: list[Dado], db_path: Caminho,
             agora: datetime | None = None) -> list[Any]:
    """Cada bilhete conferido com o que o banco ja sabe (modelo.bilhetes.conferir)."""
    # Do JSON e do banco eles chegam como dicionarios, no formato de Bilhete
    # (modelo/bilhetes/tipos.py): e o que a conferencia espera.
    como_bilhetes = cast("list[Bilhete]", bilhetes)
    simples, jogos = a_perguntar(como_bilhetes)
    if not jogos:
        return conferir_com(como_bilhetes, {}, {})
    return conferir_com(como_bilhetes, banco.bateu_de_cada(db_path, simples),
                        banco.placar_e_xg(db_path, jogos),
                        banco.fora_de_jogo(db_path, jogos), agora)


def calibracao(db_path: Caminho) -> list[Dado]:
    """A calibracao por familia de mercado, com os conferidos do banco."""
    return calibracao_por_familia(banco.conferidos_e_familias_antigas(db_path))


def montar_arquivo(db_path: Caminho | None = None, pasta: Caminho = PASTA,
                   agora: datetime | None = None) -> Dado:
    """O conteudo de dados/bilhetes.json: o resumo e os bilhetes, do mais novo."""
    db_path = db_path or opcoes.BANCO
    agora = agora or datetime.now(UTC)
    conferidos = conferir(ler(pasta) + ler_do_banco(db_path), db_path, agora)
    faltando = sem_escudo(conferidos)
    escudos = banco.escudos_dos_jogos(db_path, faltando) if faltando else {}
    completar_escudos(conferidos, escudos)
    marcar_odd_final(conferidos, banco.odds_finais(db_path))
    return arquivo_da_tela(conferidos, calibracao(db_path), agora)
