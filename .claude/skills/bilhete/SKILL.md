---
name: bilhete
description: Monta um bilhete feito à mão no Futebol Gols (múltipla de 3 jogos ou mais, em pontos) com as chances do modelo. Use quando o dono pedir para montar/validar um bilhete, comparar odds de casa com o modelo ou listar jogos com X% de chance.
---

# Bilhete à mão

Bilhete é **pontos**, para medir o modelo — nunca conselho de aposta.

1. As chances são as da última atualização, em `dados/jogos.json` na raiz.
   Se o `meta.json` tiver mais de 2 horas, avise e atualize antes.
2. Liste os candidatos do dia: jogos que começam daqui a 30+ minutos, com a
   linha pedida, a chance, o horário de Brasília e a confiança. Para odds de
   casa, mostre a chance implícita (1 ÷ odd) ao lado da do modelo e a
   diferença; lembre que a odd de fechamento acerta mais que o modelo.
3. Antes de montar, mostre a tabela e a chance combinada (produto) e o nível
   que ela dá: barbada 60%+, equilibrada 40–60%, zebra 15–40%, bingo <15%.
   Se o dono pediu um nível, escolha as linhas para cair nele.
4. Monte com
   `python back/ferramentas/bilhete.py montar --nome "..." --comentario "..." <fixture_id>:<chave> ...`
   (só os quatro mercados do app, `back/modelo/mercados_do_app.py`: total de gols e vitória, no jogo e no 1º tempo). Vai para
   o banco, no dia do primeiro jogo. Mais de um palpite no mesmo jogo: repita
   o id. Menos de 3 jogos diferentes, a ferramenta recusa.
5. Grave **antes do primeiro jogo**, na pasta do PC onde a central roda.
   Ele entra na aba Bilhetes (forma "feitos à mão") na próxima execução do
   pipeline.
6. Para trocar uma linha antes do jogo: o dono apaga o bilhete no card
   ("Apagar este bilhete") e monta de novo (ganha a hora nova). Ele também
   monta sozinho em Bilhetes > "Montar o meu".
