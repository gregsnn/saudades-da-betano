# Futebol Gols — football-data.org + FotMob + Python

Coleta os jogos encerrados das ligas escolhidas, calcula a força de cada
time e gera um painel com a chance de cada mercado nos próximos jogos,
conferindo depois o que o modelo acertou.

## Onde fica cada coisa

```
back/          o Python: busca os jogos, calcula as chances, guarda no
               banco e serve a tela (tudo que roda no GitHub e no Render)
front/         a tela: React + TypeScript, compilada pelo Vite
.github/       o que roda sozinho no GitHub: o pipeline de 2 em 2 horas, o
               dos bilhetes ao vivo e os testes a cada envio
render.yaml    o servidor publicado (Render): o back servindo a tela
```

Nada roda no PC. O pipeline roda no **GitHub Actions** e guarda o resultado
no ramo `dados` do repositório; o servidor no **Render** lê de lá e entrega
a tela. As pastas que aparecem na raiz quando alguém roda algo localmente
(`dados/`, `historico.db`, `cache/`) são só cópias de trabalho, fora do
Git.

Dentro do `back/`, as camadas (cada uma só usa as de baixo; o
`lint-imports` reprova o contrário):

```
pipeline/  servidor/     quem roda: o pipeline e o servidor
coleta/    saida/        juntar as fontes / gravar os dados de cada aba
casos/                   os casos de uso: juntam banco, arquivos e modelo
banco/                   a única porta do SQLite
modelo/    fontes/       o cálculo / quem fala com o mundo lá fora
nucleo/                  o que não depende de nada: opções, Poisson, força
```

e, ao lado: `tests/` (os testes), `ferramentas/` (backtests e scripts de
manutenção), `config/` (as ligas de cada fonte) e `bilhetes/` (os feitos à
mão). Nos trechos abaixo, caminho de Python (`modelo/...`, `servidor/...`)
é dentro do `back/`, e caminho da tela (`src/...`), dentro do `front/`.

## Instalação

Python 3.11 ou mais recente.

```
python -m venv .venv
.venv\Scripts\activate        # Windows
source .venv/bin/activate     # Linux / macOS

pip install -r back/requirements.txt
cd front && npm ci
```

## Configuração

Crie uma conta na football-data.org e copie a sua chave.

Para usar um arquivo local, copie `.env.example` para `.env` e substitua o
valor de `FOOTBALL_DATA_API_KEY`. O arquivo `.env` nao deve ser versionado.

```
set FOOTBALL_DATA_API_KEY=SUA_CHAVE      # Windows CMD
$env:FOOTBALL_DATA_API_KEY="SUA_CHAVE"   # PowerShell
export FOOTBALL_DATA_API_KEY=SUA_CHAVE   # Linux / macOS
```

As demais variáveis são opcionais — veja `.env.example`. A temporada padrão
é `FOOTBALL_DATA_SEASON` (os nomes antigos `API_FOOTBALL_KEY` e
`API_FOOTBALL_SEASON` ainda funcionam, mas são de outra API e confundem).

## Escolher as ligas

Edite `back/config/ligas_football_data.txt`. O formato é `CODIGO:TEMPORADA`, um por linha:

```
PL:2026     # Premier League (temporada 2026/27)
BSA:2026    # Brasileirão Série A (ano civil 2026)
```

Use o **código** da football-data.org, não o ID numérico de outras APIs —
`39` ou `140` (API-Football) devolvem 404 aqui. O plano Free cobre 13
competições:

| Código | Competição | Código | Competição |
|---|---|---|---|
| Código | Competição | Em uso |
|---|---|---|
| `PL` | Premier League (Inglaterra) | sim |
| `ELC` | Championship (Inglaterra) | sim |
| `PD` | La Liga (Espanha) | sim |
| `SA` | Serie A (Itália) | sim |
| `BL1` | Bundesliga (Alemanha) | sim |
| `FL1` | Ligue 1 (França) | sim |
| `DED` | Eredivisie (Holanda) | sim |
| `PPL` | Primeira Liga (Portugal) | sim |
| `BSA` | Brasileirão Série A | sim |
| `CL` | Champions League | sim |
| `CLI` | Copa Libertadores | sim |
| `EC` / `WC` | Eurocopa / Copa do Mundo | sim |

**As 13 estão ligadas.** Para os torneios continentais, o modelo resolve o
problema de o mesmo time aparecer em duas competições: a força vem da linha
com mais jogos — quase sempre o campeonato nacional — e o ambiente de gols
vem da competição onde o jogo acontece.

Força é sempre relativa à própria liga: 1.30 de ataque na Eredivisie e 1.30
na Premier League não valem a mesma coisa. Na Champions, um **fator por
liga** traz as duas para a mesma régua (ver *Força entre ligas*, abaixo).
Onde não há fator — Libertadores, cujos adversários dos brasileiros quase
nunca estão na base — segue o limite de antes. Nos dois casos o jogo entra
com a **confiança rebaixada um degrau** e o card avisa que são times de
campeonatos diferentes, e se o fator entrou.

**Não há Ásia, Oceania, MLS, México, Argentina, Turquia nem Série B nesta
chave.** As competições dessas 25 áreas voltam vazias, e pedir MLS ou
A-League diretamente devolve `403 - restricted`. Elas existem na
football-data, mas só em plano pago. O script avisa na leitura do arquivo
quando o código não está na lista coberta. A **Série B** (e o que mais for
posto em `config/ligas_fotmob.txt`) vem da terceira fonte, o FotMob: ver *A
terceira fonte: FotMob*.

Informe sempre a temporada. Ligas europeias usam o ano de início da temporada;
ligas de calendário civil usam o ano corrente. Uma variável única para as duas
coisas erra metade dos casos entre janeiro e julho.

## Rodar

Sozinho, no GitHub (seção **Automatizar**). Para testar uma mudança antes de
enviar, da raiz do projeto:

```
.venv\Scripts\python.exe back\atualizar.py
```

Grava os dados do painel em `dados/` (um JSON por aba) e as previsões no
`historico.db`, na raiz. Quem mostra é o servidor (seção **Servidor e tela
nova**), no Render.

Até 26/09/2026 o pipeline também montava o `jogos.html`, um arquivo único
com tudo embutido. Saiu quando a tela nova (hoje `front/`) passou a cobrir as seis
abas.

## O painel dos jogos

A aba Jogos é a porta de entrada: um card por jogo, **fechado por padrão**.
Fechado ele mostra uma linha — times, gols esperados e a leitura mais forte —
e abre no clique para o conteúdo inteiro: o confronto à esquerda, as chances
no meio e a leitura à direita. Com 90 jogos, manter tudo aberto seriam mais
de vinte mil pixels de rolagem.

Há **busca por time** ao lado dos filtros, sem acento e sem caixa: digitar
`sao paulo` acha `São Paulo`.

O filtro de dia abre em **Próximos 3 dias** (hoje, amanhã e depois), e os
chips *Hoje*, *Próximos 7 dias* e *Tudo o que já tem data* mudam o recorte.
Só aparecem os recortes que têm jogo; em parada de seleção, quando as ligas
ficam duas semanas sem jogar, o filtro abre sozinho no primeiro que tiver.

Os jogos futuros vêm do **calendário da temporada**, na mesma requisição que
traz o histórico. O endpoint global `/matches` ignora o `dateTo` neste plano
— peça a janela que pedir, ele devolve só o dia de hoje. O da competição
devolve a temporada inteira, encerrados e futuros, o que dá o calendário de
graça e ainda economiza uma requisição. `UPCOMING_DAYS` (padrão 21) define
até onde o painel enxerga.

Também dá para filtrar por campeonato e ordenar por horário, por gols
esperados, por chance de over ou de os dois times marcarem.

Cada card traz os gols esperados de cada lado, a barra de vitória/empate/
derrota, as linhas de over, ambos marcam, cada time marcar e cada time passar
em branco, os três placares mais prováveis e o tamanho da amostra que sustenta
tudo isso.

### Colocação e forma recente

Embaixo do nome de cada time, a colocação dele na tabela do campeonato e os
últimos 5 resultados, em quadradinhos coloridos (verde = vitória, amarelo =
empate, vermelho = derrota), do mais antigo para o mais recente — sempre da
esquerda para a direita, como uma linha do tempo. A colocação fica do lado
de fora, perto do nome ("em casa · 1º" no mandante, "11º · visitante" no
visitante), com "casa"/"fora" mais perto do centro do card nos dois lados. É
contexto puro — não entra em nenhuma conta de gol esperado nem de
probabilidade, só responde "como esse time está chegando nesse jogo?".

A colocação usa só a temporada mais recente de cada liga (a passada tem
outro elenco, não diz nada sobre agora), com o desempate clássico (pontos,
depois saldo de gols, depois gols pró) — não é a tabela oficial de cada
campeonato, que às vezes usa confronto direto ou desconta ponto por punição.

**Passar o mouse em cima de cada quadradinho** mostra o jogo inteiro: contra
quem foi, o placar, dentro ou fora de casa, e a colocação atual do
adversário. É o que separa "venceu" de "venceu o líder" ou "venceu o
lanterna" — o modelo já corrige por força do adversário por dentro (ver
"Força por máxima verossimilhança"), mas isso é a mesma ideia, só que visível
sem precisar confiar às cegas no número de baixo.

**Embaixo dos quadradinhos**, uma linha resume duas coisas de uma vez:
"Invicto há 9 jogos · saldo +7" ou "4 jogos sem vencer · saldo −6". A
sequência (invicto/sem vencer) conta pra trás sem limite de 5 — pode ser
maior que os pontinhos mostrados, porque é um fato sobre o time, não sobre
quantos pontinhos cabem na tela. O saldo de gols, ao contrário, é só da
janela dos 5 mostrados — dá pra ver se as vitórias foram de goleada ou no
sufoco, o que o V/E/D sozinho não distingue.

Os últimos 5 jogos, ao contrário, **não** cortam na fronteira de temporada:
um time com 2 jogos na temporada nova ainda é, em boa parte, o time da
temporada passada, e cortar ali deixaria a forma incompleta bem quando mais
importa (início de temporada). Código em `modelo/classificacao.py`.

### A leitura, não só o número

Uma probabilidade sozinha não diz se o jogo é oportunidade ou rotina: 55% de
over 2.5 é banal numa liga que entrega 54% e é muito numa que entrega 40%. Por
isso cada linha do card mostra **quantos pontos percentuais ela está acima ou
abaixo do que aquela liga entrega de fato** — a média vem dos jogos reais da
temporada, não de estimativa.

Em cima disso vêm três coisas:

- **A etiqueta** — *tende a sair gol*, *tende a travar* ou *dentro do padrão
  da liga* — decidida pelo desvio do over 2.5, não pelo número absoluto.
- **A confiança** (alta, média, baixa), que sai do tamanho da amostra no
  mando. Desvio grande com confiança baixa é palpite, não leitura.
- **O porquê**, em frases com o dado na mão: *Flamengo sofre 0.7 por jogo em
  casa, 39% abaixo da liga*. Só entra o que destoa em 25% ou mais.

A ordenação padrão é por **maior desvio do padrão da liga**, com os jogos de
confiança baixa empurrados para baixo. É a lista de onde há o que olhar, em
vez da lista de quem tem o número mais alto.

### De onde saem as probabilidades

O modelo é Poisson alimentado pelas forças da tabela de times:

```
gols esperados do mandante = força de ataque em casa (A)
                           × força de defesa fora (B)
                           × média de gols do mandante na liga
```

Com os dois números, a distribuição de placares dá o resto — over, BTTS,
cada time marcar, não sofrer, 1X2 e o placar exato. As colunas `*_strength`
da tabela de times são exatamente o insumo dessa conta.

Times com poucos jogos têm a força puxada para a média da liga (*shrinkage*,
`SHRINK_K` no `.env`, padrão 8). Com 4 rodadas, a diferença entre dois times
ainda é quase sorteio, e sem isso a previsão exagera.

`SHRINK_K` e `HALF_LIFE_DAYS` eram "escolhidos a olho" — até serem calibrados
por busca em grade no log loss (7.286 jogos, metade treino/metade teste,
nunca vazando futuro). A meia-vida não mostrou sinal: a grade inteira ficou
dentro de 1% de si mesma, então 365 continua. O encolhimento sim, de forma
consistente em toda a grade — 8 bate 6 isolado, **+0,22% de log loss** no
teste nunca visto. Pequeno, mas real, e felizmente já era quase ótimo.

### Quantas temporadas entram

A base não é só a temporada corrente. `SEASONS_BACK` (padrão 2) manda buscar
também as anteriores, e cada jogo entra com um **peso que decai com a idade**:
meia-vida de `HALF_LIFE_DAYS` dias (padrão 365). Um jogo de ontem vale 1, um
de um ano atrás vale 0.5, um de dois anos vale 0.25.

Isso muda o patamar. Em setembro, um time europeu tem 2 jogos em casa nesta
temporada — com as duas anteriores, passa a ter 36 jogos que pesam como 18.
A tabela de times guarda os dois números: `games` é a contagem real e `games_eff` é
quanto ela pesa de fato. A confiança do painel usa o segundo.

Meia-vida curta anula o ganho: com 60 dias, um jogo da temporada passada pesa
0.0002 e buscar o histórico não serviria para nada. Por isso o padrão é um
ano, na linha do que a literatura de Dixon-Coles usa.

Temporadas encerradas vão para `cache/football_data/` e não gastam cota de novo - inclusive
quando a resposta é 404: torneio de seleção (Copa do Mundo, Eurocopa) só
acontece de 4 em 4 anos, e sem cachear o 404 `SEASONS_BACK` fazia toda
execução pagar de novo a mesma requisição fadada a falhar (4 das ~17 de cada
rodada, até isso ser corrigido). Medido depois do fix: **13 requisições**
por execução, com o cache de temporada passada já aquecido.

### Força por máxima verossimilhança

A razão simples acima (gols do time / média da liga) não corrige por força
do adversário: um time que fez 2 gols/jogo contra os piores times da liga
parece igual a um que fez 2 gols/jogo contra os melhores. Onde a amostra da
liga sustenta, a força de ataque e defesa passa a vir de um ajuste conjunto
por máxima verossimilhança — o método clássico de Dixon-Coles — que estima
todos os times ao mesmo tempo, maximizando a verossimilhança de todos os
placares observados. Isso dá menos crédito a quem só bateu time fraco.

Não tem vantagem de casa própria: ela já vem de fora, na média separada de
gols em casa e fora que o resto do modelo já calcula — somar as duas
contaria a vantagem de casa em dobro. Também não separa ataque/defesa por
mando (um único par por time, não quatro): foi o que testou bem, e com menos
jogo por time, menos parâmetro para ajustar é mais segurança, não menos.
Reajusta do zero a cada execução — o pipeline já roda uma vez por dia, então
cada execução já é, por si, um reajuste novo.

Medido contra a razão simples em walk-forward, log loss do 1X2, reajustando
a cada 30 dias, só nos jogos que os dois modelos previram (10 ligas com
amostra confiável; a 11ª, Copa Libertadores, tinha só 12 jogos em comum e
foi descartada por amostra pequena demais para confiar):

| liga | ganho de log loss |
|---|---|
| Serie A | +1,60% |
| Primeira Liga | +1,57% |
| Bundesliga | +1,25% |
| Ligue 1 | +1,10% |
| Brasileirão | +0,98% |
| Premier League | +0,77% |
| Championship | +0,45% |
| Primera Division | +0,47% |
| Champions League | +0,51% |
| Eredivisie | **−0,55%** |

Ganhou em 9 de 10. Só a Eredivisie perdeu, e por pouco — fica registrado sem
esconder, é a informação tão válida quanto as nove que ganharam.

Onde a liga não tem amostra suficiente (menos de 60 jogos ou menos de 6
times — divisão pequena, ou pouco histórico coletado ainda), o ajuste
simplesmente não acontece e a razão simples de sempre continua valendo.
Nunca fica sem número. Precisa de `scipy`. Código em `nucleo/forca_mle.py`.

### Força entre ligas

A força de cada time é medida dentro da liga dele. Na Champions isso
compara números de réguas diferentes: o líder da Eredivisie e o quarto da
Premier League podem ter a mesma força "1,30", e não são a mesma coisa.

O fator de liga é estimado nos jogos em que times de ligas nacionais
diferentes já se enfrentaram na Champions. Cada jogo entra com os gols
esperados que o modelo daria sem o fator e com o placar que saiu. A
pergunta é por quanto multiplicar o favoritismo de cada liga para esses
placares ficarem mais prováveis: máxima verossimilhança, como no ajuste dos
times, só que com uma liga no lugar de cada time. É **um número por liga**,
e não ataque e defesa separados, porque a amostra é de cerca de 100 jogos
cruzados por temporada. Com regularização forte (ridge 10), o fator só se
afasta de 1,00 quando os placares insistem.

O fator mexe só na **diferença** entre os dois lambdas e preserva a soma, o
mesmo princípio do ajuste por chute a gol. O total de gols esperado não
muda.

Medido em walk-forward nos 175 jogos cruzados da Champions de 2024/25 e
2025/26 (cada jogo previsto só com o que se sabia na véspera, e o fator
ajustado só com os jogos cruzados anteriores):

| métrica | sem fator | com fator | ganho | IC 90% |
|---|---|---|---|---|
| 1X2, log loss | 1,0029 | 0,9786 | +2,4% | [−0,9%, +5,7%] |
| 1X2, Brier | 0,6020 | 0,5823 | +3,3% | [−0,8%, +7,3%] |
| ambas marcam | 0,6895 | 0,6793 | +1,5% | [+0,2%, +2,8%] |
| mais de 2.5 | igual, por construção | | | |

Com essas duas temporadas, a melhora no 1X2 era provável, não provada (o
intervalo cruzava o zero).

**Remedido com cinco temporadas e as três copas europeias** (FotMob,
`ferramentas/backtest_fator_copas.py`, 775 jogos cruzados de Champions,
Europa League e Conference League, 11 ligas nacionais):

| jogos cruzados | fator ajustado só na Champions | fator ajustado nas três copas |
|---|---|---|
| Champions (412) | +3,9% [+1,4%, +6,5%] | **+5,2% [+2,7%, +7,9%]** |
| Europa League (277) | +5,5% [+2,6%, +8,4%] | **+7,8% [+4,5%, +11,1%]** |
| Conference League (86) | +3,8% [−1,5%, +9,3%] | +3,2% [−3,5%, +9,9%] |
| **todas (775)** | +4,5% [+2,7%, +6,3%] | **+6,0% [+4,0%, +8,0%]** |

(log loss do 1X2, ganho sobre não usar fator nenhum.) Agora provado, e
ajustado com os jogos das três copas, que é como o pipeline faz. O ganho
de +1,5% no "ambas marcam" das duas temporadas **era ruído**: com cinco,
−0,1% [−0,9%, +0,7%]. Aplicar o fator nos dois
lambdas sem preservar a soma ganhava o mesmo no 1X2, mas piorava o mais de
2.5 em 0,4%, e ficou de fora.

O fator ao fim do período: Premier League 1,19 · Ligue 1 1,15 · Bundesliga
1,02 · LaLiga 1,01 · Serie A 0,95 · Eredivisie 0,88 · Liga Portugal 0,85.

Entra só nas competições que juntam times de ligas diferentes
(`COMPETICOES_CONTINENTAIS` em `modelo_de_gols.py`: Champions, Europa
League, Conference League, Libertadores, Sul-Americana e Copa do Brasil) e
só quando as duas ligas têm fator. As quatro últimas vêm do FotMob (C em
`config/ligas_fotmob.txt`), com o nome de cada time trocado pelo das nossas ligas,
pelo id do time no FotMob, para ele levar a força da liga nacional dele.

Para a Libertadores e a Sul-Americana, vêm também do FotMob as ligas dos
adversários dos brasileiros: Argentina, Uruguai, Colômbia, Chile, Paraguai
e Equador. O nome dos times delas é traduzido **só pelos nomes das
competições continentais** (o Boca da liga argentina vira o "CA Boca
Juniors" da Libertadores), e não pelos do Brasileirão: um time que caiu
teria o mesmo nome na Série A e na Série B, e a força de Série A poderia
entrar num jogo de Série B. Com isso, Estudiantes x Flamengo pega a liga
argentina de um lado e o Brasileirão do outro, com o fator entre as duas
(hoje, Brasil 1,28 e Argentina 1,20). E as seis ligas entram no painel
também, com os jogos delas. O pipeline estima
o fator com a força de hoje de cada time, e por isso a medição honesta fica
em `ferramentas/backtest_entre_ligas.py`, que anda no tempo. Código em
`nucleo/forca_entre_ligas.py`.

### Liga nacional, não a campanha na competição

Em torneio continental, a força de cada time vem **sempre** da liga
nacional. Antes, o time passava a ser medido pela própria campanha na
Champions quando tinha 8 jogos em casa nela. Na prática isso quase nunca
acontecia: na hora do jogo, a média era de 3,1 jogos em casa, e o limite
só foi atingido em 4 dos 175 jogos cruzados.

Medido em walk-forward nesses 175 jogos, log loss do 1X2:

| regra | 1X2 | mais de 2.5 |
|---|---|---|
| **sempre a liga nacional, com o fator** | **0,9786** | 0,6469 |
| a regra antiga (campanha com 8 jogos em casa) | 0,9800 | 0,6464 |
| mistura pesada pela amostra, n/(n+K), K de 2 a 32 | 0,9793 a 0,9846 | 0,6411 a 0,6452 |
| só a campanha (nos 50 jogos em que ela existia) | 0,9933 | 0,6344 |

Para quem ganha, a campanha nunca ajudou: quanto mais peso ela recebe,
pior o 1X2. Nos gols, a mistura chegou a melhorar o mais de 2.5 entre 0,3%
e 0,9% com essas duas temporadas, com o intervalo cruzando o zero.

**Remedido com cinco temporadas, era ruído.** Com o FotMob (onde o nome do
time é o mesmo na liga e na Champions), foram 336 jogos cruzados de
2021/22 a 2025/26, 99 deles com campanha para misturar. Misturando só o
**total** de gols com o que a campanha indica, mantendo a divisão entre os
times (`ferramentas/backtest_campanha_gols.py`), o mais de 2.5 ficou entre
−1,4% e −0,1% nos jogos com campanha, e o mais de 1.5 e o ambas marcam em
torno de zero, todos com o intervalo cruzando o zero. A campanha fica de
fora também nos gols.

### O mando de campo nas copas

Numa liga, a média de gols do mandante e do visitante mede o mando. Numa
copa, ela mistura o mando com o chaveamento. Na Copa do Brasil as
primeiras fases são na casa do time menor, então a média da própria copa
sai com mando fraco (1,20 gol em casa para cada 1 fora, contra 1,44 nas
ligas dos mesmos times), porque quem joga em casa costuma ser o mais fraco.
O modelo já mede a força dos dois times, então descontava essa diferença
duas vezes e previa 42,9% de vitória do mandante onde saíram 50,7%.

Medido andando no tempo em cinco temporadas
(`ferramentas/backtest_mando_copas.py`), mantendo o nível de gols da copa e
trocando só a divisão entre casa e fora pela das ligas nacionais dos dois
times:

| competição | jogos | 1X2 (log loss) | intervalo de 90% |
|---|---|---|---|
| **Copa do Brasil** | 225 | **+1,5%** | [+0,1%, +2,8%] |
| continentais (Champions, Europa, Conference, Libertadores, Sul-Americana) | 1.511 | +0,1% | [−0,2%, +0,5%] |

Na Copa do Brasil o mando das ligas foi **ligado**
(`COPAS_COM_MANDO_DAS_LIGAS`, modelo `poisson-calibrado-v8`), e a chance
prevista do mandante foi para 47,6%. Nas continentais, com ida e volta, o
mando da própria copa já acertava (47,8% previsto, 47,7% real), e o ganho
ficou no ruído. A Sul-Americana sozinha deu +0,6%, mas Champions, Europa e
Conference deram zero ou negativo, e escolher só a que deu certo seria
ajustar ao acaso. Um fator de mando ajustado nos jogos anteriores de cada
tipo de copa também não mudou nada.

### Seleções: gols esperados pelo Elo

Seleção joga dez vezes por ano, contra adversários de confederações que
quase nunca se cruzam. A força medida em gols, como nos clubes, fica sem
régua comum entre Ásia e América do Sul, e foi assim que o modelo de
clubes deu 37% ao Brasil contra a Austrália. Para seleções, a régua é o
**Elo do eloratings.net**, uma escala só para o mundo inteiro:

    log(gols esperados) = a + b × (Elo dela − Elo do adversário) / 400
                          + h × mando + f × amistoso

Quatro números, ajustados por máxima verossimilhança nos jogos de seleção
desde 2010 (16 mil), com o Elo de **antes** de cada jogo e peso menor para
os antigos. Hoje: 400 pontos de Elo multiplicam os gols por 2,03; jogar em
casa, por 1,20; amistoso, por 0,96.

Medido ano a ano (`ferramentas/backtest_selecoes.py`), cada ano previsto
com os parâmetros ajustados só nos anteriores, contra o mesmo modelo sem o
Elo (só mando e amistoso):

| ano | jogos | 1X2 com Elo | sem Elo | ganho |
|---|---|---|---|---|
| 2021 | 1.133 | 0,800 | 1,038 | +22,9% |
| 2022 | 988 | 0,911 | 1,043 | +12,6% |
| 2023 | 1.059 | 0,853 | 1,051 | +18,8% |
| 2024 | 1.292 | 0,900 | 1,063 | +15,3% |
| 2025 | 1.035 | 0,820 | 1,049 | +21,8% |
| 2026 | 551 | 0,858 | 1,050 | +18,3% |

O mais de 2.5 e o ambas marcam também melhoram em todos os anos. Para
Austrália x Brasil, o modelo teria dito Brasil 46%, empate 28%, Austrália
26% (o de clubes dizia 37% para o Brasil). Terminou 1x1.

Os jogos vêm do FotMob: as linhas com **S** em `config/ligas_fotmob.txt` (`S114
Amistosos de seleções`, Liga das Nações...). Os marcados viram previsão
pelo Elo; os encerrados entram só na conferência, fora das médias de liga
que calibram os clubes. O nome do FotMob casa com a seleção do eloratings
só entre as que têm Elo hoje (sem isso, "Korea Republic" cairia na Coreia
de antes de 1948), com apelidos para os casos conhecidos.

**Onde o jogo é jogado** sai do país do estádio, que a página de cada jogo
no FotMob traz antes da partida: estádio no país do mandante, em casa; no
do visitante, fora; em outro país, **campo neutro** (México x Colômbia em
Baltimore, Vanuatu x Nova Caledônia em Fiji). É uma requisição por jogo,
só para os dos próximos três dias, e o card diz quando é campo neutro. Sem
o estádio, vale a regra de antes: **Copa e Eurocopa** (as da
football-data.org) em campo neutro, menos os anfitriões de cada edição
(`ANFITRIOES` em `modelo/selecoes.py`); o resto, na casa do mandante.
A faixa de incerteza do card usa o erro medido dos gols esperados pelo
Elo: pela variação que sobra além do Poisson nos jogos de 2021 a 2026
(cada ano com os parâmetros ajustados nos anteriores), o gol esperado erra
por um fator de desvio **0,23** (0,15 a 0,29 conforme o ano). Código em `modelo/selecoes.py` e
`fontes/fonte_eloratings.py`.

### O que ele não faz

Não considera escalação, lesão, suspensão, peso do jogo nem troca de técnico.
E não usa odds: o modelo diz a probabilidade estimada, não se ela está acima
da implícita no mercado.

Poisson também trata os dois ataques como independentes, e por isso subestima
um pouco 0-0 e 1-1 — o que empurra o BTTS para cima e o under para baixo. A
correção de Dixon-Coles mexe só nesses quatro placares.

### Primeiro e segundo tempo

O placar do intervalo vem junto no mesmo payload e alimenta uma família de
mercados própria: gol no 1º tempo, over 1.5 no 1º, gol no 2º, gol nos dois
tempos. Não custa requisição nenhuma — o dado já estava sendo baixado e
descartado.

A divisão não é meio a meio. A Premier League de 2025 teve 43% dos gols antes
do intervalo e 57% depois, e times têm perfis distintos: a tabela de times traz
`gf_share_ht` e `ga_share_ht`, a fatia dos gols que o time marca e sofre no
primeiro tempo. O modelo usa a média entre o ritmo de quem ataca e o de quem
defende, cada uma puxada para o padrão da liga conforme a amostra de gols.

### Combinadas, calculadas como se deve

`P(A e B)` sai somando as células certas da matriz de placares, e **não**
multiplicando `P(A) × P(B)`. A diferença é grande onde os mercados andam
juntos:

```
Over 2.5:        69,7%
Ambos marcam:    69,7%
multiplicando:   48,6%   ← o que assume independência
correto:         60,8%   ← somando a matriz
```

Doze pontos. Jogo que tem muito gol tende a ter gol dos dois lados, e essa
correlação a multiplicação ignora. A referência da liga para cada combinada é
contada com exatamente a mesma condição sobre os jogos reais, então previsão e
referência falam da mesma coisa.

### A faixa de incerteza

Cada probabilidade dos mercados principais vem com uma faixa de 10% a 90%.
Ela sai de sortear 400 pares de gols esperados plausíveis em torno do
estimado — com desvio proporcional a `1/√(gols observados)`, que é a
incerteza de estimar uma taxa de contagem — e recalcular tudo em cada
sorteio.

O efeito é o que se espera:

| Amostra | Over 2.5 | Faixa |
|---|---|---|
| 20 jogos no mando | 57,7% | 40–72% |
| 3 jogos no mando | 57,7% | 16–86% |

O mesmo número, duas situações completamente diferentes. A semente do sorteio
é fixa, então rodar duas vezes dá o mesmo intervalo — um número que se mexe
sozinho entre execuções mina a confiança em tudo o mais.

### O árbitro

**O árbitro só chega depois do jogo.** Medido nesta fonte: dos 330 jogos
futuros da Premier League e dos 104 do Brasileirão, nenhum traz o árbitro —
nem os que acontecem no mesmo dia. Nos jogos encerrados ele vem em quase
todos:

| Campeonato | Jogos encerrados com árbitro |
|---|---|
| Premier League, Bundesliga, Serie A, Ligue 1 | ~100% |
| La Liga | 96% |
| Brasileirão | 59% nesta temporada, 6% nas anteriores |

Ou seja: dá para montar o histórico de cada árbitro, e não dá para saber quem
vai apitar antes da bola rolar. O painel diz isso no card em vez de prometer
um dado que não vem.

O que existe é a ficha de cada árbitro: quantos jogos apitou na nossa base,
quantos gols saíram em média e quanto isso difere do campeonato dele. Quando
o resultado de um jogo previsto chega, o árbitro é gravado junto no
`historico.db` — ele é fato, não previsão, então pode ser preenchido depois
sem contaminar a medição de acerto.

**A comparação é sempre contra a própria liga, e o motivo é o que quase
derruba a ideia inteira:** árbitro não troca de campeonato. A média bruta de
um árbitro é quase a média da liga onde ele trabalha. Um italiano sempre vai
parecer "de poucos gols" ao lado de um alemão — Serie A tem 2,50 gols por
jogo, Bundesliga tem 3,19. Isso é a liga falando, não o árbitro.

Testei se sobra algum efeito depois de descontar a liga, com os 3.512 jogos
que têm árbitro identificado:

```
espalhamento real entre os árbitros: 0.275 gols
esperado por puro acaso:            0.293 gols
chance de ser só acaso:                  82%
```

Não sobra nada — a variação entre árbitros é **menor** que a de um sorteio.
Dos 127 árbitros com 10+ jogos, 8 passam da margem de erro, e o acaso sozinho
produziria cerca de 6. Por isso a ficha do árbitro é informação ao lado do
jogo e **não entra na conta da previsão**.

#### Enfim testado contra cartões

Na primeira versão deste texto a conclusão parava aqui, com uma ressalva: o
efeito documentado do árbitro é sobre **cartões e faltas**, não sobre gols, e
cartão nós não tínhamos. Agora temos — 1.987 partidas com nome do juiz e
cartões, na segunda fonte.

O resultado é mais interessante que o anterior, e muda o que eu havia dito. O
efeito **existe**, ao contrário do que acontece com gols:

```
cartões  espalhamento real entre juízes: 0.417   por acaso: 0.320
faltas   espalhamento real entre juízes: 1.140   por acaso: 0.789
```

Sobra efeito real de 0,27 cartão e 0,82 falta por jogo. Entre os extremos, a
distância chega a 1,8 cartão — parecida com a diferença entre os dois times.
A sua intuição estava certa, e a minha medição anterior estava olhando para a
estatística errada.

**E mesmo assim não dá para usar.** O teste decisivo é se o desvio de um juiz
na primeira metade dos jogos dele prevê a segunda metade. Prevê, mas muito
fraco (correlação +0,13), e na prática:

| quanto do desvio do juiz se usa | erro na previsão |
|---|---|
| nada (só a média do campeonato) | **0,425** |
| 13% dele | 0,432 |
| metade | 0,482 |
| ele inteiro | 0,599 |

O melhor peso é zero. Medido numa dúzia de jogos, o desvio de um árbitro é
quase todo ruído; encolhido na medida certa, sobra um ajuste de 0,05 cartão
sobre uma média de 3,80 — nada. Some a isso o fato de que **o árbitro só é
publicado depois do jogo**, e não há o que fazer com ele hoje.

Para virar algo útil faltam duas coisas: mais jogos por juiz, e a escalação
das arbitragens antes da rodada — na Inglaterra a PGMOL publica na semana do
jogo. Aí a conta pode ser refeita.

#### Refeito, e agora entra

A conta foi refeita com duas mudanças. A primeira é de método: em vez de
usar uma fração fixa do desvio do juiz, o desvio é **encolhido pela
quantidade de jogos dele**, como se ele tivesse mais K jogos exatamente na
média. Juiz com três jogos quase não mexe; juiz com cem mexe. A segunda é
de dado: as planilhas e o FotMob publicam o árbitro **antes** do jogo.

Andando no tempo nos 5.813 jogos das planilhas com árbitro
(`ferramentas/backtest_arbitro.py`), log loss das linhas de 3.5 e 4.5
cartões contra não corrigir:

| K (jogos de encolhimento) | ganho | IC 90% |
|---|---|---|
| 10 | +0,27% | [−0,21%, +0,70%] |
| 20 | +0,49% | [+0,14%, +0,81%] |
| **40** | **+0,50%** | **[+0,26%, +0,72%]** |
| 80 | +0,39% | [+0,24%, +0,52%] |

Na **Série B** (559 jogos com árbitro, do FotMob), mesma direção: K = 40
dá +0,38% [−0,04%, +0,79%]. Com menos jogos o intervalo encosta no zero,
mas confirma o sinal das planilhas.

Pouco, mas o intervalo não cruza o zero. Com K = 40, os cartões esperados
de cada jogo com árbitro conhecido são multiplicados pelo fator dele, e o
card mostra quem apita e quanto isso mexeu. Para a Série B, o árbitro dos
jogos dos próximos três dias vem da página de cada jogo no FotMob.

### As entradas destacadas batem?

Medir o modelo e medir as entradas são coisas diferentes. O modelo é medido
em cinco mercados fixos; as entradas são o que o painel de fato coloca na sua
frente, e podem ser um recorte enviesado.

Até 27/09/2026 cada entrada mostrada era gravada numa tabela `entradas` do
`historico.db` e conferida contra o placar. Saiu junto com a aba Destaques:
a tabela `mercados` confere todos os mercados de todas as previsões, em todas
as faixas, e o que interessava das entradas (o desvio do normal do
campeonato) virou medição de backtest (`ferramentas/medir_desvio.py`, ver
"Fora do normal").

### Backtest: medir no passado em vez de esperar o futuro

Esperar as previsões do painel se confirmarem rende três ou quatro jogos por
dia. Mas o cache já tem **7.286 partidas encerradas**, e cada uma pode ser
prevista usando apenas o que se sabia antes dela.

```
.venv\Scripts\python.exe ferramentas\backtest.py
```

O módulo percorre o histórico em ordem cronológica mantendo uma base viva de
forças e médias. A cada jogo ele pergunta *"com o que eu sabia até ontem, o
que eu teria dito?"*, compara com o que aconteceu e **só depois** soma aquele
jogo à base. Nenhuma informação do futuro entra na conta — há um teste
dedicado a essa propriedade, que é a única que não pode falhar num backtest.

**5.493 jogos foram avaliados** (os demais não tinham histórico suficiente),
entre junho de 2024 e maio de 2026.

### O que o backtest revelou

O modelo **não acrescenta quase nada nos mercados de gols**, que eram
justamente o foco do painel:

| Mercado | Ganho sobre chutar a média da liga |
|---|---|
| Mais de 1.5 / 2.5 / 3.5 gols | −0,9% a −0,4% |
| Ambas equipes marcam | −0,9% |
| **Vitória do mandante / visitante** | **+8,8%** |
| **Mandante não perde** | **+8,8%** |
| O mandante marca | +3,8% |

Faz sentido: a **diferença** entre os dois ataques, que decide quem ganha, é
mais estável do que a **soma** deles, que decide o total de gols.

E a calibração mostrou excesso de convicção: quando o modelo dizia 70–80% de
over 2.5, acontecia 66,5%; quando dizia 20–30%, acontecia 43,7%.

### A correção, medida e aplicada

O backtest procurou, mercado a mercado, quanto da convicção do modelo
sobrevive ao teste:

```
p_final = média_da_liga + k × (p_modelo − média_da_liga)
```

| Mercado | k ideal |
|---|---|
| Gols (over/under) | 0,40 – 0,45 |
| Ambas equipes marcam | 0,35 |
| Quem marca | 0,80 – 0,95 |
| Resultado (1X2) | 1,00 |

Nos mercados de gols, **quase dois terços da convicção era exagero**. Os
valores estão em `CALIBRACAO`, em `modelo/modelo_de_gols.py`, e são
aplicados na origem —
valem para o card, para as entradas e para o que vai ao banco.

**Bug real, achado ao vivo**: o código tinha `draw` calibrado com k=0,75,
diferente de `home_win`/`away_win` (k=1,00) — contradizendo a própria linha
"Resultado (1X2) | 1,00" desta tabela. Com o empate calibrado sozinho, a
soma dos três parava de fechar em 100%: um Barça x Getafe apareceu como
80% + 17% + 5% = **102%**. Corrigido para os três em k=1,00, com teste de
regressão que falha contra o bug antigo (`test_calibracao_do_1x2_continua_somando_um`).

O efeito, medido sobre as mesmas 5.493 partidas:

```
                    entradas   prometido   bateu
sem calibração        10.244       80,0%   79,6%
com calibração         7.689       79,7%   80,8%
```

As 2.555 entradas que sumiram eram as que não se sustentavam: *"os dois times
marcam"* prometia 72,9% e batia 60,9%; *"saem no máximo 2 gols"* prometia
73,8% e batia 56,0%. Os mercados que funcionavam ficaram intactos.

### Recalibrada sozinha

Os k acima foram medidos uma vez, no backtest. Com o tempo, o futebol muda,
e um mercado pode passar a errar sempre para o mesmo lado. A cada
execução, o `atualizar.py` remede a calibração nas previsões já conferidas
da versão atual, mercado a mercado: **quando o modelo diz 70%, acontece
70%?**

A medida é a inclinação de uma regressão logística do que aconteceu sobre a
chance prevista: 1,00 é calibrado, abaixo o modelo está confiante demais,
acima, tímido demais. O k é ajustado sozinho só com as três condições
juntas: **500 previsões conferidas ou mais** da versão atual, o intervalo de
95% da inclinação excluindo 1, e um afastamento de pelo menos 0,10. O k novo
é o antigo vezes a inclinação, preso entre 0,20 e 1,20, e o mercado
contrário anda junto (mais de 2.5 com menos de 2.5, ambas marcam com "pelo
menos um não marca").

O ajuste fica em `calibracao_ajustada.json`, ao lado do banco, e vale a
partir da execução seguinte. Cada previsão feita com ele grava a versão com
a data (`poisson-calibrado-v7+recal-2026-11-02`), e a medição seguinte só
conta previsões da calibração nova. O **1X2 nunca é ajustado sozinho**, só
avisado: os três resultados precisam somar 100%, e calibrar um separado já
quebrou isso uma vez. A tabela fica na aba Desempenho. Código em
`modelo/recalibracao.py`.

### A régua: o modelo contra o mercado de fechamento

A odd de fechamento, tirada a margem da casa, é o melhor palpite público
sobre a chance de cada resultado. Ela serve de régua (não de aposta): quanto
o modelo erra a mais que ela, nos mesmos jogos.

Medido andando no tempo (`ferramentas/backtest_mercado.py`), 5.675 jogos das
oito ligas europeias e do Brasileirão com odd nas planilhas:

| mercado | modelo | fechamento | o modelo erra a mais | intervalo de 90% |
|---|---|---|---|---|
| resultado (1X2) | 1,0175 | 0,9817 | +3,6% | [+3,1%, +4,2%] |
| mais de 2.5 gols | 0,6888 | 0,6706 | +2,7% | [+2,1%, +3,3%] |

A distância vai de +2,0% (Ligue 1) a +5,6% (Bundesliga) no 1X2. E misturar
20% do modelo ao preço **piora** o preço (−0,30% no 1X2): o modelo ainda
não sabe nada que o mercado já não saiba. É o número a baixar. A aba
Desempenho mostra a mesma conta com as previsões de verdade do painel
(`modelo/regua.py`), que crescem a cada rodada. O backtest usa o modelo de
base, sem xG nem MLE; a conta do painel usa o modelo inteiro.

### Se o modelo presta

Cada execução guarda as previsões em `historico.db` (SQLite) e, quando o jogo
termina, casa a previsão com o placar real. Uma previsão já conferida nunca é
reescrita — senão a calibração vira autoelogio. Cada linha guarda também a
versão do modelo que a gerou, então dá para comparar versões depois.

O rodapé do painel traz duas tabelas:

**Acerto do modelo** — Brier (erro médio da probabilidade), log loss (pune
quem crava alto e erra) e, a mais importante, o **ganho**: quanto o modelo
melhora sobre prever sempre a taxa média do período. Ganho de 0% significa
que ele não está agregando nada além do óbvio; negativo significa que
atrapalha. É esse número que diz se uma mudança no modelo valeu a pena.

**Calibração** — quando o modelo disse 70%, aconteceu quantas vezes?

As duas começam vazias e se enchem sozinhas a cada rodada.

## A aba "Já aconteceram"

As outras duas abas respondem *qual a chance*. Esta responde a pergunta que
vem antes: **quanto de gol tem saído neste campeonato nas últimas rodadas?**

Um "mais de 2,5 gols" num campeonato que vem saindo 3,3 por rodada não é a
mesma aposta que num que vem saindo 2,2 — e sem ver as duas coisas lado a
lado, as duas parecem iguais. O modelo já leva isso em conta por dentro;
quem aposta não via.

Cada campeonato mostra **as duas últimas rodadas**, com quatro números por
rodada — gols por jogo, 3 gols ou mais, os dois marcam, vitórias do mandante
— e cada um comparado com a média da própria temporada. A comparação é
sempre do campeonato com ele mesmo: a Bundesliga sempre teve mais gol que a
Serie A, e saber disso não ajuda. O que ajuda é ver a Serie A saindo 3,90
gols por jogo numa rodada em que a média dela é 2,53.

Embaixo, os placares da rodada. Onde há **previmos** ao lado do placar,
aquele jogo tinha previsão nossa antes de acontecer — é a única parte do
painel em que dá para ver o modelo errando com nome e placar, e ela fica ao
lado do resultado de propósito.

### De onde sai o número da rodada

A football-data.org publica o número em cada jogo. As catorze divisões que
só a segunda fonte cobre não têm esse dado, e ali a rodada é **inferida pela
data**: jogos próximos no calendário, fechando quando completa uma rodada de
times. Quando é assim, a tela avisa.

Duas armadilhas foram corrigidas aqui, e as duas chegaram a rodar errado:

- **A rodada só identifica um jogo junto com a temporada.** Ordenar por
  número fazia a rodada 38 de 2025 passar na frente da rodada 5 de agora.
- **Intervalo de dias sozinho não separa rodadas.** Campeonato que joga
  sábado e terça nunca abre três dias de folga, e o agrupamento engolia um
  mês inteiro numa "rodada" de 71 jogos.

### Por que só duas rodadas

Porque a terceira já é outro momento do campeonato — mudam lesão, suspensão,
técnico e calendário. E uma rodada tem por volta de dez jogos: **dez jogos
não viram tendência.** Eles mostram o que aconteceu, e é só isso que a aba
promete. Se uma rodada saiu muito acima da média, o mais provável é que a
seguinte volte para perto dela.

## A aba "Revisão"

Depois de cada rodada, a pergunta que importa: **o modelo errou, ou só deu
azar?** Chance não é certeza: 60% de vitória quer dizer que em 4 de cada 10
jogos assim o favorito não vence. Olhar um placar e dizer "errou" não
informa nada.

Por isso cada número da revisão é comparado com o que o próprio modelo
esperava, **contando a variação natural**:

- **Gols:** o modelo previa X gols na rodada. Se o que saiu fica a menos de
  dois desvios (Poisson: o desvio é a raiz dos gols esperados), a rodada
  foi normal, para mais ou para menos.
- **Cada mercado** (mais de 1.5, 2.5 e 3.5, ambas marcam, 1X2): a soma das
  chances é quantas vezes o modelo esperava que acontecesse, com a variação
  de uma soma de moedas viciadas.
- **Quem venceu:** a surpresa de cada resultado (log loss) contra a
  surpresa que o modelo esperava ter. Um 40/30/30 espera se surpreender bem
  mais que um 80/15/5.

Três vereditos: **dentro do esperado**, **fora do esperado** (passou de
dois desvios: vale olhar, mas uma rodada assim em cada vinte é acaso) e
**erro sistemático** (o desvio se repete em 30 jogos ou mais da mesma
liga). Com menos de 5 jogos, nenhum veredito. Cada rodada lista os jogos do
mais surpreendente ao mais esperado, com a chance que o resultado tinha.

Testado com placares sorteados das próprias chances do modelo (um modelo
honesto tem que sair "dentro do esperado") e com um modelo que subestima
gols de propósito (tem que virar "erro sistemático"). Código em
`modelo/revisao.py`; a aba em `saida/painel_revisao.py`.

## A aba de entradas (removida)

Removida em 27/09/2026, quando os bilhetes passaram a ser montados sozinhos:
o mais provável de cada jogo está no modal do jogo e no card do ao vivo, o
desvio do normal na aba Jogos e o acerto por faixa em Desempenho e Bilhetes.
O texto abaixo fica como registro.

A segunda aba respondia a outra pergunta: não "como é o jogo X", mas **o que
cada jogo dos próximos dias oferece**. Um bloco por partida, com as entradas
dela acima do corte listadas embaixo — pode ser uma, podem ser dez.

O cabeçalho de cada bloco traz horário, liga, gols esperados, quantas entradas
o jogo oferece e qual delas mais foge do padrão da liga. Jogo sem nenhuma
entrada acima do corte não aparece, e uma linha no fim conta quantos ficaram
de fora.

Os filtros são liga, família de mercado, probabilidade mínima e confiança. A
ordem dos blocos pode ser por horário, por maior desvio da liga ou por
quantidade de entradas; dentro do bloco, sempre da mais provável para a
menos.

Os mercados saem todos da mesma distribuição de placares: mais/menos de 0.5
a 4.5 gols, ambas equipes marcam (sim e não), cada time marcar ou passar em
branco, **Resultado Final**, **Chance Dupla**, gols no primeiro e no segundo
tempo, e **combinadas**.

### O nome do mercado é o mesmo da Betano, de propósito

Até uma versão anterior deste projeto, os nomes eram escritos "como alguém
falaria" — "saem 3 gols ou mais" em vez de "mais de 2,5 gols", "alguém
vence, sem empate" em vez do nome dos dois times. Parecia mais natural. Na
prática, criava um problema real: quem quer montar a aposta aqui e replicar
na Betano precisa primeiro traduzir mentalmente um nome para o outro.

Por isso os nomes hoje são os mesmos que aparecem na tela da Betano, onde há
equivalente direto — confirmado ao vivo, não de memória: "Total de Gols" e
"Total de Gols - 1º/2º Tempo" com a escada **mais de/menos de X,5**, e
**Chance Dupla** com os dois times pelo nome ("Palmeiras ou Corinthians", não
"alguém vence"). `Resultado Final` também virou seu próprio grupo, separado
de `Chance Dupla` — na Betano são duas seções diferentes, e aqui também.

Onde não há equivalente confirmado — como "sai gol nos dois tempos" — o nome
descritivo continua, com uma nota no código dizendo isso.

**A odd mínima é a coluna que decide.** Ela é `1 ÷ chance`: o preço em que a
aposta empata no longo prazo. Uma entrada de 87% precisa de odd acima de
**1,15** só para não dar prejuízo. Quando a football-data.co.uk publica preço
para aquele mercado — hoje só resultado e mais/menos 2,5 gols —, ele aparece
do lado, com a nota de que é pista e não certeza: o modelo já perdeu para a
linha de fechamento das casas no teste histórico.

**O corte é por desvio, e o desvio tem direção.** Medido no backtest, sobre
5.493 partidas:

| Desvio da média do campeonato | Entradas | Prometido | Bateu | |
|---|---|---|---|---|
| +8 pontos ou mais | 3.272 | 83,0% | 85,4% | **+2,4** |
| perto de zero | 7.026 | 75,5% | 74,4% | −1,1 |
| −8 pontos ou menos | 220 | 72,1% | 69,5% | **−2,5** |

Quanto mais a entrada é **mais provável aqui do que o normal**, mais ela
supera a própria promessa. E desvio negativo — "menos provável aqui do que
num jogo qualquer" — entrega sistematicamente menos: não é candidato a
aposta, é sinal de que a casa vai pagar mal.

Por isso a aba abre em **só o que é bem mais provável aqui (8+ pontos)**, na
direção positiva. Os outros recortes continuam disponíveis no filtro.

O piso de chance é 70%, configurável em `ENTRY_MIN_PROB`.

### O que não tem aqui

Todos os mercados desta tela são derivados de gols. Escanteios e cartões
existem, mas ficam no card do jogo, na outra aba, e não viram entrada —
veja abaixo o porquê.

## A aba "Bilhetes"

Simples e múltiplas montadas com as chances do modelo, **sem dinheiro
nenhum**: um jogo de pontos que também testa se as chances se sustentam.

- Cada bilhete é um arquivo no repositório (`bilhetes/AAAA-MM-DD.json`),
  montado por `ferramentas/bilhete.py` com a chance e a hora daquele
  momento. O Git guarda quando cada um entrou. Seleção montada depois do
  início do jogo é anulada.
- **Jogo cancelado, adiado ou suspenso** (desde 30/09/2026): a coleta
  guarda o jogo na tabela `jogos_fora_de_jogo`, com a hora em que o viu
  assim, e a seleção de todo bilhete montado antes disso é anulada - nem
  green nem red, como nas casas. Na múltipla, ela sai da conta e o bilhete
  segue com as outras (a odd é recalculada); sozinha, o bilhete vira
  **anulado**: a aposta volta, fica fora da banca e dos selos, e o card
  continua na aba, tracejado, com o motivo. No ao vivo isso já aparece
  antes do pipeline (o jogo com fase "adiado"). Bilhete montado depois, com
  o jogo remarcado, vale normalmente.
- Uma seleção por jogo em cada bilhete: duas do mesmo jogo andam juntas, e
  multiplicar as chances delas seria errado.
- **Pontos:** bilhete que bate vale 1 ÷ a chance combinada; o que não bate,
  0. Uma múltipla de 25% vale 4 pontos. Se as chances estiverem certas,
  cada bilhete rende em média 1 ponto, então a soma tende ao número de
  bilhetes. A aba mostra os pontos contra esse esperado, com a margem que a
  sorte explica (um desvio).
- A conferência é a do banco (tabela `mercados`, a mesma da aba
  Desempenho), feita pelo pipeline a cada execução.
- **Enquanto o pipeline não confere, a aba confere provisoriamente** pelo
  mesmo retrato da aba Ao vivo, relido a cada 30 segundos
  (`modelo/conferencia_ao_vivo.py`, com as mesmas condições da conferência
  oficial; o servidor manda pronto em `/api/ao-vivo`): cada seleção
  mostra minuto, placar e "já bateu", "já caiu", "batendo agora" ou "falta
  1". O que já aconteceu não desacontece (gol feito, linha de "mais de"
  passada, linha de "no máximo" estourada), então essas saem como
  definitivas antes do fim; resultado e margem, só no apito. O bilhete
  inteiro ganha "bateu (provisório)" ou "caiu (provisório)" até a
  conferência oficial, que é a que conta na banca e no placar das
  estratégias. Cartões, escanteios, chutes, faltas e defesas só onde o
  FotMob tem o número ao vivo.

**Os bilhetes do dia saem sozinhos** (`modelo/bilhetes_automaticos/`: `multiplas.py`,
`simples.py`, `ao_vivo.py`, e o que os três usam junto em `comum.py`). Na
primeira execução depois das 6h de Brasília (mesmo que o dia já tenha
bilhetes feitos à mão), o pipeline monta:

- **uma simples para cada jogo do dia**, nos quatro níveis da escada
  (barbada, equilibrada, zebra, bingo — o com menos simples no dia primeiro;
  nível que ficou abaixo de 5 ganha uma segunda volta pelos jogos com vaga);
  jogo sem estatísticas extras ganha uma simples só de gols, com a chance
  exata da tabela de placares. Parte redundante ("menos de 2.5 + menos de
  3.5") não entra;
- **5 múltiplas de cada nível** (20 por dia): barbada (2 ou 3 seleções de
  80% a 93%, 60% a 80% juntas), equilibrada (seleções de 75% a 88%, 40% a
  60%), zebra (seleções de 50% a 85%, 15% a 40%) e bingo (7x a 14x), uma
  de cada nível por rodada — se as vagas acabarem, faltam igual em todos.
  Confiança alta ou média primeiro; a baixa só completa o nível que não
  coube. O bingo é uma estratégia por bilhete, em rodízio:

| estratégia | o que testa |
|---|---|
| Favoritos | quem o modelo vê vencendo (50% a 90%) |
| Jogo travado | menos de 2.5 gols ou um time sem marcar |
| Chuva de gols | mais de 2.5 gols ou os dois marcando |
| Dupla chance | um lado não perde (seleções de 62% a 85%, até 6) |
| Contra a corrente | vitórias possíveis, não favoritas (38% a 50%) |
| Criar aposta | condições do mesmo jogo numa seleção só |
| Margem e handicap | vitória por 2 ou mais, decidido por 1 gol, não perde por 2 ou mais |
| Gols de cada time | 2 ou mais de um lado, no máximo 1 do outro |
| Escanteios | linhas de escanteio, do jogo ou de um time |
| Roteiros | uma história do jogo numa seleção: massacre, favorito controla, zebra resiste, jogo pegado, jogo aberto, duelo equilibrado |
| Cartões | linhas de cartão amarelo, do jogo ou de um time |

Cada estratégia oferece todas as opções de cada jogo, e a busca prefere o
bilhete com **mais mercados diferentes** (nada de "2 ou 3 gols" três
vezes), depois a maior proporção de confiança alta, depois o mais perto do
alvo.

**Mercados de margem e de cada time** (`modelo/gols/do_placar.py`): 15
mercados a mais, todos tirados da mesma tabela de placares e conferidos pelo
placar, sem dado novo: vitória por 1 ou por 2 ou mais, não perde por 2 ou
mais, jogo decidido por 1 gol, cada time com 2 ou 3 ou mais, cada time com
no máximo 1, 2 ou 3 gols no jogo, empate com gols.

**Os nomes, pela chance do bilhete** (desde 27/09/2026): **barbada** (60% ou
mais, paga até 1,6x), **equilibrada** (40% a 60%, ~2x: metade cai mesmo com
o modelo certo), **zebra** (15% a 40%, 3x a 6x) e **bingo** (menos de 15%,
8x ou mais). Daí a múltipla equilibrada, a simples equilibrada, a simples
bingo, o ao vivo barbada e o ao vivo zebra (em 28/09 "firme" e "ousada"
viraram barbada e zebra, a gíria de quem aposta); o selo do card diz a forma e o
nível pela chance de verdade ("simples · equilibrada"). Antes eram "segura"
para um bilhete de 50% e "bingo" para dois pagamentos diferentes: o red da
"segura" parecia erro. Desde 28/09 a faixa de cada gerador fica dentro do
degrau do nome (nenhum bilhete nasce "equilibrada" com 62%), cada forma
(simples, múltipla, ao vivo) tem os quatro níveis, e cada selo mira 5
bilhetes no dia. Os gravados antes são lidos com o nome do degrau da chance
deles (`bilhetes._com_nome_novo`): um "equilibrada" antigo de 62% aparece
como barbada. Um jogo entra em até 4 bilhetes do dia, nunca com o mesmo
mercado duas vezes: num sábado de 147 jogos, 96 entram em um só.

**Errar só o esperado:** a aba Bilhetes mostra cada seleção conferida por
faixa de chance, o que o sistema disse contra o que bateu. Na diagonal, as
chances estão certas: das seleções de 70%, umas 70% batem; das de 10%, uma
em dez. É o termômetro da meta.

**As simples:** além das múltiplas, uma simples por jogo, barbada (60% a
80%), equilibrada (40% a 60%), zebra (15% a 40%) ou bingo (com pelo menos
uma linha de 35% ou menos, 7x a 14x),
cada uma num jogo só, com condições de estatísticas diferentes: gols,
chutes, chutes no gol, defesas, cartões, faltas, escanteios. No máximo uma
condição de cada grupo, porque dentro do grupo elas andam muito juntas:

| grupo | estatísticas |
|---|---|
| ataque | gols, chutes, chutes no gol, defesas do goleiro |
| disciplina | cartões, faltas |
| bola parada | escanteios |

**Chutes, chutes no gol, faltas e defesas** usam o mesmo motor dos
escanteios e cartões (`modelo/escanteios_e_cartoes.py`), com histórico das
planilhas europeias (15,5 mil jogos) e do FotMob (chutes no gol e defesas
em 10 mil jogos; chutes e faltas desde 27/09/2026). As defesas das
planilhas são derivadas: chutes no gol do adversário menos os gols dele.
Chute varia mais de jogo para jogo do que um Poisson supõe (variância 1,35
vez a média no jogo, 1,77 por time, medida andando no tempo), então as
linhas usam a binomial negativa com essa variância
(`poisson.chance_de_passar_dispersa`). Andando no tempo, as seis famílias
batem com o que saiu a 1-3 pontos em cada faixa
(`ferramentas/backtest_extras.py`). Impedimento ainda não tem histórico.

**Os fatores de correlação** (`ferramentas/medir_correlacoes.py`) são
medidos contra as chances que o modelo daria a cada jogo, não contra a média
da liga: medir contra a liga contaria duas vezes o que o modelo já sabe
(time que chuta muito faz mais chute no gol, e a chance dele já sobe por
isso). Fora da amostra: +0,49% no log loss dos pares, e os fatores fortes
repetem o sentido de um ano para o outro (correlação 0,95).

**Bilhetes ao vivo:** até três simples por jogo, uma em cada momento — **1º
tempo** (12' a 42': os gols até o intervalo), **2º tempo** (50' a 70') e
**reta final** (71' a 86'), estes com os mercados do jogo inteiro —, até 80
por dia, em quatro níveis que andam juntos — barbada (60% a 85%),
equilibrada (40% a 60%), zebra (15% a 40%) e bingo (7% a 14,5%), o com
menos bilhetes no dia primeiro. E, a cada leitura, até 2 de **vários
jogos** (um mercado de cada jogo rolando, a chance é o produto; até 20 por
dia), nos mesmos níveis e contados junto com as simples pelo selo. As vagas do ao
vivo são só dele (um jogo já cheio de bilhetes de antes do jogo ainda ganha
os seus), e ele pode ir contra o que se apostou antes: com o placar novo,
mudar de lado é o que o bilhete mede. Entram todas as ligas: as do FotMob
direto, e as da football-data.org e das planilhas (Premier League,
Brasileirão, Champions...) pelo par de cada jogo no FotMob
(`coleta.do_fotmob.partidas_ao_vivo`). Além dos gols, entram cartões, escanteios, chutes, faltas
e defesas: o que já saiu (do detalhe ao vivo do FotMob) mais o que ainda deve
sair, a média de antes do jogo cortada pelo tempo que falta, com a mesma
dispersão medida (`modelo/ao_vivo.chances_dos_extras`; as médias ficam na
coluna `extras` da previsão). Antes dos 35' o jogo contou quase nada, e o bilhete testaria só a
previsão de antes; o empate, o mercado mais frágil, só entra depois dos 60'
(o primeiro, em 27/09/2026, foi um empate aos 17' com 0x0, e o gol saiu no
minuto seguinte).

Para a janela de 35' a 80' ser pega de verdade, o ao vivo tem um **pipeline
leve próprio** (`atualizar_ao_vivo.py`, `.github/workflows/ao_vivo.yml`): de
30 em 30 minutos, das 11h à meia-noite de Brasília, na mesma fila do
completo. Primeiro pergunta, só com Python puro
(`ferramentas/ja_tem_ao_vivo.py`), se o dia já tem bilhete ao vivo; se tem,
acaba em segundos. Senão lê os jogos rolando, monta se der e só grava o ramo
dados quando montou. Custa uns 800 minutos por mês no pior caso, dentro dos
2.000 do plano gratuito junto com o completo. A chance é a daquele minuto e daquele placar, a mesma
conta da aba Ao vivo, e o mercado é de placar final, então a conferência é a
de sempre. Paga de 3x a 5x. É o único bilhete que testa o modelo com o jogo
andando. Com a janela larga e um jogo bastando, sai quase todo dia que tem
jogo previsto; com o pipeline de 2 em 2 horas, não é garantido.

**Condições do mesmo jogo** (`home_win+over_2_5`, em `modelo/bilhetes.py`):
as de gol têm a chance conjunta somada na tabela de placares, e não
multiplicada, porque "mais de 2.5" e "ambas marcam" andam juntas.

Cartão e escanteio junto com gol são multiplicados e **corrigidos pelo quanto
andam juntos**, medido em `ferramentas/medir_correlacoes.py`: 15.505 jogos
de 22 ligas europeias com gols, cartões e escanteios, comparados dentro de
cada liga e temporada. Os pares fortes (5% ou mais) repetem o sentido de um
ano para o outro (44 de 47, correlação 0,94). Por exemplo:

| juntos | fator |
|---|---|
| mandante vence por 2 ou mais + 6 ou mais amarelos | 0,72 (jogo decidido esfria) |
| mandante vence por 2 ou mais + no máximo 3 amarelos | 1,21 |
| ambas marcam + 6 ou mais amarelos | 1,10 (jogo aberto esquenta) |

**Roteiros:** cada seleção junta 2 ou 3 condições que contam como o jogo
vai ser, e só é oferecida quando o jogo tem o perfil (massacre só com um
favorito de 60% ou mais; jogo pegado só com menos de 2.5 e 4 ou mais
amarelos prováveis). Quando cai, a revisão diz qual parte da história
falhou. Um roteiro sozinho pode dar de 8x a 10x, e aí o bilhete é simples.

Os fatores ficam em `modelo/correlacoes.json`; a seleção continua marcada
como aproximada, porque o fator é de pares, não do conjunto.

**Cartões e escanteios:** as linhas (do jogo e de cada time) saem das
médias do modelo de escanteios e cartões, vão para o banco e são conferidas
pela contagem de cada jogo: amarelos dos lances do FotMob, escanteios das
estatísticas dele, ou as planilhas nas ligas europeias. Desde 27/09/2026 o
resumo de cada jogo encerrado também guarda faltas, impedimentos, defesas e
os números de cada tempo, para os mercados que vêm depois.

**A banca** (`bilhetes.aplicar_banca`) é o termômetro do modelo, em pontos.
Começa em 1.000; cada bilhete aposta 0,1% da banca do começo do dia; o que
bate volta a aposta dividida pela chance do bilhete (a odd justa do próprio
modelo), o que perde perde a aposta. Não quebra (a aposta é uma fatia do que
há) e não dispara: com o modelo calibrado ela anda em volta de 1.000 —
simulado com ~75 bilhetes por dia, 90% dos casos entre 763 e 1.288 em 90
dias; otimista em 3 pontos, cai para ~360. Subindo, o modelo acertou mais do
que prometeu; caindo, prometeu demais. Até 27/09/2026 a regra era outra
(começava em 10, com piso e perda em dobro): a banca ficava parada no piso e
só crescia com bilhete de graça. A banca não entra na escolha dos bilhetes:
ela mede o modelo, e um gerador que a perseguisse mudaria o que ela mede.

Só entram jogos que começam 30 minutos depois (nas múltiplas, de confiança
alta ou média). Um jogo entra em até 3 bilhetes de antes do jogo (a simples dele e até
2 múltiplas; os ao vivo têm as vagas deles), mas **nunca com seleções que se contradizem** (um bilhete
torcendo contra outro) nem com o mesmo mercado repetido: a tabela de placares
diz se as condições de gol podem bater juntas, e "mais de" contra "no máximo"
da mesma estatística é conferido direto. Ficam nas tabelas `bilhetes`,
`bilhete_selecoes` e `bilhete_partes` do banco (até 30/09/2026, um JSON por
bilhete); a aba filtra por dia e por tipo.

**Cada seleção que falha ganha um porquê**, pelo xG do jogo: se o xG
concordava com ela, foi **azar** (o jogo deu razão ao modelo, o placar não);
se discordava, foi **leitura errada**. Sem xG, só dá para dizer se foi
surpresa. A aba soma isso e mostra o retorno de cada estratégia contra o
esperado: com meses de bilhetes, é o que separa zebra de cálculo errado e
diz qual estratégia merece mais peso.

**O sistema aprendendo** (`bilhetes.por_estrategia`, `calibracao_por_familia`):

- cada estratégia ganha uma situação pelo retorno contra o esperado, mas só
  depois de 30 bilhetes conferidos e só quando a diferença passa de dois
  desvios. Antes disso é "aprendendo"; dentro de dois desvios, "dentro do
  esperado". As "acima" entram primeiro no rodízio das arriscadas; as
  "abaixo" vão para o fim da fila, sem sumir;
- cada família de mercado (gols, resultado, margem, gols de cada time,
  cartões, escanteios, combinadas, tempos) é medida com todos os mercados
  conferidos do banco, não só os dos bilhetes. O desvio é somado jogo a jogo,
  porque os mercados do mesmo jogo andam juntos, e tratá-los como
  independentes acusaria erro onde é só sorte.

Um aviso honesto: nenhum bilhete de 8x a 10x é "impossível de dar errado".
Com 11% de chance, ele falha 9 vezes em 10, com o modelo certo. O que
os meses de bilhetes podem mostrar é onde as chances do modelo estão erradas,
e isso sim dá para corrigir.

```
.venv\Scripts\python.exe ferramentas\bilhete.py candidatos --min 0.6 --max 0.9
.venv\Scripts\python.exe ferramentas\bilhete.py montar --nome "Múltipla 1" 3005190735:under_3_5 ...
```

## Um jogo encerrado, inteiro

Um jogo que o modelo previu abre um modal na aba "Já aconteceram", na
Revisão e no Ao vivo (depois do apito): o placar ao lado do que o modelo
esperava, a chance de cada mercado com ✓ ou ✗, os números e os lances do
FotMob, a escalação que entrou e os desfalques de antes. Vem do banco
(`/api/jogo/<id>`, `servidor/jogo.py`): o pipeline guarda lances,
estatísticas e escalação nas tabelas `lances`, `estatisticas` (do jogo e de
cada tempo) e `escalacoes`/`escalacao_titulares`. Então o jogo continua
lá depois de sair da aba Ao vivo. Lances e números só existem nos jogos com
página no FotMob (Série A, Série B, sul-americanas, copas e seleções).

## Escanteios e cartões

A football-data.org no plano gratuito entrega só placares. Escanteios,
faltas, cartões e chutes vêm de outra fonte, a **football-data.co.uk**, que
publica planilhas estáticas e gratuitas com tudo isso — e também com as odds
de fechamento das casas, o que abre a seção seguinte.

São 15.427 partidas com essas estatísticas, em 22 campeonatos da Europa,
mais as ligas do FotMob: a página de cada jogo encerrado traz cartões,
escanteios e chutes no gol, no mesmo formato (`linha_de_mercado` em
`fontes/fonte_fotmob.py`), e assim a **Série B** também recebe o bloco. O
histórico é baixado uma vez por `ferramentas/baixar_detalhes_fotmob.py`; o
pipeline busca só os jogos novos.

O **Brasileirão Série A** também: ele vem da football-data.org, que não dá
cartões nem árbitro antes do jogo, e a planilha dele só tem placar. Cada
jogo dele é ligado ao mesmo jogo no FotMob pela data (com um dia de folga,
pelo fuso) e pelo par dos dois times (`ids_dos_jogos` em
`fontes/pares_fotmob.py`): 760 de 760 jogos das temporadas passadas
ligados. Dali saem os cartões e escanteios do histórico e o árbitro dos
jogos dos próximos três dias (`LIGAS_COM_DETALHES_DO_FOTMOB` em
`atualizar.py`). Libertadores e Champions ficam de fora. Na prática, pouco mais da metade dos jogos de cada
rodada recebe o bloco; **o resto não recebe nada**, e essa é a resposta
certa. Um número inventado seria pior que a ausência dele.

O modelo é o mesmo dos gols em espírito — ataque × defesa × média do
campeonato —, mas com dois ajustes que foram **medidos, não escolhidos**:

- **Casa e fora não são separados.** Nos gols, separar ajuda. Em escanteios,
  corta a amostra de cada time pela metade sem trazer sinal: a correlação
  com o que aconteceu caiu de 0,15 para 0,11 quando testamos.
- **O encolhimento é cinco vezes maior** (30 jogos, contra 6 dos gols). Com
  o valor dos gols, o modelo de escanteios chegava a **perder** para a média
  simples do campeonato.

Com esse ajuste, medido em 12.027 partidas (escanteios) e 13.012
(cartões), previstas só com o que se sabia antes delas:

| | ganho de Brier sobre a média da liga | décimo mais calmo | décimo mais quente |
|---|---|---|---|
| escanteios | +0,73% a +0,82% | 8,9 | 10,6 |
| cartões | +0,87% a +1,35% | 3,2 | 5,0 |

Estes números foram medidos duas vezes: primeiro em 4.966 partidas, depois
em 12.027, quando a base triplicou. Praticamente não mudaram — o que é o
melhor sinal de que o efeito é real e não do período.

O ganho é pequeno. Em cartões a separação é boa — o décimo mais calmo tem
pouco mais da metade dos cartões do mais quente, e isso dá para ler. Em
escanteios são 1,7 escanteio entre os extremos: informa, mas é pouco para
apostar. Por isso esses números **não geram entrada destacada**; ficam no
card como contexto.

Uma tentativa foi descartada no caminho. Os cartões previstos ficavam 0,16
acima do que acontecia no histórico inteiro, o que parecia pedir um fator de
correção. Treinando o fator na primeira metade e testando na segunda, ele
**piorou**: o viés que sobrava sem correção era +0,08 e a correção jogou
para −0,18. O desvio era do período, não do modelo. Corrigir teria sido
ajustar ruído.

## Os campeonatos, e por que são de duas fontes

A football-data.org no plano gratuito dá **13 competições**. A
football-data.co.uk publica **22 divisões europeias**, e 14 delas não estão
na primeira. Para essas 14 não existe outra fonte, então a história e o
calendário saem dali:

| | de onde vem |
|---|---|
| Premier League, Championship, La Liga, Serie A, Bundesliga, Ligue 1, Eredivisie, Primeira Liga, Brasileirão, Libertadores, Champions, Copa do Mundo, Eurocopa | football-data.org |
| Bélgica, Grécia, Turquia, Escócia (4 divisões), 2ª da Alemanha, Espanha, França e Itália, 3ª/4ª/5ª da Inglaterra | football-data.co.uk |

As 8 que existem nas duas continuam vindo da primeira, que tem placar do
intervalo e identificador próprio de time. Trazer as mesmas ligas pelos dois
caminhos só criaria time duplicado.

Na entrada, as linhas da segunda fonte são **traduzidas para o formato da
primeira**. Daí para baixo — tabela de times, previsão, painel, banco — nada
sabe a diferença. Traduzir custa uma função; não traduzir custaria um
caminho paralelo em cada uma dessas etapas.

Como os jogos da segunda fonte não têm identificador oficial, ele é gerado a
partir do nome (`sha1` do campeonato, data e times) numa faixa acima de
900 milhões, que não encosta na faixa da primeira. Precisa ser estável entre
execuções: é o que liga a previsão de hoje ao resultado de amanhã.

**E essas 14 trazem o árbitro antes do jogo**, ao contrário da
football-data.org. Não muda a previsão (veja a seção do árbitro: o melhor
peso medido é zero), mas é o dado que faltava para refazer a conta quando
houver mais histórico.

Custo em requisições: **zero**. São arquivos estáticos em outro servidor,
guardados em cache no disco.

### O que não deu para trazer

Perguntamos se dava para raspar o SofaScore e ter todas as ligas do mundo.
Não dá, e a resposta é curta: a API interna deles responde **403 na primeira
requisição**, sem volume nenhum. Passar disso exigiria falsificar impressão
digital de TLS e proxies rotativos — evasão de um controle de acesso que
eles colocaram de propósito. E mesmo funcionando, a primeira carga seriam
~130 mil requisições, 60 a 80 horas de crawl, contra uma API não documentada
que muda sem aviso e quebra em silêncio.

Também há 16 países extras na football-data.co.uk (Argentina, Japão, México,
EUA e outros). Eles têm histórico, mas **não têm arquivo de jogos futuros** —
o endpoint devolve 404. História sem futuro não vira previsão, então ficaram
de fora.

O FBref, que tem xG da StatsBomb para muito mais ligas, responde 403. E
desde 20/01/2026 nem tem mais as estatísticas avançadas: a Opta encerrou o
contrato.

### A terceira fonte: FotMob

O FotMob cobre o que as outras duas não cobrem (Série B, Série C, MLS e
quase todo o resto do mundo), com calendário, placar e temporadas antigas,
e responde ao Python sem chave. As ligas ficam em `config/ligas_fotmob.txt`, uma
por linha (`8814  Brasileirão Série B`); o ID é o número que aparece no
endereço da liga no site. Vem só a Série B ligada.

A ressalva: a API do FotMob **não é oficial**. É a que o próprio site usa,
sem documentação nem promessa, e pode mudar de formato ou passar a
bloquear sem aviso. Por isso ela é opcional em tudo: arquivo de ligas
vazio desliga a fonte; qualquer erro vira aviso, nunca queda do pipeline; e
as temporadas encerradas ficam em `cache/fotmob/`, para um bloqueio futuro
não apagar o histórico já baixado. As requisições saem com um segundo de
intervalo, uma por liga por dia (mais as temporadas antigas na primeira
vez).

Como a segunda fonte, tudo é traduzido na entrada para o formato da
football-data.org: daí para baixo, tabela de times, previsão, painel e
banco não sabem que o FotMob existe. O monitor ao vivo também lê as ligas
dele (pelo relógio ao vivo do próprio FotMob), só nos dias com jogo
previsto dessas ligas. Código em `fontes/fonte_fotmob.py`.

### As ligas dos times das copas

A regra desde 27/09/2026: todo time que joga Champions, Europa League,
Conference League, Libertadores ou Sul-Americana deve ter a liga nacional
dele no painel. Sem ela, o time joga a copa só com a campanha na própria
copa, sem a força medida na liga e sem o fator entre ligas.

Primeira leva (FotMob): Peru, Bolívia e Venezuela, que fecham as duas copas
sul-americanas, e Dinamarca, Tchéquia, Noruega, Áustria, Suíça, Polônia e
Croácia, as europeias com dois ou mais times nas copas da temporada. A
segunda leva são as de um time só (Ucrânia, Sérvia, Romênia, Hungria,
Israel, Suécia...). Andorra e Gibraltar não entram: o FotMob não tem a
liga deles.

O histórico de cartões, escanteios e chutes de uma liga nova vem aos
poucos, pelo próprio pipeline: 400 jogos antigos por execução, do mais novo
para o mais velho (`HISTORICO_POR_EXECUCAO` em `coleta/do_fotmob.py`).

Dois cuidados que as copas pediram:

* **O mesmo nome em dois continentes.** "Liverpool FC" é o inglês e o
  uruguaio, e na football-data.org os dois se chamam assim. Numa copa
  europeia só vale a liga europeia do time; numa sul-americana, a
  sul-americana (`_linha_nacional` em `modelo/modelo_de_gols.py`). Até
  27/09/2026 valia a de maior amostra, e o Liverpool inglês jogava a
  Champions com a força do uruguaio.
* **Os nomes da Champions contra os das planilhas.** "Club Brugge KV" na
  football-data.org é "Club Brugge" na planilha belga. Quem joga a Champions
  sem liga nacional ganha o nome da liga dele, só por palavra inteira e só
  se um único nome servir (`traduzir_times_da_champions` em
  `coleta/principais.py`).

### A quarta fonte: Flashscore, só de reserva

O FotMob traz os lances do Campeonato Uruguaio, mas nenhuma estatística
(posse, chutes, escanteios); de nove ligas das copas europeias (Eslovênia,
Portugal 2ª, Azerbaijão, Armênia, Geórgia, Cazaquistão, Lituânia, Albânia,
Bósnia), só o placar. O Flashscore traz os números de todas (conferido em
30/09/2026: escanteios, cartões e chutes em todas as nove). Ele entra só
aí: para cada jogo dessas ligas sem números no resumo do FotMob, acha o
mesmo jogo no Flashscore (mesmo placar, horário próximo, nomes parecidos),
lê os números e grava no próprio resumo do FotMob, que o treino de cartões
e escanteios e a conferência já leem. São até 150 jogos por execução; o
jogo recente é tentado de novo por 3 dias, o antigo uma vez só.

A temporada de cada jogo sai de `temporada_do_jogo`: ano civil (Uruguai,
Geórgia, Cazaquistão, Lituânia) ou dupla, de julho a junho (as outras). O
histórico dessas ligas não é pulado por falta de números no FotMob: o
resumo vem, e a reserva completa.

Como o FotMob, não é oficial: é o feed que o site usa, com uma assinatura
fixa (`x-fsign`) no JavaScript dele, e os termos de uso proíbem a raspagem.
Quando mudar, quebra sem aviso, e o Uruguaio volta a ficar sem números,
como antes. Código em `fontes/fonte_flashscore.py`; para ligar outra liga,
uma linha em `RESERVA`.

### Quem é quem no FotMob, e os escudos

Cada liga nossa tem o id dela no FotMob, e cada time nosso, o par dele lá
(`fontes/pares_fotmob.py`): o casamento de nomes dentro da liga, das
mesmas três temporadas que o projeto usa, mais apelidos escritos à mão
para o que ele não acha ("CA Mineiro" = "Atlético-MG", "FC Internazionale
Milano" = "Inter"). Medido na tabela de times: 708 de 725 casam, e todos
os 216 times com jogo marcado. Nenhum par errado entre os de nome bem
diferente, conferidos um a um; o que sobra fica sem par em vez de casar
com o time errado (o "CA Peñarol" uruguaio tem como vizinho mais perto o
"Atletico Penarol" argentino, e fica de fora de propósito).

Dele saem os **escudos** que faltavam: os jogos do FotMob (Série B,
seleções) já vêm com o escudo pelo id do time, e os das divisões das
planilhas, que não trazem escudo nenhum, ganham o do par. Com isso, os 417
jogos do painel têm os dois escudos.

### Desfalques e escalação

A página de cada jogo no FotMob, que o pipeline já lia para saber o árbitro
e o país do estádio, também traz quem está fora (lesão ou suspensão, com a
previsão de volta) e a escalação: a **provável** (nas seleções e nas ligas
grandes), a **do último jogo** (nas sul-americanas menores) ou a
**confirmada**, cerca de uma hora antes do início. Por isso a página é lida
de novo a cada execução nas três horas antes do jogo. O card do jogo mostra
tudo isso, sem custar nenhuma requisição a mais.

**O modelo ainda não usa.** O FotMob apaga os desfalques da página depois
do apito, então não existe histórico para medir quanto um desfalque muda o
placar, e nada entra no modelo sem medição. Desde 27/09/2026 o pipeline
guarda a última leitura de antes de cada jogo nas tabelas `desfalques` (um
jogador por linha, com motivo e previsão de volta) e `escalacoes` do banco.
Com alguns meses de jogos guardados, dá para medir.

Cobertura: Série A, Série B, as ligas sul-americanas, as copas e as
seleções. As ligas europeias da football-data.org ainda não passam pela
página do jogo no FotMob.

### O FotMob como reserva da football-data.org

Se a football-data.org falhar num dia (fora do ar, cota, erro numa
competição), a mesma temporada vem do FotMob, e o pipeline segue. Os dados
são os mesmos: comparados jogo a jogo, a Premier League 2025/26 bateu 380
de 380 placares, e o Brasileirão 2025, 342 de 342.

O cuidado é o nome dos times: se a reserva entregasse "Atlético-MG" onde as
temporadas anteriores têm "CA Mineiro", o time viraria outro para o modelo
e a força dele recomeçaria do zero. Por isso a temporada da reserva vem com
os nomes da football-data.org, pelo par de cada time, e a cada execução
boa os nomes da temporada atual ficam guardados (sem isso, os recém-
promovidos ficavam de fora: 3 dos 20 no Brasileirão 2026). Testado com o
Brasileirão 2026 de verdade: os mesmos 277 jogos encerrados e 20 de 20
nomes iguais aos da football-data.org.

O que não dá para esconder: o id de cada jogo é o do FotMob. Se a
football-data.org voltar no dia seguinte, o mesmo jogo pode ganhar uma
segunda previsão, com o id de lá, e contar duas vezes na medição. O log
avisa com `[RESERVA]` quando isso acontece. Código em
`fontes/reserva_fotmob.py`.

## Gols esperados (xG)

O gol é a chance criada mais a sorte de convertê-la. O **xG** é a chance sem
a sorte: cada finalização vale a fração de vezes que um chute daquela
posição, naquele tipo de jogada, vira gol. Um time que criou 2,1 de xG e fez
0 gols jogou bem e perdeu — o placar guarda só a segunda metade dessa frase.

A fonte é a **Understat**, que serve o mesmo JSON que alimenta o site: uma
chamada por campeonato e temporada, seis campeonatos. A coleta inteira cabe
em duas dezenas de requisições, e fica em cache no disco.

Usamos o **npxG**, que é o xG sem os pênaltis. Um pênalti vale ~0,76 de xG e
depende pouco do jogo criado; incluí-lo inflaria a qualidade de quem só
ganhou uma falta dentro da área.

### Não substitui o gol — mistura com ele

Medido em 7.390 partidas, prevendo cada uma só com o que se sabia antes:

| o que alimenta a força do time | ganho de Brier sobre usar só gols |
|---|---|
| só gols | — |
| 25% xG | +0,58% / +0,34% |
| **50% xG (é o que usamos)** | **+0,87% / +0,50%** |
| 65% xG | +0,88% / +0,50% |
| 80% xG | +0,76% / +0,42% |
| só xG | +0,39% / +0,20% |

Os dois valores são as duas metades do período, medidas separadamente. O
ótimo é achatado entre 0,5 e 0,65, e **xG puro é pior que a mistura** — o gol
carrega informação que o xG perde, como qualidade de finalização.

O ganho aparece nas duas metades e nos cinco mercados testados, dez células
de dez positivas. É pequeno, e é o resultado mais consistente que este
projeto mediu. Configurável em `PESO_XG`.

Uma coisa que **não** entrou: a Understat publica o palpite dela para cada
jogo, e ele bateu o nosso modelo em 19%. Fomos conferir de onde ele sai —
correlaciona **0,94** com um Poisson construído a partir do xG daquela mesma
partida. Ou seja, ele já viu o jogo acontecer. É retrospectivo, não
preditivo, e foi descartado como comparação.

Só 6 campeonatos têm xG. Nos outros, a força do time continua saindo do gol
puro, exatamente como antes.

## Chute a gol e profundidade de construção

Depois do xG, a pergunta virou: o que mais já baixamos e nunca usamos?
Passaram pelo mesmo crivo — correlacionar com o **resíduo** do modelo de gols
(o erro que sobra depois de gol e xG já terem sido considerados) — PPDA,
cartão vermelho, falta e handicap asiático. Só dois sobraram.

**Chute a gol** (football-data.co.uk, a mesma fonte de escanteios e cartões)
e **deep completions** (Understat, passes concluídos perto do gol
adversário — de onde a chance nasce, não a chance em si) correlacionavam
0,11 e 0,13 com o resíduo, contra praticamente zero dos outros quatro. Os
dois entraram no mesmo teste do xG — metade dos jogos treina a reta que
converte a estatística em margem de gols e o peso da mistura, a outra metade
mede o Brier do 1X2 sem ter visto nada disso:

| candidato | peso escolhido | ganho de Brier no teste | amostra |
|---|---|---|---|
| chute a gol | 0,7 | +1,34% | 7.428 jogos, 8 ligas |
| deep completions | 0,6 | +0,94% | 6.228 jogos, 5 ligas |

Nos dois o peso ótimo ficou **no meio** da grade, não numa ponta — é o que
separa sinal próprio de eco do que o modelo já sabe. Diferente do handicap
asiático: ali o peso ótimo foi 1,0 (jogar o modelo fora e usar só o
mercado), sinal de que ele só repetia, melhor, o que gol e xG já diziam — e
usá-lo violaria o princípio deste projeto de calcular a partir de
estatística, não de preço de aposta. Ficou de fora.

O ajuste mexe só na diferença entre os dois lambdas, preservando a soma de
gols esperados que o modelo já calcula, e usa o mesmo motor de escanteios e
cartões (`HistoricoComPeso`, decaído no tempo, encolhido para a média
enquanto a amostra é curta). Código em `modelo/ajustes_de_estilo.py`.

## Fora do normal: o modelo exagera o desvio

No backtest (`ferramentas/medir_desvio.py`, 6.121 jogos, 27/09/2026), de 45%
a 75% de chance, a linha de gol que o modelo põe 4+ pontos **acima** da taxa
do campeonato entregou 3 a 4 pontos a menos do que prometia; a que ele põe 4+
pontos **abaixo** entregou 3 a mais. Acima de 75% o efeito some. O modelo
exagera o quanto um jogo foge do normal. Por ora, o gerador de bilhetes deixa
essas linhas exageradas fora das simples (`bilhetes_automaticos.simples._exagerada`);
puxar a chance de volta para o normal da liga, no próprio modelo, é o passo
seguinte.

## O preço que as casas estavam pedindo (removido)

Até 27/09/2026 o painel pendurava a odd das casas em cada destaque, gravava
no banco e somava o lucro de apostar em cada um. Com as apostas proibidas no
Brasil, nada disso aparecia mais, mas continuava rodando (e baixando o
`fixtures.csv` das casas a cada execução). Saiu. A odd de fechamento das
planilhas ficou, só como régua do modelo (ver "A régua").

## A planilha Excel (removida)

Até 26/09/2026 o pipeline também gerava `futebol_gols.xlsx`, com abas de
ranking e painéis visuais. Ninguém consultava mais - tudo passou pelo
painel - e ela custava 45 a 60 segundos por execução (reabrir o arquivo
para formatar célula por célula). Foi removida junto com o `openpyxl`. O
que ela mostrava continua calculado: a tabela de times é a mesma, e o
histórico fica no `historico.db` (em CSV, sob demanda:
uma exportação à parte).

O painel chegou a ser publicado como página no claude.ai (uma cópia do
`jogos.html` com os escudos embutidos). Com o servidor no Render, isso
deixou de ser necessário, e a ferramenta que preparava a cópia saiu.

## Como ler os indicadores

**Scores (0 a 100)** são normalizados **dentro de cada liga**. Comparar o
`attack_score` de um time inglês com o de um time holandês não significa nada —
cada um foi medido contra os rivais da própria liga.

**Strength (razão)** é o que permite comparação entre ligas. `attack_strength`
de 1.30 quer dizer que o time marca 30% acima da média da própria liga.
`defense_strength` de 0.80 quer dizer que sofre 20% abaixo da média — ou seja,
quanto **menor**, melhor a defesa. Esses são os mesmos insumos que alimentam
modelos de Poisson.

`attack_score` e `vulnerability_score` não compartilham componentes. Um time que
faz muito gol e leva muito gol aparece alto nos dois, mas por motivos medidos
separadamente, não por dupla contagem.

## Limites que valem conhecer

O plano gratuito da football-data.org limita as requisições por minuto. Cada
competição consome uma requisição. Se as abas vierem vazias, verifique o código
da competição e a temporada pedida.

O script inclui um rate limiter e, ao receber um 429, espera o tempo indicado
pela própria resposta e tenta de novo uma vez. Mas ele não sabe quantas
requisições você já gastou hoje — isso está no seu dashboard.

Erro de chave, permissão ou cota (401, 403, 429) interrompe a execução na hora.
Um 404 de uma competição só descarta aquela competição e segue para as
próximas.

## Sobre o uso dos números

Os indicadores descrevem o que **já aconteceu**. Não são probabilidades. Não
consideram odds, escalações, lesões, calendário, importância do jogo nem
mudança de técnico.

Transformar isso em estimativa de probabilidade exigiria um modelo (Poisson com
força de ataque/defesa por mando é o caminho usual, e as colunas `*_strength`
já são os insumos dele). E mesmo com o modelo pronto, o teste não é acertar o
resultado: é a probabilidade estimada ficar acima da implícita na odd com margem
suficiente para cobrir a vigorish da casa — que fica tipicamente entre 5% e 8%
nos mercados de gols e é justamente o que torna o jogo desfavorável no longo
prazo.

## Com o jogo rolando

A previsão de antes do jogo dá os gols esperados dos 90 minutos. Com a bola
rolando, o que importa é quanto disso ainda falta, somado ao placar de
agora, que já está garantido.

### A aba Ao vivo, automática

O servidor lê os jogos quando alguém abre a aba (`servidor/ao_vivo.py` e
`servidor/leitura_ao_vivo.py`): a cada pedido, vê se já passou a hora da
próxima leitura e, se passou, consulta a API. Saiu gol, apitou o intervalo,
começou o segundo tempo, acabou: a cada evento, recalcula a chance de cada
mercado a partir daquele minuto e daquele placar, e a aba **Ao vivo**
pergunta de novo sozinha a cada 30 segundos. Ninguém olhando, nenhuma
requisição. (Até 29/09/2026 havia também um monitor que rodava no PC o dia
inteiro; o PC saiu do projeto.)

Cada card mostra o placar, o minuto, quantos gols ainda devem sair, quem
deve fazer o próximo, cada mercado com a chance de **antes** do jogo ao lado
da de **agora**, e a linha do tempo dos eventos com a chance em cada um.

Como ele se comporta:

- **Uma leitura por minuto** com jogo rolando; fora disso, perto do
  próximo início (no máximo a cada 30 minutos, porque horário muda).
- **Pode ser reiniciado no meio do jogo.** O estado fica em
  `cache/football_data/ao_vivo_estado.json`. Com o jogo já rolando, ele não
  inventa eventos para os gols que já saíram, porque o minuto deles seria
  chute: registra "acompanhando a partir daqui" e segue.
- **O minuto sai do relógio** quando a API não manda: no primeiro tempo, a
  partir do horário de início; no segundo, a partir do instante em que o
  jogo voltou do intervalo.
- **Só acompanha jogo que o painel previu.** Sem os gols esperados de antes
  do jogo, não há chance para recalcular. As 13 competições da API e as
  ligas e seleções do FotMob entram; as divisões das planilhas (sem placar
  ao vivo), não.
- **Evento com a aba fechada** entra na lista só quando alguém abre de novo
  (o placar e a chance de agora estão sempre certos).

### O cálculo, medido

Três escolhas, medidas nos 5.492 jogos do cache com placar de intervalo
(prevendo o segundo tempo aos 45', com os gols esperados calculados só com
o que se sabia na véspera):

- **O tempo é contado em fatia de gols, não em minutos.** 44,5% dos gols
  saíram no primeiro tempo, o mesmo `SHARE_HT_PADRAO` (0,44) que o painel já
  usa. Os acréscimos contam dentro de cada tempo: 47 minutos no primeiro,
  50 no segundo.
- **O total é encolhido para a média da liga (k = 0,45)**, como na
  calibração dos mercados de gols antes do jogo. Sem encolher, o mais de
  2.5 ao vivo perdia 0,5% de log loss; encolher tudo também perdia. A média
  da liga vem dos jogos conferidos no banco, ou da média das previsões
  enquanto houver pouco jogo conferido.
- **Quem está vencendo não desacelera no modelo.** O efeito existe, mas
  mudou o 1X2 em 0,2% e não mexeu nos totais. Ficou de fora.

Não sabe de expulsão, lesão durante o jogo nem pressão em campo: só minuto e
placar. Código em `modelo/ao_vivo.py` (o cálculo), `modelo/acompanhamento.py`
(os eventos) e `servidor/leitura_ao_vivo.py` (a leitura).

## Testes

As partes de cálculo são testáveis sem rede:

```
pip install -r back/requirements-dev.txt
cd back
..\.venv\Scripts\python.exe -m pytest -q --cov --cov-report=term
..\.venv\Scripts\python.exe -m ruff check .
..\.venv\Scripts\python.exe -m mypy
..\.venv\Scripts\lint-imports
cd ..\front && npm run lint && npm test
```

A cobertura (`back/.coveragerc`) mede só o código que vai para produção -
fora os testes e as ferramentas rodadas à mão. Em 30/09/2026: 87,8%. O
piso (`fail_under`, 87) reprova no GitHub o envio que a derruba; sobe
quando ela sobe.

**O ensaio com os dados de produção** (`back/ferramentas/ensaio.py`, job
`ensaio` do workflow Testes): a cada envio, o código novo roda sobre uma
cópia do ramo `dados` - o banco e as abas de agora -, sem internet. Passa
por tudo, não só pelo que mudou: as migrações e a integridade do banco, as
leituras do desempenho e do modal do jogo, cada arquivo de aba no contrato
da tela, os bilhetes do dia montados de novo e lidos iguais do banco, o
`bilhetes.json` remontado, cada rota do servidor (inclusive o ao vivo) e o
vigia. Para rodar à mão: `python ferramentas/ensaio.py <pasta do ramo
dados>`. Existe desde 01/10/2026, quando dois bugs passaram pelos testes
porque só apareciam com os dados de verdade e entre as peças. Pelo mesmo
motivo, `tests/test_bilhetes_ponta_a_ponta.py` leva 16 jogos reais
(`tests/amostras_jogos_do_dia.json`) do gerador até o ao vivo.

As camadas não ficam só no combinado: `lint-imports` (`.importlinter`)
reprova quem importar para cima - `nucleo` < `modelo`/`fontes` < `banco` <
`casos` < `coleta`/`saida` < `pipeline`/`servidor`. No painel, o Biome (`front/biome.jsonc`) faz o mesmo:
componente não busca dados, `util/` não conhece React, `api/` não conhece
tela.

## Como o projeto é organizado

A regra é uma só: **cada pasta depende só das de cima dela.** `nucleo` não
sabe que existem fontes de dados; `modelo` não sabe que existe tela; `saida`
não sabe de onde os números vieram. Trocar uma fonte, ou acrescentar uma
terceira, não toca no modelo.

Desde 29/09/2026, **as regras moram só no Python**: a conferência ao vivo
(`modelo/conferencia_ao_vivo.py`), os rótulos de cada mercado no formato
de casa de aposta (`modelo/passos.py`), a escada de níveis e em que pé
cada bilhete está (`modelo/bilhetes/agora.py`). O servidor manda tudo
pronto - no `bilhetes.json`, no `/api/ao-vivo` e no `/api/jogo` - e a tela
só desenha.

Também desde 29/09/2026, o **modelo só calcula**: recebe os dados e devolve o
resultado, sem abrir banco nem arquivo e sem olhar o relógio (o dia vem de
quem chama). Quem lê o banco e a pasta `bilhetes/`, chama o modelo e grava
o que sai são os **casos de uso** (`casos/`). As entradas de fora passam
por um **contrato** na saída de cada fonte (`fontes/contratos.py`,
pydantic): registro fora do formato para ali, com um aviso. E as camadas
**não usam print**: escrevem em `logging`, e quem roda (os scripts da raiz,
o servidor, as ferramentas) chama `nucleo/registro.configurar()` - o ruff
reprova `print` fora deles.

Três combinados de código (28/09/2026):

- **nomes em português.** O código antigo tem funções em inglês
  (`league_bases`, `expected_goals`); cada uma é traduzida quando o arquivo
  dela já está sendo mexido, nunca numa troca geral. Os campos dos dados
  (`home_win`, `fixture_id`) ficam: são o contrato com a tela;
- **o SQLite só passa por `banco/`** (a exceção é
  `ferramentas/ja_tem_ao_vivo.py`, que roda sem dependência nenhuma);
- **a estrutura do banco muda só por migração**: um passo novo no fim de
  `banco/migracoes.py`, numerado. O número do último passo feito fica
  dentro do arquivo (`PRAGMA user_version`); ao abrir, o banco faz os que
  faltam, cada um numa transação. Passo que já rodou no GitHub nunca muda;
  campo novo no bilhete pede coluna nova, e o teste
  `test_todo_campo_do_bilhete_guardado_tem_coluna` reprova se faltar (em
  01/10/2026 o `roteiro` sem coluna barrou todos os bilhetes da manhã);
- **arquivo que passa de ~500 linhas vira pacote**, com o mesmo nome, e
  função que não cabe numa tela vira etapas com nome. Quem importa não muda.

O `back/`, arquivo por arquivo:

```
atualizar.py            o ponto de entrada: chama as fases na ordem
pipeline/               as fases: coleta, times, extras, prever, relatorio
atualizar_ao_vivo.py    o pipeline leve: só os bilhetes ao vivo (30 em 30 min)

nucleo/                 o que não depende de fonte nem de tela
  opcoes.py             todas as configurações, num lugar só
  poisson.py            a distribuição e o que se pergunta a ela
  forca_dos_times.py    o acumulador com peso que decai no tempo
  forca_mle.py          ataque/defesa por máxima verossimilhança
  forca_entre_ligas.py  quanto vale cada liga, nos jogos continentais
  nomes_de_times.py     casa o nome do time entre fontes diferentes
  registro.py           o log: a mensagem pura na saída padrão

fontes/                 tudo que fala com o mundo lá fora
  contratos.py                 o formato que cada fonte promete (pydantic)
  fonte_football_data_org.py   a API: 13 competições, cota, cache
  fonte_football_data_uk.py    planilhas: odds, escanteios, 14 divisões
  fonte_understat.py           xG, deep completions
  fonte_fotmob/                Série B, outras ligas e seleções (não oficial):
                               rede, ids, ligas, temporadas, jogos, jogo_rolando,
                               antes_do_jogo, pagina_do_jogo
  pares_fotmob.py              quem é quem no FotMob: ligas, times, escudos
  reserva_fotmob.py            o FotMob no lugar da football-data.org, se ela cair
  fonte_eloratings.py          Elo das seleções

modelo/                 de estatística para probabilidade
  tabela_de_times.py    de jogos para uma linha por time
  modelo_de_gols/       o núcleo: ligas (bases e médias), forca (dos times e
                        entre ligas), leitura (confiança), previsoes
  gols/                 as partes do modelo de gols, uma por arquivo:
                        probabilidades, tempos, combinadas, incerteza,
                        entradas, conferencia, calibracao, arbitros, nomes
  ajustes_de_estilo.py  chute a gol e deep completions ajustando o lambda
  escanteios_e_cartoes.py
  resultados_recentes.py  as duas últimas rodadas de cada campeonato
  classificacao.py       colocação na tabela e forma recente (V/E/D)
  bilhetes/             os bilhetes: selecoes, niveis (a escada), guardados
                        (os nomes), conferencia, placar, banca, arquivo, tipos,
                        agora (em que pé cada bilhete está)
  bilhetes_automaticos/ os bilhetes do dia: multiplas, simples, ao_vivo, comum
  ao_vivo.py            o resto do jogo, a partir do minuto e do placar
  acompanhamento.py     de leitura em leitura da API, os eventos do jogo
  revisao.py            depois da rodada: azar ou erro do modelo
  recalibracao.py       a calibração remedida nas previsões conferidas
  selecoes.py           gols esperados de seleções pelo Elo
  conferencia_ao_vivo.py  cada mercado com o jogo rolando: já bateu, já caiu...
  passos.py             cada mercado como passo de bilhete ("Menos de 4.5")

banco/                  a única porta do SQLite: guarda o previsto e confere
                        com o que aconteceu, uma tabela por arquivo
                        (previsoes, mercados, jogos, bilhetes_do_dia); a
                        estrutura, em passos numerados, em migracoes.py

casos/                  os casos de uso: juntam banco, arquivos e modelo
  bilhetes.py           ler (bilhetes/ e banco), conferir, o bilhetes.json
  ao_vivo.py            o ao vivo pronto para a tela: conferência, contagens,
                        passos e o estado de agora dos bilhetes
  bilhetes_automaticos.py  montar e gravar os do dia e os ao vivo
  resultados_recentes.py   as rodadas, com o que previmos
  recalibracao.py       o ajuste da calibração, no disco

coleta/                 as fontes, juntas no formato que o modelo lê
  principais.py         football-data.org e as planilhas
  do_fotmob/            ligas, das_selecoes, historico, complementos, ao_vivo

saida/
  dados_json.py         os dados de cada aba, em dados/*.json
  contrato/             o formato de cada JSON, um arquivo por JSON (pydantic);
                        vira os tipos TypeScript da tela

servidor/               entrega os dados e a tela (FastAPI)
  app.py                as rotas, a compressão, o ao vivo
  seguranca.py          os cabeçalhos de segurança e o limite de senha
  telemetria.py         os erros e as medidas que a tela manda
  jogo.py               o jogo encerrado inteiro, para o modal
  ao_vivo.py            o ao vivo calculado quando alguém abre a aba
  leitura_ao_vivo.py    a leitura dos jogos de hoje, de minuto em minuto
  nuvem.py              na nuvem, os dados vêm do ramo dados do GitHub
  observabilidade.py    os rastros de cada pedido (OpenTelemetry)
```

O `front/`:

```
front/                  a tela (React + TypeScript + Vite)
  src/App.tsx           o esqueleto: menu lateral, cabeçalho, aba aberta
  src/casca/            o que é do app inteiro e busca dados: o menu em
                        árvore, a faixa de conexão, o modal do jogo
  src/navegacao.ts      a rota no endereço (#jogos/campeonato-brasileiro-serie-a)
                        e abrir o modal de um jogo de qualquer tela
  src/util/ligas.ts     nome curto e região de cada campeonato
  src/abas/             uma aba por arquivo (Jogos.tsx, Bilhetes.tsx...):
                        buscam os dados e montam as peças
  src/componentes/      as peças, por área (jogo/, bilhetes/, modal/, aovivo/)
                        e as comuns (Mosaico, Barreira...), cada uma com o
                        seu módulo de CSS ao lado; só desenham o que
                        recebem, não buscam nada
  src/ui/               as peças visuais de mais de uma área: o cartão
                        (bilhete, ao vivo e modal), o passo, o brasão e o
                        relógio, os controles, o painel, os avisos
  src/util/             a lógica sem desenho, com testes: ligas, números e,
                        em bilhetes.ts, só escolher, ordenar e contar - o
                        selo, o resultado, a conferência ao vivo e os
                        rótulos de cada mercado vêm prontos do servidor
  src/api/tipos.ts      o formato de cada JSON de dados/
  src/api/contrato.zod.ts  o mesmo contrato em zod, gerado: cada resposta do
                        servidor e conferida ao chegar (api/consultas.ts)
  src/api/consultas.ts  as consultas ao servidor (TanStack Query)
  src/api/telemetria.ts os erros e as medidas que a tela manda ao servidor
  src/estilos/          os tokens (toda cor mora ali) e a base dos elementos
  dist/                 a tela compilada, que o servidor entrega

ferramentas/
  backtest.py           mede o modelo contra o passado, sem olhar o futuro
  backtest_entre_ligas.py  o fator de liga nos jogos cruzados da Champions
  backtest_selecoes.py  o modelo de Elo, ano a ano
  backtest_mando_copas.py  o mando de campo nas copas

tests/                  um arquivo por módulo, sem rede
config/                 as ligas de cada fonte (ligas_football_data.txt,
                        ligas_fotmob.txt)
bilhetes/               os bilhetes feitos à mão, um JSON por dia
```

Na raiz, fora do Git (o ramo `dados` e o cache do GitHub guardam):

```
dados/                  os dados do painel, um JSON por aba
cache/                  o que se baixa uma vez, uma pasta por fonte:
  football_data/          respostas da API (temporadas passadas e a em
                          andamento, enquanto nenhum jogo dela mudou)
  fotmob/                 temporadas e o resumo de cada jogo encerrado
  mercado/                planilhas da segunda fonte
  xg/                     JSON de xG
  elo/                    ratings das seleções
historico.db            previsões feitas e resultados conferidos
```

### Três decisões que evitam quebrar ao acrescentar coisas

**Uma configuração, um lugar.** Todas as opções vivem em `nucleo/opcoes.py`.
Antes eram 21 chamadas a `os.getenv` espalhadas por 6 arquivos, e **duas
liam a mesma variável em lugares diferentes** — `HALF_LIFE_DAYS` no coletor e
no backtest. Enquanto os valores batiam ninguém percebia; no dia em que um
mudasse, o backtest passaria a medir um modelo que não é o que roda.

**Um cálculo, um lugar.** O acumulador com peso estava escrito três vezes,
com nomes diferentes, e só uma tinha teste. A distribuição de Poisson, duas
vezes, com tetos diferentes e uma sem normalizar. Agora são um `nucleo/` só.
A troca foi verificada contra as versões antigas em 16.081 previsões: zero
diferenças.

**Tradução na entrada.** As linhas da football-data.co.uk viram o formato da
football-data.org em `fonte_football_data_uk.py`. Daí para baixo, nada no
projeto sabe que existem duas fontes.

## Servidor e tela nova

O servidor (`servidor/app.py`, FastAPI) não calcula nada: entrega o que o
pipeline gravou em `dados/` (um JSON por aba: `meta`, `jogos`,
`resultados`, `revisao`, `desempenho`, `bilhetes`), o ao vivo
(`/api/ao-vivo`) e a tela. Quando o pipeline grava dados novos no ramo
`dados`, a próxima visita já vê. `/api/docs` lista tudo.

**Leve para abrir** (desde 28/09/2026; antes cada abertura baixava ~6,5 MB):

- tudo vai comprimido (gzip), e cada arquivo de aba é comprimido uma vez
  por versão e guardado; o navegador pergunta "mudou?" pela etiqueta
  (ETag) e, se não, recebe 304 sem corpo;
- `/api/jogos` entrega só o que o card fechado mostra
  (`saida/contrato.CAMPOS_DA_LISTA`, o tipo `JogoDaLista`): 216 KB
  comprimidos, contra 5,9 MB do `jogos.json` inteiro. O card aberto busca
  o jogo inteiro em `/api/jogos/<id>` (~2 KB);
- o menu lê os campeonatos de cada aba prontos no `meta.json`, e não baixa
  mais os arquivos das abas para contá-los;
- na nuvem, a conferida do ramo `dados` roda numa thread à parte
  (`nuvem.sincronizar_sem_esperar`): nenhum pedido espera o GitHub;
- enquanto os dados chegam, cada aba mostra o esqueleto do que vem
  (`front/src/componentes/Esqueletos.tsx`), na casca dos cards de verdade;
- as listas compridas entram aos poucos (`componentes/AosPoucos.tsx`): 30
  cards, e mais 30 quando o fim chega perto da tela. "Tudo o que já tem
  data" em Jogos: de 738 ms e ~51 mil elementos para 29 ms e ~2 mil.

**Blindada contra travar** (28/09/2026):

- **barreiras de erro** (`componentes/Barreira.tsx`) em volta de cada aba,
  do menu, do modal e de cada card: um dado inesperado apaga só o pedaço
  dele, com "tentar de novo", e nunca mais a tela inteira em branco;
- **prazo** de 20 s por pedido (`api/consultas.ts`): passou, desiste e
  tenta de novo, em vez de esqueleto eterno;
- **faixa de conexão** (`casca/Conexao.tsx`): sem internet ou com o
  servidor sem responder, diz que o que está na tela é guardado, e de que
  horas;
- as abas que não dependem do ao vivo não são redesenhadas a cada leitura
  dele (30 s); a busca filtra um instante depois da letra
  (`useDeferredValue`), e a digitação nunca espera;
- o cache offline (`public/sw.js`) guarda as 6 últimas versões da tela e os
  40 últimos jogos abertos (antes, tudo para sempre).

**Medida do que a pessoa sente** (`api/telemetria.ts` →
`servidor/telemetria.py`): a tela manda ao servidor os erros que as
barreiras pegaram e as Core Web Vitals do Google (biblioteca `web-vitals`):
quanto demora para o principal aparecer (LCP), para um toque responder
(INP), quanto a tela pula (CLS). `GET /api/telemetria` dá o resumo das
últimas 24 horas (percentil 75, a régua do Google) e os últimos erros. Cada
evento também vai para o log do servidor: no Render gratuito, que dorme e
acorda com a memória vazia, o log é o que fica.

**Orçamento de peso** (`front/scripts/orcamento.mjs`, `npm run
orcamento`): o GitHub confere a cada envio o tamanho comprimido da tela (JS
até 130 KB, CSS até 14 KB; hoje 105 e 9). Passou, o envio fica vermelho
antes de chegar ao Render.

A tela (`front/`) é **React + TypeScript**, compilada pelo **Vite**.

O formato de cada JSON que o pipeline grava tem **uma descrição só**, o
contrato em `saida/contrato.py` (pydantic). Dele saem três coisas: o
pipeline confere cada arquivo contra o contrato antes de gravar (fora dele,
a execução para com o nome do campo, e o painel fica com os dados da
execução anterior); `ferramentas/contrato.py` grava o JSON Schema em
`front/src/api/`; e `npm run contrato` gera os tipos TypeScript
(`src/api/contrato.ts`). O GitHub confere a cada envio se os dois lados
estão em dia. Mudou um campo?

```
.venv\Scripts\python.exe back\ferramentas\contrato.py
cd front && npm run contrato && npm run build
``` As consultas ao servidor passam pelo **TanStack Query**, que
guarda as respostas, reaproveita entre as abas, pergunta de novo quando a
pessoa volta para a aba do navegador e relê o ao vivo a cada 30 segundos.
O visual é o do antigo `jogos.html`. Desde 29/09/2026 o CSS de cada
componente é um **módulo** (`Arquivo.module.css`): as classes são dele e
não vazam para o resto (no código, `bt-passo` vira `css.btPasso`). As
camadas (`@layer tokens, base, ui, componentes, casca, telas`, em
`src/estilos/tokens.css`) decidem quem vence, sem guerra de especificidade
e sem `!important`. Toda cor é um token; valor que vem de dado (a largura
de uma barra, a força de uma célula) vai ao CSS como variável
(`--parte`, `--forca`). O `npm run lint` passa o Biome e o Stylelint.

Cada resposta do servidor é conferida contra o contrato ao chegar (zod,
gerado do mesmo JSON Schema dos tipos): nos testes e no `npm run dev`, a
que sai do formato vira erro na tela, com o campo; publicada, a tela segue
e a telemetria avisa. Os testes da tela respondem pelo servidor com MSW
(`src/testes/ambiente.tsx`). As peças de `ui/` e os cartões têm histórias
no Storybook (`npm run storybook`).

A tela compilada também passa num navegador de verdade: `npm run e2e`
(Playwright) abre cada aba, o card, o modal e o menu no celular, e
`npm run lighthouse` mede desempenho, acessibilidade e boas práticas com
piso para cada nota. Os dois usam dados de amostra (`e2e/amostras/`, um
recorte das respostas de verdade), servidos por
`scripts/servidor-de-amostra.mjs` - na CI não há banco nem pipeline.

No servidor, cada pedido pode virar um rastro (OpenTelemetry,
`servidor/observabilidade.py`): liga quando o Render tem
`OTEL_EXPORTER_OTLP_ENDPOINT` (e, se o destino pedir,
`OTEL_EXPORTER_OTLP_HEADERS`); sem elas, nada é carregado.
Para comparar o estilo de antes e depois de uma mudança, `ESTILO_LEGIVEL=1
npx vite build` mantém os nomes das classes.

```
cd front
npm ci              # uma vez
npm run dev         # a tela em http://localhost:5173 (com o servidor na 8000)
npm test            # os testes da tela
npm run build       # compila em dist/ (o Render faz isto a cada envio)
```

O servidor entrega `front/dist`. Os arquivos de `dist/assets` têm o hash
do conteúdo no nome e ficam guardados no navegador; o `index.html` é sempre
conferido, então uma publicação nova aparece na próxima visita.

Até 26/09/2026 a tela era Preact + htm sem build (`web/`); passou para
React + TypeScript no mesmo dia, com o mesmo visual.

O **ao vivo** é calculado pelo próprio servidor quando alguém abre a aba
(`servidor/ao_vivo.py`): a cada pedido, ele vê se já passou a hora da
próxima leitura (a cada minuto com jogo rolando) e, se passou, lê o placar.
Ninguém olhando, nenhuma requisição.

### Na nuvem (Render)

O servidor roda no Render, plano gratuito (`render.yaml`):
os dados vêm direto do ramo `dados` do GitHub (`servidor/nuvem.py`,
conferido a cada 5 minutos) e o ao vivo é calculado lá. Três variáveis
ficam só no painel do Render, nunca no código: `FOOTBALL_DATA_API_KEY`,
`GITHUB_TOKEN` (token fine-grained, só leitura do conteúdo deste
repositório) e `SENHA_DO_PAINEL` (com ela, tudo menos `/saude` pede
senha). O serviço dorme depois de 15 minutos sem visita e leva cerca de um
minuto para acordar.

Dependências só do servidor: `back/requirements-servidor.txt` (o pipeline no
GitHub não precisa delas).

## Automatizar

O projeto roda sozinho, **de 2 em 2 horas** (0h, 2h, 4h ... 22h), no
**GitHub Actions** (`.github/workflows/atualizar.yml`). Cada execução confere os jogos que terminaram e refaz
as previsões com o que mudou (resultado, árbitro, local, Elo). A cota não
pesa: o plano Free limita 10 requisições **por minuto**, não por dia, e
cada execução usa umas 13, espaçadas pelo controle de ritmo.

Por que não de hora em hora: repositório privado tem 2.000 minutos de
Actions por mês de graça. Desde que só se pede de novo a temporada que pode
ter mudado, cada execução leva uns 2 a 3 minutos: doze por dia cabem, 24
ainda não. O cache das fontes que mudam (temporada em andamento do FotMob,
planilhas, Understat, ranking Elo) vale 80% do intervalo
(`HORAS_ENTRE_EXECUCOES` em `nucleo/opcoes.py`), para cada execução baixar
o que é novo.

A cada execução, sem pedir nada: a previsão de todo jogo marcado é guardada
(todos os mercados, com qualquer chance) e congela no apito inicial; todo
jogo encerrado é conferido; e o fim do log traz o **balanço da rodada** -
por liga, gols previstos contra os que saíram, quem venceu, os mercados que
fugiram do esperado e o acerto de todos os mercados por faixa de chance.
Jogo que ainda não terminou fica esperando a próxima execução.

### O vigia

`back/ferramentas/vigia.py` confere o que deveria ter acontecido e não
aconteceu, e o contrário:

- **alerta** (abre a issue "Vigia: algo fora do lugar no pipeline", que
  chega por e-mail): o pipeline sem rodar há mais de 2h50; a última
  execução do Atualizar ou do Ao vivo com falha; erro (Traceback) no log;
  os bilhetes do dia sem sair até as 7h; o backup do dia sem sair até as
  10h; 10 ou mais jogos sem placar 26h depois do início; o banco com
  defeito; e o que o gerador de bilhetes promete nunca fazer (um jogo em
  mais de 4 bilhetes do dia, o mesmo mercado duas vezes, mais de 80 ao
  vivo, bilhete de antes do jogo montado depois do apito);
- **aviso** (só no relatório): falhas antigas das últimas 24h, jogo sem
  placar, mercado parado sem conferir 3 dias depois do jogo, aviso de fonte
  no log, execução lenta, selo ou família fora do esperado, banco grande ou
  ainda não migrado.

Desde 01/10/2026, também os bilhetes de ponta a ponta: a cor de cada um
bate com a conferência, o `bilhetes.json` tem os mesmos bilhetes que o
banco (ontem e hoje), nenhum bilhete decidido (bateu, caiu, anulado) muda
ou some entre uma execução e outra - o Atualizar guarda o `bilhetes.json`
de antes e passa com `--antes` -, e o gerador que falhou é alerta, não só
linha no log. Aguardando com os jogos acabados há mais de 8h é aviso.

Roda no fim de cada execução do Atualizar (mesmo quando ela falha) e, pelo
`vigia.yml`, de 6 em 6 horas: é esse que pega o pipeline que nem começou.
O relatório fica no resumo de cada execução (aba Actions). A issue muda
quando os alertas mudam e fecha sozinha quando tudo volta ao normal. Só
biblioteca padrão: roda sem instalar nada.

### Como está configurado

Cada execução no GitHub começa numa máquina zerada, então o estado mora
fora dela:

- **ramo `dados`** do repositório: o banco (`historico.db`), a calibração
  ajustada, o painel, o log e os detalhes de jogo do FotMob compactados.
  Um commit só, substituído a cada execução - o histórico está dentro do
  banco;
- **backup diário**: a primeira execução de cada dia guarda uma cópia do
  ramo `dados` como artefato (`banco-AAAA-MM-DD`, aba Actions, 30 dias).
  Para voltar a um dia: **Actions -> Restaurar backup -> Run workflow**,
  com a data; a execução seguinte do Atualizar continua dali;
- **cache do Actions**: os outros downloads (`cache*/`). Se sumir, a
  execução seguinte baixa de novo - demora mais, não quebra.

A chave da football-data.org fica nos *secrets* do repositório
(`FOOTBALL_DATA_API_KEY`), nunca no código. O fuso é o de Brasília
(`TZ: America/Sao_Paulo`): às 22h daqui já é amanhã em UTC.

Para rodar fora de hora: aba **Actions -> Atualizar -> Run workflow**. O
"Re-run" de uma execução antiga repete o código daquela execução, não o
mais novo - a primeira linha do log diz qual versão rodou.

Antes de mudar para lá (26/09/2026), o GitHub foi conferido contra o PC:
568 x 568 jogos previstos; as diferenças que sobraram eram dado mais novo
do lado do GitHub. `ferramentas/teste_de_acesso.py` (workflow "Teste de
acesso às fontes") confere se cada fonte responde a partir de lá.

## Próximos passos possíveis

**Combinados, para fazer** (lista de 27/09/2026):

*Quando o histórico das ligas novas terminar de baixar* — cerca de 9 mil
jogos; o log de cada execução diz "histórico do FotMob: ... ainda faltam",
e é quando chegar a zero:

- ~~Flashscore, a segunda parte~~: feita em 30/09/2026 - as nove ligas
  só com placar, o Torneio Intermediário (29/09) e os números **ao vivo**:
  com o jogo rolando, o card e o bilhete ao vivo dessas ligas (Uruguai,
  Série C, as nove) pegam escanteios, chutes e cartões do Flashscore
  (`completar_ao_vivo`, pela página da liga, que embute os jogos do dia).
- ~~Ligas novas fora das copas~~: MLS, Liga MX (Campeonato Mexicano) e
  Brasileirão Série C entraram em 30/09/2026 - as duas primeiras com os
  números do FotMob, a Série C com os do Flashscore.
- **A cota do histórico** (`HISTORICO_POR_EXECUCAO`, 400): fica em 400
  enquanto houver fila (as nove ligas da reserva e as três novas, uns 2
  dias); depois, com o cache cheio, tanto faz.
- ~~A fila do ao vivo~~: conferida em 30/09/2026 - 80 bilhetes ao vivo (o
  máximo) em 28 e 29/09, com o pipeline longo baixando o histórico.

*Depois da pausa de coleta* (5 a 10 dias de bilhetes e previsões):

- **O exagero do desvio** (ver "Fora do normal"): puxar a chance do modelo
  para a média do campeonato no próprio modelo, medido no backtest - o
  filtro das simples é só um remendo.
- **Faltas e impedimentos** como mercados próprios, com os números que os
  resumos guardam desde 27/09/2026.
- **Ler a banca e a calibração dos bilhetes:** em volta de 1.000 ou
  caindo? E as falhas, mais azar ou mais leitura errada?
- **Semáforo de confiança por mercado** (o caminho para o app sugerir
  bilhetes): cada família de mercado, em cada faixa de chance, verde (umas
  300 seleções conferidas e calibrada dentro de ±3 a 5 pontos), amarela
  (aprendendo) ou vermelha (fora). As sugestões, nas abas Bilhetes e Ao
  vivo, só com o que estiver verde.

*Para conferir no GitHub:* os minutos do Actions (Settings → Billing). Se
estiverem altos, cortar as execuções das 2h e das 4h da madrugada.

**Para depois:**

- ClubElo (Elo de clubes, uma segunda régua para conferir o fator entre
  ligas): a API respondeu 502 em 25 e 26/09/2026, com o site no ar. Tentar
  de novo; raspar o site não compensa, porque o fator já está medido em 775
  jogos cruzados.

- Anotações por jogo (expulsão, time reserva...): útil, mas manual demais
  hoje. Retomar se alguma fonte trouxer isso sozinha.
- Painel e avisos no celular: quando as apostas voltarem a ser permitidas
  no Brasil.

**Outras ideias:**

- Preço para dupla chance e "o time marca" — os dois mercados em que o
  modelo foi melhor e os únicos que seguem sem teste contra odd. A Betfair
  bloqueia contas brasileiras desde janeiro de 2025 (conferido nesta sessão);
  sobra o pacote pago da football-data (~€15, add-on de odds)

### Testado e descartado

- **Correção de Dixon-Coles** para 0-0, 1-0, 0-1 e 1-1 (o Poisson puro trata
  os dois ataques como independentes). O rho ótimo (-0,08) tem a forma certa
  e o sinal certo — bate a literatura —, mas o ganho medido no teste nunca
  visto foi **+0,07% de log loss**: real, mas pequeno demais para justificar
  o código e a manutenção a mais. Ficou de fora.
