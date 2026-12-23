"""
Os nomes que a BSD so da por id: o arbitro e o pais do estadio. Cada um e
pedido uma vez e fica guardado (o do arbitro nao muda; o estadio nao anda).
"""

import json
from pathlib import Path

from fontes.fonte_bsd import rede
from nucleo import opcoes

_guardados: dict = {}


def _campo(tipo, id_, campo):
    """O `campo` do registro `id_` de /referees/ ou /venues/, ou None."""
    if not id_:
        return None
    arquivo = Path(opcoes.CACHE_DA_BSD) / f"{tipo}.json"
    if arquivo not in _guardados:
        _guardados[arquivo] = (json.loads(arquivo.read_text(encoding="utf-8"))
                               if arquivo.exists() else {})
    nomes = _guardados[arquivo]
    chave = str(id_)
    if chave not in nomes:
        nomes[chave] = rede.buscar(f"/{tipo}/{int(id_)}/").get(campo)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(json.dumps(nomes, ensure_ascii=False), encoding="utf-8")
    return nomes[chave]


def arbitro(id_):
    return _campo("referees", id_, "name")


def pais_do_estadio(id_):
    return _campo("venues", id_, "country")
