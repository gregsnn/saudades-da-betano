r"""
Gera os icones do painel instalado no celular (painel/public/icone-*.png).

O desenho e o do titulo: o fundo escuro do painel e o ponto azul de
"jogos." - a cor do mandante no sistema de design. O ponto fica dentro da
"zona segura" (80% do centro), porque o Android recorta o icone em circulo,
gota ou quadrado conforme o aparelho.

Sem biblioteca de imagem: PNG escrito a mao (zlib), com 4x4 amostras por
pixel para a borda do circulo sair lisa. Rodar so quando o desenho mudar:
    .venv\Scripts\python.exe ferramentas\icones.py
"""

import struct
import zlib
from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent / "painel" / "public"

FUNDO = (11, 13, 18)        # --fundo do estilo.css
PONTO = (74, 149, 238)      # --casa
RAIO = 0.30                 # do lado do icone; cabe na zona segura
AMOSTRAS = 4


def _png(largura, pixels):
    def bloco(tipo, dados):
        corpo = tipo + dados
        verificacao = struct.pack(">I", zlib.crc32(corpo))
        return struct.pack(">I", len(dados)) + corpo + verificacao

    linhas = b"".join(b"\x00" + bytes(linha) for linha in pixels)
    cabecalho = struct.pack(">IIBBBBB", largura, largura, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + bloco(b"IHDR", cabecalho)
            + bloco(b"IDAT", zlib.compress(linhas, 9)) + bloco(b"IEND", b""))


def icone(lado):
    centro, raio = lado / 2, lado * RAIO
    pixels = []
    for y in range(lado):
        linha = []
        for x in range(lado):
            dentro = sum(
                (x + (i + 0.5) / AMOSTRAS - centro) ** 2
                + (y + (j + 0.5) / AMOSTRAS - centro) ** 2 <= raio ** 2
                for i in range(AMOSTRAS) for j in range(AMOSTRAS)
            ) / AMOSTRAS ** 2
            cores = zip(FUNDO, PONTO, strict=True)
            linha.extend(round(f + (p - f) * dentro) for f, p in cores)
        pixels.append(linha)
    return _png(lado, pixels)


def main():
    PASTA.mkdir(parents=True, exist_ok=True)
    for nome, lado in (("icone-192.png", 192), ("icone-512.png", 512),
                       ("apple-touch-icon.png", 180)):
        (PASTA / nome).write_bytes(icone(lado))
        print(f"gravado: {nome}")


if __name__ == "__main__":
    main()
