---
name: bilhete
description: Monta um bilhete feito à mão no Futebol Gols (simples ou múltipla, em pontos) com as chances do modelo. Use quando o dono pedir para montar/validar um bilhete, comparar odds de casa com o modelo ou listar jogos com X% de chance.
---

# Bilhete à mão

Bilhete é **pontos**, para medir o modelo — nunca conselho de aposta.

1. Traga as chances da última execução:
   `git fetch -q origin dados && rm -rf dados && mkdir dados && git archive origin/dados dados | tar -x`
   (a pasta `dados/` da raiz é só cópia de trabalho, fora do Git).
2. Liste os candidatos do dia: jogos que começam daqui a 30+ minutos, com a
   linha pedida, a chance, o horário de Brasília e a confiança. Para odds de
   casa, mostre a chance implícita (1 ÷ odd) ao lado da do modelo e a
   diferença; lembre que a odd de fechamento acerta mais que o modelo.
3. Antes de montar, mostre a tabela e a chance combinada (produto) e o nível
   que ela dá: barbada 60%+, equilibrada 40–60%, zebra 15–40%, bingo <15%.
   Se o dono pediu um nível, escolha as linhas para cair nele.
4. Monte com
   `python back/ferramentas/bilhete.py montar --nome "..." --comentario "..." <fixture_id>:<chave> ...`
   (uma seleção por jogo; só mercados que as casas vendem). O arquivo vai
   para `back/bilhetes/<dia do primeiro jogo>.json`.
5. Commit e push **antes do primeiro jogo** ("Bilhete a mao de DD/MM: ...").
   Ele entra na aba Bilhetes (forma "feitos à mão") na próxima execução do
   pipeline.
6. Para trocar uma linha antes do jogo: tire o bilhete do JSON e monte de
   novo (ganha a hora nova).
