"""Arquivo grande demais vira pacote (CLAUDE.md: "mais de ~500 linhas").

Os que ja passavam do limite ficam na lista com o tamanho de hoje: podem
encolher, nao crescer. Arquivo novo acima de 500 linhas reprova.
"""

from pathlib import Path

LIMITE = 500
RAIZ = Path(__file__).resolve().parent.parent
FORA = {".venv", "tests", "__pycache__"}

# Ja eram grandes em 08/10/2026: o teto e o tamanho daquele dia.
GRANDES_DE_HOJE = {
}


def _linhas_dos_arquivos():
    for arquivo in RAIZ.rglob("*.py"):
        relativo = arquivo.relative_to(RAIZ)
        if FORA & set(relativo.parts):
            continue
        yield relativo.as_posix(), len(arquivo.read_text(encoding="utf-8").splitlines())


def test_nenhum_arquivo_passa_do_limite():
    acima = {
        nome: n
        for nome, n in _linhas_dos_arquivos()
        if n > GRANDES_DE_HOJE.get(nome, LIMITE)
    }
    assert not acima, (
        f"arquivo com mais de {LIMITE} linhas (vire pacote): {acima}. "
        "Os que ja eram grandes nao podem crescer."
    )


def test_a_lista_dos_grandes_nao_tem_nome_velho():
    existentes = {nome for nome, _ in _linhas_dos_arquivos()}
    sobras = set(GRANDES_DE_HOJE) - existentes
    assert not sobras, f"saiu da lista: {sorted(sobras)}"
