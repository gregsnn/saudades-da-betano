"""
Quais ligas e copas se le do FotMob: os arquivos de config/ (uma liga
por linha, com o codigo e o nome).
"""

from pathlib import Path

from nucleo import opcoes

# --------------------------------------------------------------------------
# Quais ligas
# --------------------------------------------------------------------------


def _linhas_do_arquivo(caminho):
    """(prefixo, id, nome) de cada linha: prefixo "" (liga), "S" ou "C"."""
    caminho = Path(caminho or opcoes.ARQUIVO_LIGAS_FOTMOB)
    if not caminho.exists():
        return []
    saida = []
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.split("#", 1)[0].strip()
        if not linha:
            continue
        codigo, _, nome = linha.partition(" ")
        prefixo = codigo[:1].upper() if codigo[:1].isalpha() else ""
        numero = codigo[len(prefixo):]
        if numero.isdigit() and prefixo in ("", "S", "C"):
            saida.append((prefixo, int(numero), nome.strip() or f"FotMob {numero}"))
    return saida


def _ler_arquivo(caminho, de_selecoes):
    prefixos = ("S",) if de_selecoes else ("", "C")
    return [
        (numero, nome) for prefixo, numero, nome in _linhas_do_arquivo(caminho)
        if prefixo in prefixos
    ]


def ids_de_copas(caminho=None):
    """
    As competicoes de clube com C na frente do id (`C73  Europa League`):
    as que juntam times de ligas diferentes. Os nomes dos times delas sao
    traduzidos para os das nossas ligas (fontes.pares_fotmob), para cada
    time achar a linha da liga nacional dele.
    """
    return {n for prefixo, n, _ in _linhas_do_arquivo(caminho) if prefixo == "C"}


def ler_ligas_escolhidas(caminho=None):
    """
    [(id, nome)] das ligas de clube do arquivo. Formato: `ID  Nome da liga`,
    uma por linha; # comenta. Sem arquivo, nenhuma liga - a fonte fica
    desligada.
    """
    return _ler_arquivo(caminho, de_selecoes=False)


def ler_competicoes_de_selecoes(caminho=None):
    """
    [(id, nome)] das competicoes de selecao do mesmo arquivo: as linhas com
    S na frente do id (`S114  Amistosos`). Os gols esperados delas vem do
    Elo (modelo.selecoes), nao da forca de clube.
    """
    return _ler_arquivo(caminho, de_selecoes=True)
