---
name: auditoria
description: Audita as contas dos bilhetes do Futebol Gols com os dados de produção — chance, conferência, resultado, banca, selos e pernas. Use quando pedirem auditoria dos bilhetes, quando um selo ficar fora do esperado ou quando os números da aba Bilhetes parecerem errados.
---

# Auditoria dos bilhetes

1. Cópia nova do banco e das abas (como no `/ensaio`):
   `mkdir -p <pasta> && cp -r historico.db dados <pasta>/`
   (da raiz, com a central parada ou entre duas atualizações)
2. De `back/`: `python ferramentas/auditoria_bilhetes.py <pasta>`.
   - Contas 1 a 4 (chance, conferência × banco, bilhete × seleções, banca
     refeita): qualquer ERRO é bug — investigue e corrija.
   - 5. Selos: bateram × esperado, z e a chance exata de ficar tão longe
     por sorte. O veredito do app é pelos **pontos**, não pela contagem:
     se discordarem, explique.
   - 6. Pernas: um selo de múltipla abaixo com as pernas abaixo do previsto
     aponta o modelo (exagero do desvio), não a conta.
3. Resuma em português, com números, separando "conta errada" (bug) de
   "modelo otimista/tímido" (medida) e de "sorte" (dentro do ruído).
