"""As regras do banco: integro, na migracao esperada e de tamanho razoavel."""

import importlib.util
import sys
from pathlib import Path

from ferramentas.vigia_regras import (
    ALERTA,
    AVISO,
    OK,
    Achado,
)

# Aviso aos 200 (hora de medir o que engorda e compactar), alerta aos 1000.
# Em 16/12/2026 eram 47 MB.
BANCO_GRANDE_MB = 200
BANCO_NO_LIMITE_MB = 1000



def _versao_esperada():
    # Pelo caminho e como pacote (os passos se importam entre si), sem passar
    # pelo banco/__init__: o vigia roda sem instalar nada.
    pasta = Path(__file__).resolve().parents[2] / "banco" / "migracoes"
    spec = importlib.util.spec_from_file_location(
        "_migracoes_do_vigia", pasta / "__init__.py",
        submodule_search_locations=[str(pasta)])
    assert spec and spec.loader
    modulo = importlib.util.module_from_spec(spec)
    sys.modules["_migracoes_do_vigia"] = modulo
    spec.loader.exec_module(modulo)
    return modulo.MIGRACOES[-1][0]


def saude_do_banco(conn, caminho):
    achados = []
    integridade = conn.execute("PRAGMA integrity_check").fetchone()[0]
    if integridade != "ok":
        achados.append(Achado(ALERTA, "banco", "Banco com defeito (integrity_check)",
                              [integridade[:300], "Para voltar a um dia: Actions -> "
                               "Restaurar backup."]))
    versao = conn.execute("PRAGMA user_version").fetchone()[0]
    esperada = _versao_esperada()
    if versao < esperada:
        achados.append(Achado(AVISO, "banco-versao",
                              f"Banco na migração {versao}, o código já tem {esperada}",
                              ["A próxima execução do Atualizar migra."]))
    megas = Path(caminho).stat().st_size / 1e6
    if megas > BANCO_NO_LIMITE_MB:
        achados.append(Achado(ALERTA, "banco-tamanho", f"Banco com {megas:.1f} MB",
                              ["As abas ficam lentas e cada backup pesa: "
                               "compactar o que engordou."]))
    elif megas > BANCO_GRANDE_MB:
        achados.append(Achado(AVISO, "banco-tamanho", f"Banco com {megas:.1f} MB",
                              ["Medir que tabela engorda e compactar."]))
    if not achados:
        achados.append(Achado(OK, "banco", f"Banco íntegro, migração {versao}, "
                              f"{megas:.1f} MB"))
    return achados
