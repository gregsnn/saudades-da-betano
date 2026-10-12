# Futebol Gols — como trabalhar neste projeto

Lido por toda sessão do Claude Code neste repositório (inclusive a rotina do
relatório diário na nuvem). O README explica o projeto; aqui ficam os
combinados de como mexer nele.

## O dono e a conversa

- Brasileiro, entende de futebol e de probabilidade; não é programador de
  ofício. Responder em **português**, direto, com números e leitura de jogo.
- Bilhetes e banca são **pontos**, para medir o modelo — nunca conselho de
  aposta (apostas estão proibidas no Brasil).
- Só mercados que as casas vendem, com o nome da casa ("Total de Gols",
  "Chance Dupla"); mercado exótico fica só na conferência.

## Onde roda

- **Nada roda no PC.** Pipeline no GitHub Actions (Atualizar 2 em 2 h, Ao vivo
  30 em 30 min, disparados pelo cron-job.org), estado no ramo `dados`
  (`historico.db` + `dados/*.json`), servidor e tela no Render
  (https://futebol-gols.onrender.com, `/saude` público).
- A cópia de trabalho na raiz (`dados/`, `historico.db`, `cache/`) é só para
  analisar: `git fetch origin dados && git archive origin/dados ... | tar -x`.
- **A rotina do relatório diário só lê**: nunca commit/push em `master` nem em
  `dados`; a única escrita é `relatorios/AAAA-MM-DD.md` no ramo `relatorios`.
- **As outras rotinas na nuvem** (desde 07/10/2026) seguem a mesma regra e
  gravam no ramo `relatorios`: Pesquisador (`pesquisas/`, só propõe), Triagem
  (`triagem/`; pode consertar só no ramo `dependabot/*` do próprio PR) e
  Mecânico (`diagnosticos/`; fase 1, só diagnostica).

## Combinados de código

- `back/` (Python) e `front/` (React + TS). Camadas do back, cada uma só usa
  as de baixo (o `lint-imports` reprova):
  `pipeline|servidor > coleta|saida > casos > banco > modelo|fontes > nucleo`.
- `modelo/` só calcula: sem banco, arquivo nem relógio. Quem lê e grava é
  `casos/`. O SQLite só passa por `banco/`.
- **Regras só no Python** (conferência ao vivo, rótulos, níveis, estado dos
  bilhetes); a tela só desenha o que o servidor manda.
- Nomes em português (campos de dados como `home_win` ficam: são o contrato).
  Sem `print` nas camadas (logging). Arquivo com mais de ~500 linhas vira
  pacote; função que não cabe numa tela vira etapas.
- Banco: estrutura muda **só por migração numerada** (`banco/migracoes/`, um módulo por tema e a lista `MIGRACOES` no `__init__`);
  passo que já rodou nunca muda. Campo novo no bilhete pede coluna nova.
- **Conferência por jogo, não por id** (`fontes/identidade_do_jogo.py`,
  `casos/identidade.py`, tabela `jogos_fontes`): placar = football-data.org,
  FotMob, planilha, Flashscore (nessa ordem); estatísticas = FotMob,
  Flashscore, planilha. Fonte nova entra na lista de precedência e no
  `fonte_do_id`; fontes que discordam no placar viram aviso do vigia.
- Contrato back × tela: `saida/contrato/` (pydantic) → `ferramentas/contrato.py`
  → `npm run contrato` (TS + zod). Mudou campo, roda os dois.
- Tela: CSS modules com `@layer`, toda cor é token, sem `!important`;
  componentes não buscam dados; `util/` sem React.
- **Travas de tamanho** (reprovam no push e na CI): arquivo com mais de 500
  linhas (`back/tests/test_tamanho_dos_arquivos.py`, `front/scripts/tamanho-dos-arquivos.mjs`;
  os que já passavam ficam numa lista e não podem crescer), função com
  complexidade acima de 15 no back (ruff C901/PLR0915) e de 20 no front
  (Biome), duplicação acima de 0,5% (jscpd, `front/.jscpd.json`) e as
  camadas do front (`front/biome.jsonc`: `abas > componentes > ui > util`).
- **Enxugar sempre**: ao acrescentar, tirar o que ficou sem uso; o banco sobe
  para o GitHub a cada 2 h (o GitHub recusa arquivo de mais de 100 MB).

## Antes de subir (sessões interativas)

1. **Back** (de `back/`): `python -m ruff check .`, `python -m mypy`,
   `lint-imports`, `python -m vulture` (código sem uso), `python -m pytest -q --cov`. O hook do push confere de novo
   (e barra linha com cara de chave ou token, e o `.env`).
2. **Front** (de `front/`): `npm run lint`, `npm run orfaos` (knip + CSS sem uso), `npm run limites` (arquivo >500 linhas, duplicação), `npm test`, `npm run build`; se
   mexeu em tela, `npm run e2e` (e `npm run lighthouse`/`orcamento` se pesou).
3. **Ensaio com os dados de produção**: `python ferramentas/ensaio.py <pasta com
   o ramo dados>`. Não é só a peça mexida: o app inteiro com dados de verdade.
   Coisa nova (aba, rota, arquivo, tabela) ganha etapa no ensaio e regra no
   vigia (`ferramentas/vigia.py`).
4. Commit em português, explicando o porquê; push no `master` (o dono
   autorizou commit e push nas sessões com ele). Não usar `git stash`; não há
   `gh` CLI.

## Jeito de trabalhar

- **Reaproveitar antes de escrever**: antes de código novo, procurar o que já
  existe no projeto, na biblioteca padrão do Python e no próprio navegador
  (um `<input type="date">` antes de uma biblioteca de calendário).
  Dependência nova só quando economiza muito mais do que custa, e com versão
  fixa. A menor mudança que resolve é a melhor.
- **Mudança grande** (mais de um módulo, regra do modelo, formato de dado,
  tela nova): mostrar o plano em poucas linhas e esperar o ok antes de codar.
  Correção pequena e óbvia segue direto.
- **Mudança de risco** (banco, conferência, banca, gerador de bilhetes,
  migração): rodar `/code-review` antes do push.
- **Mudança no modelo**: só com medida (backtest ou produção, fora da amostra)
  e subindo `MODEL_VERSION`.
- Refatoração prova que não muda nada: código velho (um `git worktree` do
  commit anterior) e novo sobre a mesma cópia do banco, saídas comparadas.
- Uma sessão por assunto; o que fica para depois vai para a memória com data.
  Na barra lateral: **Dia a dia** (relatório, bilhete, perguntas; sem mudança
  grande), **Mudanças** (uma sessão por mudança, com o assunto no nome; acaba
  quando sobe) e o pacote de investigação da vez (ex.: **Pacote 09/10**, uma
  sessão por tema). Assunto novo no meio de outro vai para a memória ou para
  outra sessão.
- Duas sessões ao mesmo tempo: só uma trabalha na pasta principal; a outra
  usa uma worktree própria (o app cria) — em 07/10 uma sessão deixou o build
  quebrado no meio do trabalho e travou o push da outra.
- "Pronto" só com a saída da checagem na mão (teste, build, Lighthouse,
  ensaio), nunca de memória.
- Segredos (chaves, tokens, senhas) **nunca** passam pela conversa nem pelo
  código: ficam nos secrets do GitHub, no Render ou no cron-job.org. O `.env`
  não se lê nem se versiona.

## Lições que já custaram caro

- `pytest | tail` num `&&` engole a falha (o código do pipe é o do `tail`):
  conferir o código de saída de verdade (`pytest -q >/dev/null && ...`).
- Antes de mudar o formato que uma função devolve, `grep` em todos os
  chamadores.
- Heredoc/sed com `\n`, `\b` ou `\` em código: o escape sai errado. Para
  trecho com barra invertida ou de várias linhas, usar o editor de arquivos.
- Migração que converte dado: comparar com o que o gerador/tipo pode produzir,
  não só com o que o banco tem hoje (o `roteiro` de 01/10 barrou os bilhetes).
- Windows: o `core.autocrlf` tirava arquivos com CRLF e o Biome reprovava;
  desde 07/10 o `.gitattributes` força LF em tudo (se ainda aparecer, `sed -i
  's/\r$//'` no arquivo); caminho longo no `node_modules` pede `rmdir \\?\<caminho>`;
  `node_modules` ligado por junção numa worktree **nunca** se apaga com
  remoção recursiva — desfazer a junção antes.
- Dado de produção engana teste feito à mão: o ensaio existe por isso.

## Comandos prontos (`.claude/skills/`)

- `/relatorio` — traz e resume o relatório diário do ramo `relatorios`.
- `/bilhete` — monta um bilhete à mão (candidatos, chances, grava no dia do
  primeiro jogo, sobe).
- `/ensaio` — roda o ensaio sobre uma cópia nova do ramo `dados`.
- `/auditoria` — refaz do zero as contas dos bilhetes (chance, conferência,
  banca, selos) com os dados de produção.
- `/layout` — fotos da tela com dados de produção, nos dois temas, antes de
  subir mudança visual.
- `/revisar-tela` — olhar crítico do front: regras de interface (cópia fixa
  das da Vercel) sobre o código e a leitura de cada aba nas fotos.
- `/coisa-nova` — o que toda aba, rota, tabela, campo ou mercado novo pede
  (migração, contrato, ensaio, vigia, testes); no plano e antes do push.
- `/medir-modelo` — hipótese, backtest fora da amostra, versão nova; antes de
  mexer em chance.
