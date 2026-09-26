r"""
Prepara uma cópia do painel para publicar como Artifact no claude.ai.

A página publicada roda num quadro fechado: não carrega imagem de nenhum
outro site. Os escudos (FotMob e football-data.org) sumiriam. Esta cópia:

  * embute cada escudo uma vez só, num dicionário no topo da página
    (window.ESCUDOS), que o painel consulta antes de ir à rede - embutir
    em cada jogo repetiria o mesmo escudo dezenas de vezes;
  * usa a versão pequena dos escudos do FotMob (150 px; o card mostra no
    máximo 42);
  * esconde a aba Ao vivo, que lê o ao_vivo.js do computador e lá não
    teria o que ler;
  * troca o título por um nome curto e tira o esqueleto de documento, que
    a publicação põe sozinha.

Os escudos baixados ficam em cache_escudos/, então só o primeiro preparo
vai à rede.

Rodar, depois do atualizar.py:
    .venv\Scripts\python.exe ferramentas\preparar_artifact.py
Gera painel_artifact.html, que é o arquivo a publicar.
"""

import base64
import hashlib
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests

from nucleo import opcoes

DESTINO = Path("painel_artifact.html")
CACHE = Path("cache_escudos")
TITULO = "Futebol Gols"
LIMITE_DO_ARTIFACT = 16 * 1024 * 1024

sessao = requests.Session()
sessao.headers["User-Agent"] = "Mozilla/5.0 futebol-gols/1.0"


def _endereco_para_baixar(url):
    """A versão pequena, quando a fonte tem (o FotMob tem, com _small)."""
    if "images.fotmob.com" in url and url.endswith(".png") and "_small" not in url:
        return url[: -len(".png")] + "_small.png"
    return url


def escudo_embutido(url):
    """O escudo como data URI, do cache ou da rede. None se não baixar."""
    arquivo = CACHE / (hashlib.sha1(url.encode()).hexdigest() + ".png")
    if not arquivo.exists():
        try:
            resposta = sessao.get(_endereco_para_baixar(url), timeout=20)
        except requests.RequestException:
            return None
        if resposta.status_code != 200 or not resposta.content:
            return None
        CACHE.mkdir(exist_ok=True)
        arquivo.write_bytes(resposta.content)
        time.sleep(0.1)
    tipo = "image/svg+xml" if url.endswith(".svg") else "image/png"
    return f"data:{tipo};base64,{base64.b64encode(arquivo.read_bytes()).decode()}"


def preparar(pagina=None, destino=DESTINO):
    html = Path(pagina or opcoes.PAGINA).read_text(encoding="utf-8")

    urls = sorted(set(re.findall(r'"(https?://[^"]+\.(?:png|svg))"', html)))
    escudos = {}
    for url in urls:
        embutido = escudo_embutido(url)
        if embutido:
            escudos[url] = embutido

    # O esqueleto de documento sai: a publicação monta o dela. Ficam o
    # título, o estilo e o corpo.
    cabeca = re.search(r"<head>(.*?)</head>", html, re.S).group(1)
    corpo = re.search(r"<body>(.*)</body>", html, re.S).group(1)
    cabeca = re.sub(
        r"<title>.*?</title>", f"<title>{TITULO}</title>", cabeca, flags=re.S
    )
    cabeca = re.sub(r'<meta[^>]*(charset|viewport)[^>]*>\s*', "", cabeca)

    extra = (
        "<style>\n"
        "  /* Painel escuro por escolha: o mesmo nos dois temas do claude.ai. */\n"
        "  :root { color-scheme: dark; }\n"
        "  /* Ao vivo le um arquivo do computador; publicado, nao tem o que ler. */\n"
        '  .nav button[data-tela="ao-vivo"] { display: none; }\n'
        "</style>\n"
        f"<script>window.ESCUDOS = {json.dumps(escudos)};</script>\n"
    )
    saida = cabeca.strip() + "\n" + extra + corpo
    Path(destino).write_text(saida, encoding="utf-8")
    return len(urls), len(escudos), len(saida.encode("utf-8"))


def main():
    total, embutidos, tamanho = preparar()
    print(f"{embutidos} de {total} escudos embutidos")
    print(f"{DESTINO}: {tamanho / 1e6:.1f} MB (limite do Artifact: 16 MB)")
    if tamanho > LIMITE_DO_ARTIFACT:
        print("ACIMA DO LIMITE: não publique esta cópia.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
