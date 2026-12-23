---
name: layout
description: Valida o layout do Futebol Gols com os dados de produção antes de subir qualquer mudança de tela (CSS, componentes de aba, card, menu). Use sempre que mexer em aparência ou estrutura visual do front, ou quando o dono disser que algo "ficou quebrado/feio".
---

# Layout: olhar de verdade, com dado de verdade

Foi assim que mudanças chegaram quebradas ao dono: validadas com os 6 jogos da
amostra, por medida (sem estouro lateral) e por teste de fumaça (a aba abre),
nunca olhando a tela com 1200 jogos, nomes longos e tabelas de 100 linhas.
Medida passa com tela feia; o e2e só prova que a aba abre.

## Processo

1. **Ramo à parte**: `git checkout -b layout-<assunto>`. Mudança visual só vai
   para o `master` depois do ok do dono, que vê as imagens antes.
2. Cópia do banco e das abas (em qualquer pasta temporária):
   `mkdir -p <pasta> && cp -r historico.db dados <pasta>/`
   (da raiz, com a central parada ou entre duas atualizações)
3. De `front/`: `npm run build` e
   `node scripts/fotos.mjs <pasta> <saida> [abas] [larguras]`
   (tudo por padrão: 6 telas × 390, 1440, 1920 e 2560 px; Jogos também com um
   jogo escolhido, que abre o painel). O app tem **dois temas** (escuro e claro,
   `light-dark()` em `estilos/tokens.css`): rode também com `TEMA=claro` e olhe
   as fotos `-claro` — cor nova entra sempre como token com os dois valores. Ele serve o app com os dados de verdade, tira as fotos
   (a página inteira, até 3200 px de altura) e confere sozinho: rolagem
   lateral, texto cortado, cards se sobrepondo e colunas do mosaico muito
   desiguais.
4. **Olhar cada imagem com o olho crítico** (a conferência automática não
   substitui isto). Para cada uma:
   - buraco ou vazio grande sem motivo (coluna que acaba bem antes das outras);
   - texto cortado, quebrado no meio da palavra ou sobreposto;
   - número ou título grande demais para a coluna;
   - desalinhamento entre cards vizinhos; alturas que não combinam;
   - tabela cortada (a rolagem lateral esconde coluna: ver se a última aparece);
   - cor sem contraste, ou cor que não quer dizer nada;
   - o celular (390 px): nada estoura, nada fica minúsculo.
   Compare com a foto de antes quando for mudança de aparência.
5. Achou algo: corrija, tire as fotos de novo e olhe de novo. Só então siga.
6. Passou `npm run lint`/`biome check`, `tsc --noEmit`, `npm test`, `npm run build`
   e `npm run e2e`: mostre ao dono as imagens que mais importam (uma por aba,
   no tamanho dele: 2560) e **espere o ok** antes do merge no `master`.

## Armadilhas já vistas

- O painel do navegador da sessão dá screenshots de 800×450: não serve para
  julgar layout. Use `scripts/fotos.mjs` (Playwright, tamanho real).
- Navegar para o mesmo endereço com `#aba` não recarrega a página: a tela
  antiga continua. Recarregue de verdade.
- Escudos vêm da internet: nas fotos viram um círculo (o script faz isto).
- `columns:` (CSS) deixa uma coluna vazia quando um item alto não quebra; para
  cards de alturas diferentes use o `Mosaico` (componentes/Mosaico.tsx), que
  põe cada card na coluna mais curta. Tabela larga dentro de coluna estreita
  vira rolagem lateral e esconde a última coluna.
- Python no Windows grava CRLF: rode `npx biome check --write src` antes do
  commit (o hook do push barra com o Biome).
