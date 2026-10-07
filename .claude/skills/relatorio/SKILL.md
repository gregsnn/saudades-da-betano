---
name: relatorio
description: Traz e resume o relatório diário do Futebol Gols (rotina na nuvem, ramo `relatorios`). Use quando o dono pedir "relatório", "relatorio de hoje" ou o de uma data.
---

# Relatório diário

A rotina na nuvem grava todo dia às 8h (Brasília) o arquivo
`relatorios/AAAA-MM-DD.md` no ramo `relatorios`.

1. `git fetch -q origin relatorios` e veja quais existem:
   `git ls-tree -r --name-only origin/relatorios | tail -3`.
2. Leia o do dia pedido (hoje, se não disser outro):
   `git show origin/relatorios:relatorios/AAAA-MM-DD.md`.
3. Se o de hoje não existir, veja se a rotina rodou (RemoteTrigger
   `list_runs` com `trig_01KsAj8Mrhg6WvHMhPkvf1oH`, depois `get_run_log`) e
   diga o que aconteceu — não invente o relatório.
4. Resuma em português, com números: funcionamento; previsões (24h e
   acumulado); a v9; bilhetes e selos (banca, selos fora do esperado,
   bilhetes feitos à mão); o que pede atenção.
5. Corrija o que a rotina não consegue saber, sem tratar como problema:
   - ela não alcança o site (`/saude`): confira você com
     `curl -s https://futebol-gols.onrender.com/saude`;
   - ausência das linhas "histórico do FotMob ... faltam" e "reserva
     (Flashscore)" no log quer dizer fila zerada.
6. Se o relatório repetir algo já resolvido ou combinado, ofereça ajustar o
   texto da rotina (RemoteTrigger `update`, mandando o `job_config.ccr`
   inteiro com o novo `content`).
