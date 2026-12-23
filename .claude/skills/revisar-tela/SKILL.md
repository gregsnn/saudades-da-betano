---
name: revisar-tela
description: Revisão crítica do front do Futebol Gols — regras de interface (as da Vercel, guardadas aqui numa versão fixa) sobre o código e a leitura de cada tela nas fotos com dados de produção. Use quando o dono pedir "olhar crítico", "revisar o design/UX/acessibilidade", ou antes de uma mudança grande de tela.
---

# Revisar a tela

Duas camadas: **defeito** (regra quebrada, com arquivo:linha) e **leitura**
(o que a tela deveria mostrar diferente). A primeira é checklist; a segunda
precisa da pergunta de cada tela.

## 1. Regras sobre o código

As regras ficam em `regras-vercel.md`, nesta pasta: cópia de
vercel-labs/web-interface-guidelines, commit 434b7f9 (07/10/2026). **Não
baixar de novo a cada uso** — o original busca a versão do dia na internet;
aqui só muda quando alguém atualizar o arquivo e o commit de propósito.

Aplique sobre `front/src` (componentes, abas, ui, estilos) com estes ajustes
ao nosso caso:
- Textos em português: **não** vale "Title Case" nem as regras de copy em
  inglês; vale o resto (voz ativa, botão que diz o que faz, erro com o que
  fazer, "…" em vez de "...", números em algarismo).
- Sem servidor renderizando React: as regras de hidratação não se aplicam.
- Estado na URL: as abas e o jogo escolhido já vão no `#`; filtros só se o
  dono quiser compartilhar o link.
- Toda cor é token (`estilos/tokens.css`) com os dois temas; contraste mínimo
  4,5 (o Lighthouse da CI reprova abaixo).

Saída: agrupada por arquivo, `arquivo:linha - problema`, curta.

## 2. Leitura de cada tela

1. Fotos com dados de produção, nos dois temas, pelo `/layout`
   (`node scripts/fotos.mjs`), larguras 390 e 2560 no mínimo.
2. Para cada aba, a pergunta de 2 segundos (combine com o dono se mudar):
   - **Jogos**: qual jogo tem chance alta, de quê, e a que horas?
   - **Ao vivo**: o que está rolando e como estão os bilhetes agora?
   - **Bilhetes**: bateu ou caiu, quanto falta, e como vai o dia?
   - **Já aconteceram** (Placares, Errou ou deu azar?, Acerto do modelo): o modelo acertou o que prometeu?
3. Olhe cada foto contra a pergunta: o que chama o olho primeiro, o que sobra
   (ruído, repetição, enfeite), o que falta, o que confunde (cor que não quer
   dizer nada, rótulo ambíguo), e se o bilhete lembra o "criar aposta" das casas.
4. Use o plugin Design (`design-critique`, `accessibility-review`) se estiver
   ligado na sessão, como segunda opinião — não como quem decide.

## 3. Entrega

Uma lista em ordem de importância: **o que**, **por quê** (qual pergunta da
tela fica pior), **como** (a mudança, pequena) e uma foto do trecho. Separe
"defeito" de "gosto". Nada muda sem o ok do dono; mudança aprovada segue o
`/layout` (ramo à parte, fotos antes/depois).
