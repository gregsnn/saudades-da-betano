"""
Guardar e apagar o bilhete que o dono monta (modelo/bilhetes/a_mao.py), no
banco, ao lado dos automaticos. Os de ate 23/12/2026 estao na pasta bilhetes/.
"""

import threading
from datetime import datetime

import banco
from banco.conexao import Caminho, Dado
from casos import bilhetes
from modelo.bilhetes import a_mao
from modelo.bilhetes.agora import id_do_bilhete

# Dois cliques seguidos nao guardam o mesmo bilhete duas vezes.
_um_por_vez = threading.Lock()


def guardar(db_path: Caminho, dia: str, bilhete: Dado) -> str:
    """Grava o bilhete no dia e devolve o id dele na tela."""
    if falta := a_mao.falta(bilhete):
        raise a_mao.EscolhaInvalida(falta)
    with _um_por_vez:
        if any(b.get("origem") == "manual" and a_mao.mesmas_selecoes(b, bilhete)
               for b in bilhetes.ler_do_banco(db_path, dia)):
            raise a_mao.EscolhaInvalida("Você já tem um bilhete igual a esse.")
        bilhetes.gravar_no_banco(db_path, dia, [bilhete], acrescentar=True)
    return id_do_bilhete({**bilhete, "dia": dia})


def apagar(db_path: Caminho, bilhete_id: str, agora: datetime) -> None:
    """Apaga um feito a mao que ainda nao comecou. Levanta EscolhaInvalida."""
    with _um_por_vez:
        achado = next((b for b in bilhetes.ler_do_banco(db_path)
                       if id_do_bilhete(b) == bilhete_id), None)
        if achado is None or not a_mao.da_para_apagar(achado, agora):
            raise a_mao.EscolhaInvalida(
                "Só dá para apagar um bilhete seu, antes do primeiro jogo.")
        banco.apagar_bilhete_a_mao(db_path, achado["dia"], achado["criado_em"],
                                   achado["nome"])
