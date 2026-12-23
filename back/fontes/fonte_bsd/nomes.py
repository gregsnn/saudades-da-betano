"""
Os nomes que a BSD so da por id: o arbitro e o pais do estadio. Cada um e
pedido uma vez e fica guardado (o do arbitro nao muda; o estadio nao anda).
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

from fontes.fonte_bsd import rede
from nucleo import opcoes

# A lista inteira de arbitros (2.247 em 12/2026: doze pedidos) de tempos em
# tempos: o historico de cada um sai da propria lista de jogos.
VALIDADE_DOS_ARBITROS = timedelta(days=7)

_guardados: dict = {}


def _do_disco(tipo):
    """(o arquivo, {id: nome}) do que ja se sabe."""
    arquivo = Path(opcoes.CACHE_DA_BSD) / f"{tipo}.json"
    if arquivo not in _guardados:
        _guardados[arquivo] = (json.loads(arquivo.read_text(encoding="utf-8"))
                               if arquivo.exists() else {})
    return arquivo, _guardados[arquivo]


def _gravar(arquivo, nomes):
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(nomes, ensure_ascii=False), encoding="utf-8")


def _campo(tipo, id_, campo):
    """O `campo` do registro `id_` de /referees/ ou /venues/, ou None."""
    if not id_:
        return None
    arquivo, nomes = _do_disco(tipo)
    chave = str(id_)
    if chave not in nomes:
        nomes[chave] = rede.buscar_se_houver(f"/{tipo}/{int(id_)}/").get(campo)
        _gravar(arquivo, nomes)
    return nomes[chave]


def arbitro(id_):
    return _campo("referees", id_, "name")


def aprender_arbitros():
    """Le a lista de arbitros da BSD, se a guardada venceu."""
    arquivo, nomes = _do_disco("arbitros")
    if arquivo.exists() and datetime.now() - datetime.fromtimestamp(
            arquivo.stat().st_mtime) < VALIDADE_DOS_ARBITROS:
        return
    nomes.update({str(a["id"]): a["name"] for a in rede.buscar_tudo("/referees/")})
    _gravar(arquivo, nomes)


def arbitro_conhecido(id_):
    """O nome do arbitro pela lista guardada, sem ir a rede; senao None."""
    return _do_disco("arbitros")[1].get(str(id_)) if id_ else None


def pais_do_estadio(id_):
    return _campo("venues", id_, "country")
