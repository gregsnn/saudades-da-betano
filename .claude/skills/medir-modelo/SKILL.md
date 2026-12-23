---
name: medir-modelo
description: Roteiro para medir e mudar o modelo do Futebol Gols sem se enganar — hipótese, backtest fora da amostra, comparação com a versão atual, MODEL_VERSION e acompanhamento em produção. Use antes de qualquer mudança em back/modelo/ que mexa em chance (encolhimento, pesos, ajustes, mercados novos) e quando o dono pedir para "testar uma ideia do modelo".
---

# Medir o modelo

Foi assim que a v9 saiu certa (30/09–02/10/2026): o encolhimento escolhido
numa metade dos jogos e testado na outra. Sem isso, o número "bom" do
backtest é sorte de amostra.

## 1. A pergunta, antes do código

Escreva em uma frase: o que muda, em qual mercado, e qual número deve
melhorar (log loss, Brier, exagero do desvio, calibração de uma faixa).
Diga também o que **não** pode piorar (os mercados principais: vitória,
mais de 2.5, ambas marcam).

## 2. Backtest fora da amostra

- Base: `ferramentas/backtest.py` — cada jogo previsto só com o que se
  sabia antes dele (sem olhar o futuro). Ferramentas prontas para copiar o
  jeito: `medir_desvio.py`, `backtest_na_liga.py` (jogo de liga), `backtest_arbitro.py`, `backtest_xg_bsd.py`.
- **Escolha numa metade, teste na outra** (por data: a primeira metade
  escolhe o parâmetro, a segunda mede). Varredura de parâmetro na amostra
  inteira não vale como prova.
- Compare sempre com a versão atual nos **mesmos jogos**: log loss, Brier
  e, por faixa de chance, previsto × aconteceu com o erro padrão.
- Diferença menor que o erro padrão = empate; empate não muda o modelo.

## 3. Produção confirma

- Se produção já tem amostra (tabela `previsoes`, coluna `versao`), meça
  também lá, separando por versão — nunca misture versões na mesma conta.
- Mudança aplicada no meio de uma pausa de coleta mistura amostras: combine
  a data com o dono.

## 4. Aplicar

- Suba `MODEL_VERSION` (`modelo/modelo_de_gols/previsoes.py`) e registre no
  commit o número medido (antes → depois, quantos jogos, fora da amostra).
- Atualize o prompt da rotina do relatório diário se ela acompanha o número
  (ex.: a seção "A v9").
- Teste novo em `back/tests/` para o cálculo; `/ensaio` antes de subir.
- Combine com o dono quando reler em produção (memória com data).

## Armadilhas

- Jogo de seleção, copa e liga nova têm pouca história: meça à parte.
- Selo/família "acima" com poucos casos pode ser sorte: use a chance exata
  (`ferramentas/auditoria_bilhetes.py`), não só o z.
- `modelo/` só calcula: nada de banco, arquivo ou relógio lá dentro.
