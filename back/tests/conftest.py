"""
Os testes nao tocam nos dados do dono: desde 23/12/2026 o painel roda na mesma
pasta do codigo, e o teste que lia "sem cache" achava o cache de verdade. Aqui
o banco, os dados, o cache e as chaves viram outros antes de nucleo.opcoes ler
o ambiente.
"""

import atexit
import os
import shutil
import tempfile
from pathlib import Path

_PASTA = Path(tempfile.mkdtemp(prefix="testes-futebol-gols-"))
atexit.register(shutil.rmtree, _PASTA, ignore_errors=True)

os.environ |= {
    "HISTORICO_DB": str(_PASTA / "historico.db"),
    "PASTA_DADOS": str(_PASTA / "dados"),
    "CACHE_DIR": str(_PASTA / "cache" / "football_data"),
    "CACHE_BSD": str(_PASTA / "cache" / "bsd"),
    "CACHE_FLASHSCORE": str(_PASTA / "cache" / "flashscore"),
    "CACHE_ELO": str(_PASTA / "cache" / "elo"),
    "CACHE_MERCADO": str(_PASTA / "cache" / "mercado"),
    "CACHE_XG": str(_PASTA / "cache" / "xg"),
    "PASTA_DO_OUTRO_DISCO": "",
    # Vazia, e nao ausente: o .env nao troca o que ja esta no ambiente.
    "FOOTBALL_DATA_API_KEY": "",
    "API_FOOTBALL_KEY": "",
    "BSD_API_KEY": "",
}
