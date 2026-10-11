---
name: coisa-nova
description: Lista do que toda coisa nova no Futebol Gols pede (aba, rota, tabela, coluna, campo do contrato, arquivo em dados/, mercado, tipo de bilhete) para nascer dentro dos combinados do CLAUDE.md. Use ao planejar e de novo antes de subir qualquer acréscimo que não seja só correção.
---

# Coisa nova

Os bugs que mais custaram vieram de peça nova sem uma das pontas: o
`roteiro` sem coluna (01/10, barrou os bilhetes), etapa que faltava no
ensaio, campo que a tela não validava. Siga a lista no plano (diga ao dono
quais itens se aplicam) e confira de novo antes do push.

## No plano (antes de codar)

- [ ] Já existe algo parecido no projeto, na biblioteca padrão ou no
      navegador? (reaproveitar antes de escrever)
- [ ] Em que camada mora cada parte (`pipeline|servidor > coleta|saida >
      casos > banco > modelo|fontes > nucleo`)? Regra fica no Python; a tela
      só desenha.
- [ ] Mudança grande (mais de um módulo, regra do modelo, formato, tela
      nova)? Plano em poucas linhas e o ok do dono.

## Conforme o tipo

| coisa nova | pede |
|---|---|
| tabela ou coluna | migração numerada nova em `banco/migracoes/` (passo novo no fim de `MIGRACOES`, no `__init__`; passo antigo nunca muda); teste em `test_migracoes.py`; se converte dado, comparar com tudo que o gerador/tipo pode produzir |
| campo no bilhete | coluna nova + `CAMPOS_DA_SELECAO`/leitura/gravação em `banco/bilhetes_do_dia.py` + teste ponta a ponta |
| campo que vai para a tela | `saida/contrato/` (pydantic) → `python ferramentas/contrato.py` → `npm run contrato` (TS + zod) |
| arquivo novo em `dados/` | etapa em `ferramentas/ensaio.py` (abas_no_contrato) e regra no vigia |
| rota no servidor | teste em `test_servidor.py`; etapa "servidor" do ensaio; pensar no `/saude` |
| aba ou tela | `/layout` (fotos com dados de produção, dois temas), `/revisar-tela`, e2e de fumaça, Lighthouse |
| mercado | só se as casas vendem (nome da casa); conferência em `modelo/gols/conferencia.py`; `/medir-modelo` se mexe em chance |
| fonte de dados nova | cuidado com bloqueio (cota, pausa no 403/429); aviso [AVISO] no log; nada de chave no código |
| regra do vigia | teste em `test_vigia.py` |

## Antes do push

- [ ] Enxugar: o que ficou sem uso saiu (código, campo, arquivo, CSS). O `vulture` e o
      `npm run orfaos` reprovam o que sobrar (código, export, CSS).
- [ ] Checagens do CLAUDE.md (back e front) e o `/ensaio` com dados de
      produção — o app inteiro, não só a peça nova.
- [ ] Mudança de risco (banco, conferência, banca, gerador, migração):
      `/code-review`.
- [ ] README/CLAUDE.md atualizados se mudou um combinado ou o jeito de rodar.
