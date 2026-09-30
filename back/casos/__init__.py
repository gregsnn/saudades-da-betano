"""
Os casos de uso: o unico lugar que junta o banco, os arquivos e o modelo.

O modelo so calcula - recebe os dados e devolve o resultado, sem abrir
banco nem arquivo e sem olhar o relogio. Aqui cada caso le o que precisa
(banco/, a pasta bilhetes/, o ajuste da calibracao), chama o modelo e grava
o que sai. Quem chama os casos e o pipeline, o servidor e a saida.
"""
