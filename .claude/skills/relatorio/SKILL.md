---
name: relatorio
description: Traz e resume o relatório diário do Futebol Gols (rotina na nuvem, ramo `relatorios`). Use quando o dono pedir "relatório", "relatorio de hoje" ou o de uma data.
---

# Relatório diário

**Desde 23/12/2026 não sai relatório novo**: o app roda no PC e a rotina lia o
ramo `dados`, que parou. O de hoje se faz com `logs/vigia.md` e o fim do
`log_atualizar.txt`. Os antigos seguem no ramo:

A rotina gravava todo dia às 8h (Brasília) o arquivo
`relatorios/AAAA-MM-DD.md` no ramo `relatorios`.

1. `git fetch -q origin relatorios` e veja quais existem:
   `git ls-tree -r --name-only origin/relatorios | tail -3`.
2. Leia o do dia pedido (hoje, se não disser outro):
   `git show origin/relatorios:relatorios/AAAA-MM-DD.md`.
3. Se o do dia não existir, diga; não invente o relatório.
4. Resuma em português, com números: funcionamento; previsões (24h e
   acumulado); a v9; bilhetes e selos (banca, selos fora do esperado,
   bilhetes feitos à mão); o que pede atenção.
