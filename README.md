# Futebol Gols

Calcula a chance de cada mercado nos próximos jogos de mais de 70 campeonatos,
monta bilhetes com essas chances e confere, jogo a jogo, se o modelo
acertou o que prometeu. Sem dinheiro: os bilhetes e a banca existem para
medir o modelo.

- **Instalar (uma vez):** `instalar.bat`
- **Abrir:** `iniciar.bat`; o painel fica em http://127.0.0.1:8000
- **Código:** `back/` (Python), `front/` (a tela)

**Sumário:** [Como funciona](#como-funciona) ·
[As abas](#as-abas) · [O modelo](#o-modelo) · [Bilhetes](#bilhetes) ·
[As fontes](#as-fontes) · [Operação](#operação) ·
[Desenvolvimento](#desenvolvimento) · [Próximos passos](#próximos-passos)

---

## Como funciona

```
iniciar.bat ──► back/central.py ──┬─► atualizar.py          de hora em hora
                                  ├─► atualizar_ao_vivo.py  de 10 em 10 min
                                  ├─► jogos rolando lidos a cada 2 min, com a aba fechada
                                  ├─► backup do dia e vigia
                                  └─► servidor + tela em http://127.0.0.1:8000
```

**Tudo roda no PC** (desde 23/12/2026; antes era GitHub Actions, cron-job.org
e Render). A central coleta os jogos, refaz as previsões, confere o que
terminou, monta os bilhetes e serve a tela. Só trabalha com a janela aberta;
ao abrir com os dados velhos, atualiza na hora. O GitHub guarda só o código.

| onde (na raiz, fora do Git) | o quê |
|---|---|
| `historico.db` | o histórico inteiro: previsões, conferências e bilhetes |
| `dados/*.json` | o que cada aba mostra |
| `cache/` | os downloads das fontes. Se sumir, a execução seguinte baixa de novo |
| `backups/` | uma cópia por dia (`banco-AAAA-MM-DD.zip`), as últimas 30 |
| `log_atualizar.txt`, `logs/` | o log da última atualização, o do ao vivo e o do vigia |

O histórico de antes ficou no ramo `dados` do GitHub, parado em 16/12/2026. O
`instalar.bat` o traz uma vez (`back/ferramentas/trazer_historico.py`).

---

## As abas

### Jogos

Um card por jogo, fechado por padrão: times, gols esperados e a leitura
mais forte. Aberto, o confronto, as chances e o porquê. Filtros por dia
(abre em "Próximos 3 dias"), campeonato, busca por time (sem acento nem
caixa) e ordem.

- **A leitura, não só o número.** 55% de mais de 2.5 é banal numa liga que
  entrega 54% e é muito numa que entrega 40%. Cada linha mostra quantos
  pontos está acima ou abaixo do que a liga entrega na temporada. A
  etiqueta (*tende a sair gol*, *tende a travar*, *dentro do padrão*) sai
  desse desvio; a **confiança** (alta, média, baixa), do tamanho da
  amostra; o **porquê**, em frases com o dado ("sofre 0,7 por jogo em
  casa, 39% abaixo da liga"), só para o que destoa 25% ou mais. A ordem
  padrão é pelo maior desvio, com a confiança baixa no fim.
- **Colocação e forma.** A colocação na tabela (só a temporada atual,
  desempate por pontos, saldo, gols) e os últimos 5 resultados, que não
  cortam na virada de temporada. Passar o mouse num resultado mostra o
  jogo e a colocação do adversário. Contexto puro: não entra na conta
  (`modelo/classificacao.py`).
- **Desfalques e escalação** (BSD): quem está fora e a escalação
  provável ou confirmada, relida nas 3 horas antes do jogo. O modelo ainda
  não usa: a fonte só mostra os desfalques antes do apito, então o banco
  guarda a última leitura de antes de cada jogo (`desfalques`,
  `escalacoes`) para medir quando houver meses de jogos.

### Ao vivo

Os jogos de hoje com placar, minuto, quantos gols ainda devem sair, cada
mercado com a chance de antes e a de agora, e a linha do tempo dos
eventos. Os números da BSD (posse, chutes, escanteios) entram como contexto do
jogo, não como aposta. O cálculo está em
[O jogo rolando](#o-jogo-rolando).

### Já aconteceram

Uma aba com três vistas, nos botões do cabeçalho: **Placares**, **Errou ou deu
azar?** e **Acerto do modelo**.

#### Placares

As duas últimas rodadas de cada campeonato: gols por jogo, 3 gols ou mais
e vitórias do mandante, cada um contra a média da própria
temporada, e os placares, com **previmos** nos jogos que tinham previsão.
Mostra o que aconteceu, e só: dez jogos não viram tendência.

O número da rodada vem da football-data.org. Nas fontes que não o têm, a
rodada é inferida pela data (fecha quando completa uma rodada de times), e
a tela avisa. Nas fases de copa, o nome da fase (quartas de final...).

#### Errou ou deu azar?

Cada número da rodada contra o que o próprio modelo
esperava, contando a variação natural: gols (desvio de Poisson), cada
mercado (soma de moedas viciadas) e quem venceu (surpresa contra a
surpresa esperada). Três vereditos: dentro do esperado, fora do esperado
(passou de dois desvios; uma rodada em vinte é acaso) e **erro
sistemático** (o desvio se repete em 30+ jogos da liga). Testado com
placares sorteados das chances do modelo (tem que sair "dentro") e com um
modelo que subestima gols de propósito (tem que virar "sistemático").
Código em `modelo/revisao.py`.

#### Acerto do modelo

Se o modelo presta, com as previsões de verdade:

- **acerto do modelo:** Brier, log loss e o **ganho** sobre prever sempre
  a taxa média. Zero é não agregar nada; negativo, atrapalhar;
- **calibração:** quando disse 70%, aconteceu quantas vezes;
- **todos os mercados por faixa de chance**, a **recalibração** automática
  e a **régua** contra a odd de fechamento.

Toda previsão vai ao banco com a versão do modelo e congela no apito
inicial. Conferida, nunca é reescrita: senão a calibração vira autoelogio.

### Bilhetes

O prometido contra o que aconteceu, separado em antes e depois da última
mudança do cálculo (`por_fase`, em `modelo/bilhetes/placar.py`; mudou o
cálculo, muda a data), o placar e os selos de cada forma e nível, o "errar só o
esperado" por faixa de chance, as falhas (azar ou leitura errada) e os
bilhetes de cada dia. Ver [Bilhetes](#bilhetes).

**Compartilhar** (o botão no canto de cada card): a foto de um bilhete, do
jeito do CodeSnap - o card na versão limpa, sem aposta nem retorno (só as
seleções, a chance e a situação), numa moldura com a assinatura do painel.
Vale para qualquer bilhete: a começar, em andamento, fechado ou anulado. No
celular abre o compartilhar do sistema; no computador, copia a imagem (ou
baixa, se o navegador não deixar copiar). A imagem é desenhada no próprio
navegador (`componentes/bilhetes/FotoDoBilhete.tsx`, com o html-to-image
baixado só no primeiro clique), e os escudos vêm pelo servidor
(`/api/escudo`, `servidor/escudos.py`: só dos sites de escudo da BSD e
da football-data.org, e do FotMob nos bilhetes antigos), porque o site deles não deixa outra página copiar a
imagem.

### O jogo encerrado

Um jogo previsto abre um modal (em Já aconteceram, Ao vivo e Bilhetes): o placar ao lado do esperado, cada mercado com ✓ ou ✗, números,
lances, escalação e desfalques. Vem do banco (`/api/jogo/<id>`,
`servidor/jogo.py`), então continua lá depois que o jogo sai do ao vivo.

---

## O modelo

### A base: Poisson com a força dos times

```
gols esperados do mandante = ataque do mandante em casa
                           × defesa do visitante fora
                           × média de gols do mandante na liga
```

Com os dois gols esperados, a distribuição de placares dá todo o resto:
mais/menos, ambas marcam, cada time marcar ou não, 1X2, margem, placar
exato. Combinadas do mesmo jogo somam as células da matriz, **não
multiplicam** as chances: mais de 2.5 (69,7%) e ambas marcam (69,7%)
multiplicados dão 48,6%; somando a matriz, 60,8%.

- **Encolhimento:** time com poucos jogos é puxado para a média da liga
  (`SHRINK_K`, 13 desde 02/10/2026, em `nucleo/opcoes.py`; ver
  [O exagero do desvio](#o-exagero-do-desvio)).
- **Temporadas:** a atual e as 2 anteriores (`SEASONS_BACK`), cada jogo com
  peso que cai pela metade a cada 365 dias (`HALF_LIFE_DAYS`). Em
  setembro, um time europeu passa de 2 jogos em casa para 36 que pesam como
  18. Calibrados por busca em grade no log loss (7.286 jogos, treino e
  teste separados): a meia-vida não mostrou sinal; o encolhimento 8 bateu
  o 6 por +0,22%.
- **Primeiro e segundo tempo:** a fatia dos gols antes do intervalo é de
  cada time (marca e sofre), puxada para a da liga (a Premier League faz
  43% no 1º tempo).
- **Faixa de incerteza** (10% a 90%): 400 sorteios de gols esperados em
  torno do estimado, com desvio de `1/√(gols observados)`. Mesmo 57,7% de
  mais de 2.5: com 20 jogos no mando, 40–72%; com 3, 16–86%. Semente fixa.

### Força por máxima verossimilhança

A razão simples (gols do time ÷ média da liga) não corrige pelo
adversário. Onde a liga tem amostra (60+ jogos, 6+ times), ataque e defesa
vêm de um ajuste conjunto (Dixon-Coles), refeito a cada execução
(`nucleo/forca_mle.py`). Ganho de log loss no 1X2, walk-forward:

| liga | ganho | liga | ganho |
|---|---|---|---|
| Serie A | +1,60% | Premier League | +0,77% |
| Primeira Liga | +1,57% | Champions League | +0,51% |
| Bundesliga | +1,25% | Primera División | +0,47% |
| Ligue 1 | +1,10% | Championship | +0,45% |
| Brasileirão | +0,98% | Eredivisie | **−0,55%** |

### Copas: a força entre ligas

Na Champions, o líder da Eredivisie e o quarto da Premier League podem ter
a mesma força "1,30". Um **fator por liga**, estimado por máxima
verossimilhança nos jogos cruzados (ridge forte), mexe só na **diferença**
entre os gols esperados e preserva a soma (`nucleo/forca_entre_ligas.py`).
Medido com cinco temporadas e as três copas europeias
(`ferramentas/backtest_fator_copas.py`, 775 jogos cruzados), log loss do
1X2 sobre não usar fator:

| jogos cruzados | ganho | intervalo de 90% |
|---|---|---|
| Champions (412) | +5,2% | [+2,7%, +7,9%] |
| Europa League (277) | +7,8% | [+4,5%, +11,1%] |
| Conference League (86) | +3,2% | [−3,5%, +9,9%] |
| **todas (775)** | **+6,0%** | **[+4,0%, +8,0%]** |

Fatores ao fim do período: Premier League 1,19 · Ligue 1 1,15 ·
Bundesliga 1,02 · LaLiga 1,01 · Serie A 0,95 · Eredivisie 0,88 · Liga
Portugal 0,85. Na América do Sul, Brasil 1,28 e Argentina 1,20.

Entra nas competições que juntam ligas diferentes
(`COMPETICOES_CONTINENTAIS`: Champions, Europa League, Conference League,
Libertadores, Sul-Americana e as copas nacionais), quando as duas ligas têm
fator. Jogo assim entra com a confiança um degrau abaixo, e o card avisa.

Mais três regras das copas, todas medidas:

- **Sempre a força da liga nacional**, nunca a campanha na copa. A
  campanha piorou o 1X2 com qualquer peso, e nos gols (336 jogos, cinco
  temporadas) ficou no ruído (`ferramentas/backtest_campanha_gols.py`).
- **O mando, das ligas, na Copa do Brasil:** nas primeiras fases o
  mandante é o time menor, e o mando medido na própria copa sai fraco.
  Trocar pelo das ligas dos dois times: **+1,5%** no 1X2 [+0,1%, +2,8%],
  225 jogos (`COPAS_COM_MANDO_DAS_LIGAS`). Nas continentais, com ida e
  volta, o mando da copa já acertava (+0,1%, ruído), e ficou.
- **O mesmo nome em dois continentes:** o Liverpool inglês e o uruguaio.
  Numa copa europeia vale a liga europeia do time; numa sul-americana, a
  sul-americana (`_linha_nacional`). Todo time das cinco copas deve ter a
  liga nacional no painel (ver [As fontes](#as-fontes)).

### Seleções: gols esperados pelo Elo

Seleções de confederações diferentes quase nunca se cruzam, e a força em
gols fica sem régua comum (o modelo de clubes deu 37% ao Brasil contra a
Austrália). A régua é o **Elo do eloratings.net**:

    log(gols esperados) = a + b × (Elo − Elo do adversário) / 400
                          + h × mando + f × amistoso

Ajustado em 16 mil jogos desde 2010, com o Elo de antes de cada jogo: 400
pontos de Elo multiplicam os gols por 2,03; casa, por 1,20; amistoso, por
0,96. Ano a ano, cada ano com os parâmetros dos anteriores
(`ferramentas/backtest_selecoes.py`):

| ano | jogos | 1X2 com Elo | sem Elo | ganho |
|---|---|---|---|---|
| 2021 | 1.133 | 0,800 | 1,038 | +22,9% |
| 2022 | 988 | 0,911 | 1,043 | +12,6% |
| 2023 | 1.059 | 0,853 | 1,051 | +18,8% |
| 2024 | 1.292 | 0,900 | 1,063 | +15,3% |
| 2025 | 1.035 | 0,820 | 1,049 | +21,8% |
| 2026 | 551 | 0,858 | 1,050 | +18,3% |

O local sai do país do estádio (BSD): no país do
mandante, casa; do visitante, fora; em outro, **campo neutro**. Sem o
estádio, Copa e Eurocopa em campo neutro, menos os anfitriões. A faixa de
incerteza usa o erro medido do Elo (fator 0,23). Código em
`modelo/selecoes.py` e `fontes/fonte_eloratings.py`.

### xG, chute a gol e construção

**xG** (Understat, sem pênaltis, 6 ligas): a força do time mistura gol e
xG (`PESO_XG`, 0,5). Em 7.390 jogos, as duas metades do período medidas
separadamente, ganho de Brier sobre usar só gols:

| o que alimenta a força | ganho |
|---|---|
| 25% xG | +0,58% / +0,34% |
| **50% xG (em uso)** | **+0,87% / +0,50%** |
| 65% xG | +0,88% / +0,50% |
| só xG | +0,39% / +0,20% |

Dez células de dez positivas, e xG puro é pior que a mistura: o gol
carrega qualidade de finalização. O palpite publicado pela Understat foi
descartado como comparação: ele correlaciona 0,94 com o xG da própria
partida (já viu o jogo).

O **chute a gol** entra na conta do jogo de liga, logo abaixo. Até a v9
entravam também as deep completions, mexendo só na diferença entre os gols
esperados; a v10 as deixou de lado.

### O jogo de liga (v10)

Até a v9 o app previa **gols de menos**: 2,69 por jogo onde saíram 2,81, e
em 2026/27, 2,73 onde saíram 2,97. Eram duas causas: a média da liga era a
média dos *times*, e o rebaixado de dois anos atrás contava igual a quem está
jogando; e o futebol passou a ter mais gols em quase toda liga ao mesmo tempo,
o que a média de um ano demora a ver.

Desde 23/12/2026 (`modelo/modelo_de_gols/na_liga.py`), o jogo entre dois
times da mesma liga usa:

- a **média dos jogos** da liga, cada um com o peso da idade;
- a força de cada time nos **gols e nos chutes a gol**, as duas corrigidas
  pelo adversário, com um peso para a soma dos gols e outro, maior, para a
  diferença entre os lados;
- o **nível do momento**: os gols das últimas semanas (meia-vida de 45 dias)
  contra a média, com todas as ligas juntas.

Medido andando no tempo (`ferramentas/backtest_na_liga.py`, 17 ligas), com os
pesos ajustados até 06/2025 e a nota nos 8.633 jogos seguintes:

| log loss | v9 | v10 | ganho |
|---|---|---|---|
| placar | 2,9216 | 2,9106 | 0,0110 ± 0,0016 |
| 1X2 | 1,0056 | 0,9986 | 0,0069 ± 0,0011 |
| mais de 2.5 | 0,6795 | 0,6771 | 0,0024 ± 0,0009 |
| gols por jogo (saíram 2,81) | 2,69 | 2,76 | |

Nas copas e nas ligas sem amostra a conta segue a de antes, só com a média
dos jogos: nas europeias (511 jogos), 3,07 gols previstos em vez de 2,78, e
saíram 3,20. O ganho vale para o **jogo sem odds**: por cima da média das
casas, nada disso acrescentou.

**O que foi medido e ficou de fora** (23/12/2026): o xG por cima de gols e
chutes (2.384 jogos, nada); os desfalques (3.231 jogos, nada); a escalação
(1.164 jogos: titular ausente pesa no placar, mas o ganho, 0,004 ± 0,006,
ainda não se distingue da sorte). Remedir a escalação quando houver uma
temporada inteira guardada.

### Escanteios, cartões, chutes, faltas e defesas

Fora das telas e dos bilhetes desde 23/12/2026 (ver [Bilhetes](#bilhetes));
seguem calculados e conferidos no banco.

**O nível recente** (chutes, chutes no gol e defesas, 23/12/2026): o futebol
de 2026/27 chuta mais, e a memória de um ano demora a notar. O previsto é
multiplicado por quanto a liga tem saído acima dele nas últimas semanas
(meia-vida de 30 dias, 30 jogos no normal), escolhido em 2025 e medido em
6.365 jogos de 2026 (`ferramentas/backtest_extras.py`): o erro das linhas de
chutes cai de 5,0 para 2,5 pontos (log loss +1,07% ± 0,11), chutes no gol de
3,1 para 1,8 e defesas de 2,4 para 1,4. Ainda sobra erro: metade, não tudo.

O mesmo espírito (ataque × defesa × média da liga), com dois ajustes
medidos: **casa e fora juntos** (separar cortava a amostra sem trazer
sinal) e **encolhimento de 30 jogos** (com o dos gols, perdia para a média
da liga). Em 12 mil jogos (escanteios) e 13 mil (cartões), ganho de Brier
sobre a média da liga de +0,73% a +0,82% e +0,87% a +1,35%. Chutes,
chutes no gol, faltas e defesas usam a binomial negativa (chute varia mais
que um Poisson: variância 1,35 vez a média no jogo, 1,77 por time); andando
no tempo, as seis famílias batem com o que saiu a 1-3 pontos por faixa
(`ferramentas/backtest_extras.py`). Código em
`modelo/escanteios_e_cartoes.py`.

### O árbitro

- **Gols:** não há efeito. Descontada a liga (árbitro não troca de
  campeonato), a variação entre os árbitros é menor que a do acaso
  (3.512 jogos, 82% de chance de ser só sorte).
- **Cartões:** há, e entra. O desvio de cada juiz é encolhido como se ele
  tivesse mais 40 jogos na média (`ferramentas/backtest_arbitro.py`, 5.813
  jogos): **+0,50%** no log loss das linhas de 3.5 e 4.5 [+0,26%, +0,72%];
  na Série B, mesma direção. O card mostra quem apita e quanto mexeu.

O árbitro chega antes do jogo pelas planilhas e pela BSD (pelo par de cada
jogo); a football-data.org só o publica depois.

### Calibração

O backtest (`ferramentas/backtest.py`) percorre o histórico em ordem,
prevendo cada jogo só com o que se sabia antes (há teste para isso: é a
única propriedade que não pode falhar). Ele mostrou duas coisas:

- nos **gols**, o modelo quase não ganha da média da liga (−0,9% a −0,4%);
  no **resultado**, ganha bem (+8,8%). A diferença entre dois ataques é
  mais estável que a soma deles;
- o modelo era **confiante demais**: dizia 70–80% de mais de 2.5 e
  acontecia 66,5%.

A v10 passou a encolher a soma dos gols na própria conta; o que sobra fica na
calibração por mercado (`CALIBRACAO`, em
`modelo/gols/calibracao.py`):

```
p_final = média_da_liga + k × (p_modelo − média_da_liga)
```

| mercado | k |
|---|---|
| ambas marcam | 0,35 |
| gols (mais/menos) e quem marca | 1,00 desde a v10 (antes, 0,40 – 0,95) |
| resultado (1X2) | 1,00 (os três juntos, para somar 100%) |

**Recalibrada sozinha** (`modelo/recalibracao.py`): a cada execução, a
inclinação de uma regressão logística do que aconteceu sobre o previsto,
por mercado, nas previsões da versão atual. O k só muda com 500+
previsões, o intervalo de 95% excluindo 1 e afastamento de 0,10 ou mais;
o mercado contrário anda junto. A inclinação não vê o erro de **nível**
(dizer 50% onde acontece 54%), então ele é medido à parte: fora de um
intervalo de 99% e com 2 pontos ou mais, a chance ganha um deslocamento
(no logit, até 0,30). Refeito no passado da v9, ligaria com ~900 jogos e
levaria o erro do mais de 2.5 de 4,7 para 0,1 ponto nos 2.115 seguintes. O
ajuste fica em
`calibracao_ajustada.json`, e a versão gravada em cada previsão leva a
data dele. O 1X2 nunca muda sozinho, só avisa.

**A média das odds é a previsão principal** (desde 23/12/2026,
`modelo/mercado.py`): o jogo que tem a média das casas na BSD tira dela, sem a
margem, os gols esperados dos dois times, e deles saem todas as chances, sem
calibração por cima. O cálculo de gols do app fica para o jogo sem odds, e o
ao vivo parte dos gols esperados da previsão. Medido nos mesmos jogos (5.694,
de 06/2024 a 12/2026, oito ligas): o vencedor certo em 53% contra 50% do
cálculo do app, mais ou menos de 2,5 em 59% contra 56%, o placar entre os três
mais prováveis em 34% contra 32%. A versão gravada é `mercado-v1`, para não se
misturar com a recalibração. A BSD reparte as casas de um jogo em até quatro
médias; o app junta todas, cada uma com o peso das casas que tem
(`fontes/fonte_bsd/odds.py`). Uma casa só já vale: nos 5.242 jogos desde
07/2025 ela errou quase o mesmo que a média, e menos que o cálculo do app. As
odds de 1.5 e 3.5 gols servem só para comparar com o preço da casa: a chance do
jogo segue saindo do resultado e do 2.5.

**A régua** (`ferramentas/backtest_mercado.py`, 5.675 jogos): a odd de
fechamento sem a margem é o melhor palpite público. O modelo erra +3,6% a
mais que ela no 1X2 [+3,1%, +4,2%] e +2,7% no mais de 2.5; misturar o
modelo ao preço piora o preço. É o número a baixar. A vista Acerto do modelo faz a
mesma conta com as previsões de verdade (`modelo/regua.py`).

### O exagero do desvio

Nos jogos que o modelo põe longe do normal da liga, ele exagera: de 45% a
75%, a linha de gol que ele põe 4+ pontos acima da taxa da liga entregou 3
a 4 pontos a menos; a abaixo, 3 a mais (`ferramentas/medir_desvio.py`,
6.121 jogos). Hoje o gerador de bilhetes deixa essas linhas fora
(`comum._exagerada`).

A correção no próprio modelo, medida no backtest: encolhimento dos gols de
8 para **13** reduz o exagero de 3,64 para 1,98 pontos fora da amostra, com
o log loss igual ou melhor (0,6065 → 0,6062). **Aplicada em 02/10/2026**,
no fim da pausa de coleta, com o modelo `poisson-calibrado-v9`. O filtro
dos bilhetes fica até as previsões da v9 confirmarem a medição.

### O jogo rolando

A previsão de antes dá os gols dos 90 minutos; com a bola rolando, vale o
placar de agora mais o que ainda falta. Três escolhas medidas em 5.492
jogos (prevendo o 2º tempo aos 45'):

- o tempo conta em **fatia de gols**, não em minutos (44,5% dos gols saem
  no 1º tempo; acréscimos: 47 e 50 minutos);
- o total é **encolhido para a média da liga (k = 0,45)**: sem isso, o
  mais de 2.5 ao vivo perdia 0,5%;
- quem está vencendo **não desacelera** no modelo (mudava 0,2% no 1X2).

Não sabe de expulsão nem de pressão em campo: só minuto e placar. Código
em `modelo/ao_vivo.py`, `modelo/acompanhamento.py` e
`servidor/leitura_ao_vivo.py`.

**O caminho do placar até a tela** (refeito em 23/12/2026). Medido nesse dia,
em dois jogos: a BSD refaz o placar de minuto em minuto, com o minuto do jogo
1,3 a 2,1 atrás do relógio. Esse atraso é dela; o app soma até ~30 s.

- o servidor lê o placar **a cada 20 s** com a tela aberta e jogo rolando: um
  pedido à BSD traz todos os jogos (`servidor/placar_ao_vivo.py`), inclusive os
  das ligas da football-data.org. **De minuto em minuto**, ou quando um jogo sai
  dessa lista, lê tudo (football-data.org e o dia da BSD): quem começou e
  acabou. Com a tela fechada, a cada 2 minutos. Pode ser reiniciado no meio do
  jogo sem inventar eventos;
- **o relógio** sai da hora em que o tempo começou, que a BSD manda, e anda a
  cada pedido da tela. O minuto do gol e a chance usam o minuto da fonte, que é
  o daquele placar;
- a tela pergunta **a cada 10 s** com jogo rolando, em qualquer aba (30 s sem
  jogo). A resposta sai da memória do servidor;
- as listas e o jogo aberto se atualizam de minuto em minuto, e a tela
  publicada de novo recarrega sozinha quando a pessoa está parada
  (`front/src/api/versao.ts`);
- **retrato velho espera o novo:** se o que o servidor tem passou de dois
  intervalos (aba voltando do segundo plano, servidor acordando), o pedido
  espera a leitura nova em vez de levar o placar de minutos atrás;
- lances e números da BSD: **a cada 60 s por jogo**, todos juntos dentro
  de uma **cota de 16 pedidos por minuto** (`servidor/cota_da_bsd.py`),
  o jogo de dado mais velho primeiro, e o relógio do placar com prioridade.
  Cada jogo custa 2 pedidos, e 1.500 dos 7.500 do dia ficam guardados para
  a coleta. Se a BSD responder **401, 403 ou 429**, nenhum pedido sai por 15 minutos
  (`fontes/fonte_bsd/rede.py`): insistir é o caminho do bloqueio;
- a aba mostra "atualizado há X s".

### O que o modelo não faz

Não considera escalação, lesão, suspensão, peso do jogo, troca de técnico
nem odds. Diz a chance estimada, não se ela é maior que a da casa, e a
margem da casa (5% a 8% nos mercados de gols) é o que torna apostar
desfavorável no longo prazo.

**Testado e descartado:** correção de Dixon-Coles para 0-0/1-1 (+0,07%,
pequeno demais); fator de correção dos cartões (era viés do período, e
piorava fora da amostra); a campanha na copa no lugar da liga; um mando
próprio por tipo de copa.

---

## Bilhetes

Múltiplas montadas com as chances do modelo, todas com **pelo menos 3 jogos**
(`MINIMO_DE_JOGOS`), decisão do dono em 23/12/2026: com menos que isso a casa
paga pouco. Vale para as do dia, as ao vivo e as feitas à mão; as simples e as
de 2 jogos do histórico são de antes. Se as chances
estiverem certas, cada bilhete rende em média o que apostou, e a banca
anda em volta do começo: subindo, o modelo acertou mais do que prometeu;
caindo, prometeu demais. Os mercados são só os que as casas vendem, com o
nome da casa ("Total de Gols", "Chance Dupla" com os dois times).

### A escada: forma e nível

Cada bilhete tem uma **forma** (simples, múltipla, ao vivo) e um **nível**,
pela chance de verdade:

| nível | chance | paga |
|---|---|---|
| barbada | 60% ou mais | até 1,6x |
| equilibrada | 40% a 60% | ~2x |
| zebra | 15% a 40% | 3x a 6x |
| bingo | menos de 15% | 7x ou mais |

O selo do card é forma + nível ("múltipla · zebra"), e cada selo mira 8
bilhetes no dia até ter 30, e 2 depois.

### Os do dia (na véspera, 6h de Brasília)

`modelo/bilhetes_automaticos/` (`multiplas.py`, `comum.py`).
Desde 23/12/2026 saem **um dia antes dos jogos**, como o dono aposta: na
primeira execução depois das 6h, os de amanhã. Os de hoje só saem no próprio
dia se não saíram na véspera (o PC ficou desligado). A chance gravada é a da
hora em que o bilhete saiu.

**Só quatro mercados** (`modelo/mercados_do_app.py`), decisão do dono em
23/12/2026 porque a casa paga mal nos outros: **total de gols** e
**vitória**, no **jogo** e no **1º tempo**. O empate aparece nas telas, para
as chances fecharem 100%, mas não vira bilhete. Os outros mercados seguem
calculados e conferidos no banco, porque bilhetes antigos dependem deles.

São múltiplas nos quatro níveis, as três primeiras montadas antes só com
mercados que têm odd das casas (vitória e 1.5, 2.5 e 3.5 gols): barbada (3 ou 4
seleções de 78% a 93%), equilibrada (63% a 88% cada), zebra (45% a 85% cada) e
bingo, uma estratégia por bilhete, em rodízio. Dia com menos de 3 jogos fica
sem bilhete.

| estratégia | o que testa |
|---|---|
| Favoritos | quem o modelo vê vencendo (50% a 90%) |
| Jogo travado | poucos gols, no jogo ou no 1º tempo |
| Chuva de gols | muitos gols, no jogo ou no 1º tempo |
| Contra a corrente | vitórias possíveis, não favoritas (33% a 50%) |
| Gols no 1º tempo | mais ou menos de 0.5 e 1.5 até o intervalo |
| Na frente no intervalo | quem vence o 1º tempo (30% a 70%) |

**O 1º tempo é só cálculo do app**: a BSD não dá odd dele. Os gols esperados
são os do jogo (das odds, quando há) vezes a fatia do 1º tempo. Medido em
4.500 jogos que não escolheram nada: quem vence o 1º tempo, log loss 1,044
contra 1,089 da taxa fixa; mais de 0.5 previsto em 71,5% e saiu em 73,0%.

A busca prefere o bilhete sem mercado repetido e, entre eles, o **mais
curto**, depois o que tem mais mercados com odd das casas (vitória e 2.5
gols), mais confiança alta e mais perto do alvo. Até 23/12/2026
o comprido ganhava sempre (4,3 seleções na múltipla equilibrada; hoje, quase
sempre 3): cada seleção a mais soma o erro do modelo e a margem da casa. O rodízio põe na frente as
estratégias "acima do esperado" e no fim as "abaixo", sem tirar nenhuma.

**Limites:** só jogo que começa 30+ minutos depois; um jogo em até 4
bilhetes do dia (`MAXIMO_POR_JOGO`), nunca com o mesmo mercado duas vezes
nem com seleções que se contradizem; uma seleção por jogo em cada bilhete.

**Condições do mesmo jogo** (só nos bilhetes antigos e nos feitos à mão): as de gol somam a matriz de placares; cartão
e escanteio com gol são multiplicados e **corrigidos pelo quanto andam
juntos** (`modelo/correlacoes.json`, medidos em 15.505 jogos contra as
chances do modelo, não contra a média da liga; os fortes repetem o sentido
de um ano para o outro, correlação 0,94). Por exemplo, mandante vence por
2+ com 6+ amarelos: fator 0,72 (jogo decidido esfria). A seleção fica
marcada como aproximada.

Palpite do **1º tempo junto com o do jogo todo** soma todo placar do intervalo
com todo placar do 2º tempo (`gols/tempos.py`, `chance_com_os_dois_tempos`).
Medido em 12.000 jogos com os gols das odds, 41 pares: previsto e acontecido a
no máximo 2,4 pontos um do outro (1 ponto na maioria), log loss 0,453 contra
0,473 de multiplicar as duas chances. Multiplicar erra feio: vencer o 1º tempo e
o jogo sai 26,5%, a conta junta diz 26,7% e a multiplicação, 16,1%.

### A cotação da casa

No card do bilhete que ainda não começou, um campo para a cotação da casa.
O app faz **cotação × chance** e diz se paga bem ou mal e quanto volta, em
média, a cada R$ 100 (`modelo/bilhetes/cotacao.py`); até R$ 102 é "o justo". A chance é a de agora,
não a de quando o bilhete foi montado. Só afirma quando **toda** seleção tem a
média das odds das casas (vitória e, quando a BSD tem, 1.5, 2.5 e 3.5 gols, lida
há menos de 12 horas; o 1º tempo não tem odd); sem isso, avisa que é só cálculo do app. A cotação digitada não é
gravada e não muda bilhete, banca nem selo.

### Os ao vivo

`modelo/bilhetes_automaticos/ao_vivo.py`, pela central (de 10 em 10
minutos): três jogos rolando por bilhete, cada um no momento em que está —
**1º tempo** (12' a 42'), **2º tempo** (50' a 70'), **reta final** (71' a
86') —, até 2 bilhetes a cada 30 minutos, nos quatro níveis, até 20 por
dia. Os mesmos quatro mercados, com a chance daquele minuto e daquele placar.
Entram as grandes ligas, copas e seleções (`nucleo/foco.py`).

### A conferência

- **Oficial:** pelo banco (tabela `mercados`), a cada execução do
  pipeline. É a que conta na banca e nos selos.
- **Provisória:** antes dela, o ao vivo confere cada seleção com as mesmas
  regras (`modelo/conferencia_ao_vivo.py`): "já bateu", "já caiu",
  "batendo agora", "falta 1". O que não desacontece (gol feito, linha
  passada) decide antes do fim; resultado e margem, só no apito. O
  servidor manda o estado de todo bilhete de ontem e de hoje
  (`modelo/bilhetes/agora.py`), e o placar do dia na tela mostra "–" até o
  ao vivo responder.
- **Seleção montada depois do início do jogo** é anulada.
- **Jogo cancelado, adiado ou suspenso:** a coleta grava o jogo em
  `jogos_fora_de_jogo`, com a hora em que o viu assim, e a seleção de todo
  bilhete montado antes disso é anulada, nem green nem red. Na múltipla,
  sai da conta e o bilhete segue com as outras; sozinha, o bilhete vira
  **anulado**: a aposta volta, fica fora da banca e dos selos, e o card
  fica na aba, tracejado, com o motivo.
- **O porquê de cada falha**, pelo xG do jogo: se o xG concordava com a
  seleção, foi **azar**; se discordava, **leitura errada**; sem xG, só se
  foi surpresa. Num roteiro, qual parte da história falhou.

### A banca

Fora da tela desde 23/12/2026: ela sobe quando o modelo promete de menos, e
parecia lucro. A conta segue nos cards e na auditoria.

`modelo/bilhetes/banca.py`. Começa em 1.000. Cada bilhete aposta **0,1% da
banca do começo do dia**, que **sai da banca na hora** (fica "em jogo");
se bate, volta a aposta ÷ a chance do bilhete (a odd justa do próprio
modelo); se cai, a aposta já saiu. Não quebra e não dispara: simulado com
~75 bilhetes por dia e o modelo calibrado, 90% dos casos entre 763 e 1.288
em 90 dias; otimista em 3 pontos, cai para ~360. A banca não entra na
escolha dos bilhetes: ela mede o modelo.

### Aprendendo

- **cada selo e estratégia** ganha um veredito pelo que bateu contra o
  esperado, só depois de 30 bilhetes conferidos e só fora de dois desvios
  ("acima" ou "abaixo"); antes, "aprendendo";
- **cada família de mercado** (gols, resultado, margem, cartões,
  escanteios, combinadas...) é medida com todos os mercados conferidos do
  banco, somando o desvio jogo a jogo (mercados do mesmo jogo andam
  juntos);
- **errar só o esperado:** cada seleção conferida por faixa de chance.
  Das de 70%, umas 70% batem; das de 10%, uma em dez.

Um bilhete de 8x a 10x tem ~11% de chance: falha 9 vezes em 10 com o
modelo certo. Os meses de bilhetes mostram onde as chances estão erradas,
e isso dá para corrigir.

**À mão:** na aba Bilhetes, "Montar o meu": escolhe os jogos e os palpites, vê
a chance e quanto deveria pagar, e guarda. Dois palpites do mesmo jogo usam a
chance conjunta, também entre o 1º tempo e o jogo todo. Com menos de 3 jogos
mostra a conta, mas não guarda. Dá para apagar até
o primeiro jogo começar. As regras estão em `modelo/bilhetes/a_mao.py`, e ele
fica no banco com `origem = 'manual'`. Entra na conferência, na banca e nos
selos como os outros. Pelo terminal:

```
python ferramentas/bilhete.py candidatos --min 0.6 --max 0.9
python ferramentas/bilhete.py montar --nome "Múltipla 1" 3005190735:under_3_5 ... (3 jogos ou mais)
```

---

## As fontes

Todas são traduzidas na entrada para o formato da football-data.org: da
coleta para baixo, nada sabe de onde veio cada jogo. Cada fonte passa por
um contrato (`fontes/contratos.py`, pydantic): registro fora do formato
para ali, com aviso.

| fonte | o que traz | ligas |
|---|---|---|
| **football-data.org** (API, plano gratuito) | placares, calendário, intervalo | 13: Premier League, Championship, LaLiga, Serie A, Bundesliga, Ligue 1, Eredivisie, Primeira Liga, Brasileirão, Champions, Libertadores, Copa, Eurocopa (`config/ligas_football_data.txt`) |
| **football-data.co.uk** (planilhas) | escanteios, cartões, chutes, faltas, árbitro antes do jogo, odd de fechamento | 22 divisões europeias; 14 só daqui (Bélgica, Grécia, Turquia, Escócia, 2ªs divisões, 3ª a 5ª da Inglaterra); Bélgica, Grécia, Turquia e Escócia viram previsão, com os jogos marcados da BSD; as outras só dão a força dos times nas copas |
| **BSD** (API de sports.bzzoiro.com, grátis, 7.500 pedidos por dia) | calendário, placares, números, lances, árbitro, estádio, desfalques, escalação, ao vivo | as grandes ligas (pelo par), as copas nacionais e continentais, as seleções, Argentina, México, MLS, Arábia Saudita, o calendário das quatro ligas das planilhas, e as ligas de apoio (`config/ligas_bsd.txt`) |
| **Flashscore** (não oficial, reserva) | placar e números que faltarem | as de `RESERVA` em `fontes/fonte_flashscore.py` |
| **Understat** | xG | 6 ligas |
| **eloratings.net** | Elo das seleções | todas |

Detalhes que importam:

- **football-data.org:** o plano gratuito limita 10 requisições por
  minuto; o pipeline espaça, e um 429 espera o que a resposta manda. Erro
  de chave, permissão ou cota para a execução; 404 de uma competição
  descarta só ela. O `/matches` global ignora o `dateTo`, por isso o
  calendário vem da temporada inteira de cada competição. Temporadas
  encerradas (e os 404 de torneio que não houve) ficam em cache.
- **Temporada:** sempre explícita em `config/` (`PL:2026`): europeias pelo
  ano de início, as de ano civil pelo ano corrente.
- **BSD:** entrou em 23/12/2026 no lugar do FotMob, que fechou a porta para
  programas (desafio do Cloudflare). Pede a `BSD_API_KEY` no `.env`; sem ela,
  ou com o arquivo de ligas vazio, a fonte fica desligada, com aviso. Erro
  vira aviso; temporadas encerradas ficam em cache. O código da linha diz o tipo: número, liga; `C`, copa
  (o nome de cada time vira o da liga nacional dele, pelo id, para levar a
  força de lá); `S`, seleções; `K`, só o calendário e o placar recente de
  uma liga cujo histórico é o das planilhas. Uma liga nova baixa o histórico de números
  aos poucos, 250 jogos por execução (`HISTORICO_POR_EXECUCAO`).
- **BSD como reserva da football-data.org:** se ela cair, a mesma
  temporada vem da BSD, com os nomes da football-data.org pelo par de
  cada time. O id do
  jogo é o da BSD: se a football-data.org voltar, o log avisa
  `[RESERVA]` (`fontes/reserva_bsd.py`).
- **Quem é quem** (`fontes/pares_bsd.py`): cada time nosso tem o par na
  BSD, pelo nome dentro da liga e apelidos escritos à mão ("CA
  Mineiro" = "Atlético-MG"). O que não casa fica sem par em vez de casar
  errado. Daí os escudos e, no Brasileirão, os números e o árbitro da
  BSD.
- **Flashscore:** para cada jogo dessas ligas sem números no resumo da
  BSD, acha o mesmo jogo (placar, horário, nomes parecidos) e grava os
  números no resumo; até 150 jogos por execução. Ao vivo, completa o card
  e o bilhete pela página da liga (`completar_ao_vivo`). Usa a assinatura
  fixa do feed do site e os termos proíbem raspagem: quando mudar, essas
  ligas voltam a ficar sem números. Para ligar outra liga, uma linha em
  `RESERVA` (`fontes/fonte_flashscore.py`).
- **Ids das planilhas:** sem id oficial, o jogo ganha um `sha1` do
  campeonato, data e times, acima de 900 milhões, estável entre execuções.

**O que não deu:** SofaScore (403 na primeira requisição; passar disso
seria burlar controle de acesso), FBref (403, e sem estatísticas avançadas
desde 01/2026), os 16 países extras das planilhas (sem arquivo de jogos
futuros), ClubElo (502 em 25 e 26/09/2026).

---

## Operação

### O dia a dia

`iniciar.bat` abre a central e o navegador; fechar a janela para tudo. Uma
tarefa roda por vez: nunca dois escrevendo o banco. A atualização que falha
tenta de novo em 20 minutos, e o motivo fica no fim do `log_atualizar.txt`,
que também traz o **balanço da rodada**: por liga, gols previstos contra os
que saíram e os mercados fora do esperado.

Mudou o código (`git pull`): rode o `instalar.bat` de novo.

**Fonte que não responde não derruba a execução:** a football-data.org com a
cota estourada espera o tempo que ela pede; se nem assim, e também na BSD e
no Understat, vale a última cópia guardada, sem os jogos que já deviam ter
acabado. Só chave inválida para tudo.

Para abrir no celular, na mesma rede: ponha `SENHA_DO_PAINEL` no `.env`. Sem
senha, o painel só atende o próprio PC.

### Backup

Antes da primeira atualização de cada dia, em `backups/`, e daí para dois lugares
(`back/copias.py`; o vigia avisa se um deles ficar para trás):

- **outro disco**: `D:\Futebol Gols - backups`, as últimas 30
  (`PASTA_DO_OUTRO_DISCO` no `.env` muda o lugar; vazia, não copia);
- **fora do PC**: o repositório **privado** do GitHub com o nome deste e
  `-backup` no fim, um ramo por dia da semana (`dia-1` é segunda). Começa
  sozinho quando o repositório existe; se ele estiver público, nada vai. Só sobe
  o `.zip` do dia, nunca o `.env`.

Para voltar: feche a
central, abra o `.zip` do dia e copie o `historico.db` e a pasta `dados/` por
cima dos da raiz.

### O vigia

`back/ferramentas/vigia.py` confere, depois de cada atualização, o que deveria
ter acontecido e não aconteceu, e o contrário. O relatório fica em
`logs/vigia.md`, e os **alertas** aparecem na janela da central:

- pipeline sem rodar há mais de 2h50; atualização com falha; erro no log; o
  gerador de bilhetes que falhou;
- os bilhetes do dia sem sair até as 7h; o backup sem sair até as 10h;
- 10+ jogos sem placar 26h depois do início; banco com defeito ou grande demais;
- o que o gerador promete nunca fazer: um jogo em mais de 4 bilhetes, o
  mesmo mercado duas vezes, mais de 80 ao vivo, bilhete de antes do jogo
  montado depois do apito;
- os bilhetes de ponta a ponta: a cor de cada um bate com a conferência,
  o `bilhetes.json` tem os bilhetes do banco, e **nenhum bilhete decidido
  muda ou some** entre uma execução e outra.

**Avisos** (só no relatório): jogo sem placar, mercado parado 3 dias, jogo
grande sem a média das odds, aviso de
fonte, execução lenta, selo ou família fora do esperado, bilhete aguardando
com os jogos acabados há 8h.

### Relatórios antigos

O ramo `relatorios` guarda os relatórios diários das rotinas na nuvem até
dezembro de 2026. Elas liam o ramo `dados`, que não é mais atualizado.

### Segredos

Nada disso fica no código:

O `.env` da raiz, fora do Git:

| variável | o quê |
|---|---|
| `FOOTBALL_DATA_API_KEY` | a chave da football-data.org (obrigatória) |
| `BSD_API_KEY` | a chave da sports.bzzoiro.com: copas, seleções, escalações, números e o ao vivo |
| `SENHA_DO_PAINEL` | opcional: libera o painel para a rede de casa, com senha |

---

## Desenvolvimento

### Trabalhando com o Claude Code

O `CLAUDE.md` da raiz guarda os combinados de como mexer no projeto (lido por
toda sessão do Claude Code, inclusive a rotina do relatório). Em `.claude/`:
`settings.json` (a trava que roda as checagens do back e do front, e procura
chave ou token nas linhas novas, antes de qualquer `git push`,
`conferir_antes_do_push.sh` — com o Lighthouse quando o push mexe na tela;
e as permissões dos comandos que só leem) e `skills/` (os comandos
`/relatorio`, `/bilhete`, `/ensaio`, `/auditoria`, `/layout`,
`/revisar-tela`, `/coisa-nova` e `/medir-modelo`). O `/revisar-tela` usa uma
cópia fixa das regras de interface da Vercel (`regras-vercel.md`, commit
434b7f9), que só muda quando alguém a atualiza de propósito.

### Onde fica cada coisa

```
back/                    o Python
  central.py             o programa do PC: servidor, agenda, backup e vigia
  atualizar.py           o pipeline: chama as fases na ordem
  atualizar_ao_vivo.py   o pipeline leve dos bilhetes ao vivo
  pipeline/  servidor/   quem roda: as fases / o FastAPI
  coleta/    saida/      juntar as fontes / gravar os dados de cada aba
  casos/                 os casos de uso: juntam banco, arquivos e modelo
  banco/                 a única porta do SQLite
  modelo/    fontes/     o cálculo / quem fala com o mundo lá fora
  nucleo/                o que não depende de nada: opções, Poisson, força
  ferramentas/           backtests, medições, vigia, ensaio, contrato
  tests/                 os testes, sem rede
  config/                as ligas de cada fonte
  bilhetes/              os bilhetes feitos à mão até 23/12/2026
front/                   a tela: React + TypeScript + Vite
instalar.bat             prepara o PC (uma vez, e quando o código muda)
iniciar.bat              abre a central
```

As camadas do `back/`: cada uma só usa as de baixo, e o `lint-imports`
(`.importlinter`) reprova o contrário. Por dentro:

```
nucleo/        opcoes (toda configuração), poisson, forca_dos_times (o
               acumulador com peso no tempo), forca_mle, forca_entre_ligas,
               nomes_de_times, registro (o log)
fontes/        contratos, fonte_football_data_org, fonte_football_data_uk,
               fonte_bsd/ (rede, ids, ligas, temporadas, jogos,
               jogo_rolando, antes_do_jogo, pagina_do_jogo), fonte_flashscore,
               fonte_understat, fonte_eloratings, pares_bsd, reserva_bsd
modelo/        tabela_de_times, modelo_de_gols/ (ligas, força, leitura,
               previsões, na_liga), gols/ (probabilidades, tempos, combinadas,
               incerteza, conferência, calibração, árbitros, do_placar),
               escanteios_e_cartoes, selecoes, ao_vivo,
               acompanhamento, conferencia_ao_vivo, passos (cada mercado
               como passo de bilhete), classificacao, resultados_recentes,
               revisao, recalibracao, regua, historias, bilhetes/ (seleções,
               níveis, conferência, placar, banca, arquivo, tipos, agora),
               bilhetes_automaticos/ (multiplas, ao_vivo, comum)
banco/         conexao, migracoes, previsoes, mercados, jogos (o antes e o
               depois de cada jogo, os cancelados), detalhes_do_jogo,
               bilhetes_do_dia
casos/         bilhetes, bilhetes_automaticos, ao_vivo, resultados_recentes,
               recalibracao, identidade (o mesmo jogo em várias fontes)
coleta/        principais (football-data.org e planilhas), da_bsd/,
               do_flashscore (placar de reserva)
saida/         dados_json (um JSON por aba), contrato/ (o formato de cada um)
pipeline/      coleta, times, extras, prever, relatorio
servidor/      app (rotas, compressão), ao_vivo e leitura_ao_vivo, jogo,
               seguranca, telemetria, observabilidade
```

```
front/src/
  App.tsx        a casca: menu, cabeçalho e a aba aberta (cada aba é
                 baixada só quando é aberta)
  navegacao.ts   a rota no endereço (#bilhetes, #jogos/campeonato-...)
  casca/         o que é do app inteiro: menu, faixa de conexão, modal do jogo
  abas/          uma aba por arquivo: busca os dados e monta as peças
  componentes/   as peças por área (jogo/, bilhetes/, modal/, aovivo/) e as
                 comuns (Mosaico, Barreira, AosPoucos, Esqueletos); só
                 desenham o que recebem
  ui/            peças visuais de mais de uma área (cartão, passo, brasão)
  util/          lógica sem desenho, com testes (ligas, números, bilhetes)
  api/           consultas (TanStack Query), o contrato (gerado) e a
                 telemetria
  estilos/       os tokens (toda cor mora ali) e a base
```

### Combinados de código

- **Nomes em português.** Funções antigas em inglês são traduzidas quando
  o arquivo é mexido. Os campos dos dados (`home_win`, `fixture_id`)
  ficam: são o contrato com a tela.
- **As regras moram só no Python.** A conferência ao vivo, os rótulos de
  cada mercado, a escada de níveis e o estado de cada bilhete vêm prontos
  do servidor; a tela só desenha.
- **O modelo só calcula:** não abre banco nem arquivo e não olha o relógio.
  Quem lê, chama o modelo e grava são os casos de uso (`casos/`).
- **O SQLite só passa por `banco/`** (a central só o copia no
  backup). Tipos completos (mypy estrito) em `banco/` e
  `casos/`.
- **Sem `print` nas camadas:** `logging`, configurado por quem roda
  (`nucleo/registro.configurar()`); o ruff reprova.
- **Uma configuração, um lugar** (`nucleo/opcoes.py`) e **um cálculo, um
  lugar** (`nucleo/`).
- **Arquivo com mais de ~500 linhas vira pacote** com o mesmo nome; função
  que não cabe numa tela vira etapas com nome.
- **Na tela:** CSS modules com camadas (`@layer tokens, base, ui,
  componentes, casca, telas`), toda cor é token, sem `!important`; o
  Biome reprova componente que busca dado, `util/` que conhece React e
  `api/` que conhece tela.

### O banco

SQLite (`historico.db`), uma tabela por assunto: `previsoes`, `mercados`
(cada mercado de cada previsão, conferido), `antes_do_jogo` e
`depois_do_jogo` com `lances`, `estatisticas`, `escalacoes`,
`escalacao_titulares`, `desfalques` e `previsao_extras`, os bilhetes
(`bilhetes`, `bilhete_selecoes`, `bilhete_partes`) e
`jogos_fora_de_jogo`, `odds_do_mercado` (a média das odds: abertura, última
antes do jogo e fechamento, do resultado e de 1.5, 2.5 e 3.5 gols), mais `jogos_fontes`: o mesmo jogo visto por cada fonte
(football-data.org, BSD, planilha, Flashscore; FotMob até 12/2026), com o placar de cada uma.

**Um jogo, várias fontes, um placar** (`fontes/identidade_do_jogo.py`,
`casos/identidade.py`): a previsão nasce com o id da fonte que listou o jogo,
mas é conferida pelo *jogo* — liga, dia em Brasília (±1) e nomes (nome igual
vence nome que só contém o outro). O placar vale pela precedência
football-data.org, BSD, FotMob, planilha, Flashscore (o Flashscore só entra onde
nenhuma outra tem, `coleta/do_flashscore.py`); as estatísticas, BSD, FotMob,
Flashscore, planilha. Cada placar guarda a fonte (`previsoes.fonte_do_placar`),
e fontes que discordam não escolhem calado: log e aviso do vigia
(`vigia_regras/fontes.py`).

**A estrutura muda só por migração:** um passo novo no fim de
`banco/migracoes/` (pacote), numerado. O número do último feito fica no arquivo
(`PRAGMA user_version`); ao abrir, o banco faz os que faltam, cada um numa
transação. Passo que já rodou nunca muda. Campo novo no bilhete pede
coluna nova, e `test_todo_campo_do_bilhete_guardado_tem_coluna` reprova se
faltar. Para provar que uma refatoração não muda nada: rodar o código
velho (um `git worktree` do commit anterior) e o novo sobre uma cópia do
banco de produção e comparar as saídas byte a byte.

### O contrato entre o back e a tela

O formato de cada JSON tem uma descrição só: `saida/contrato/` (pydantic).
O pipeline confere cada arquivo antes de gravar (fora do formato, a
execução para e o painel fica com os dados anteriores);
`ferramentas/contrato.py` grava o JSON Schema em `front/src/api/`; `npm
run contrato` gera os tipos TypeScript e o zod, que confere cada resposta
ao chegar na tela. `contrato.py --conferir` diz se os dois lados estão em dia. Mudou
um campo:

```
python back/ferramentas/contrato.py
cd front && npm run contrato
```

### Testes

```
pip install -r back/requirements.txt -r back/requirements-dev.txt
cd back
python -m pytest -q --cov        # testes e cobertura (piso 87%)
python -m ruff check .
python -m mypy
lint-imports
python ferramentas/ensaio.py <pasta com historico.db e dados/>

cd front
npm ci
npm run lint && npm test && npm run build
npm run e2e && npm run lighthouse && npm run orcamento
npm run storybook
```

O que cada checagem cobre (as do back e do front rodam antes de cada push,
`.claude/conferir_antes_do_push.sh`):

- **back:** ruff, mypy, camadas e os testes com cobertura. A cobertura mede
  só o código de produção (`back/.coveragerc`) e reprova abaixo do piso; e
  `pip-audit` nas dependências do pipeline e do servidor (falha conhecida
  reprova);
- **ensaio com os dados de produção** (`ferramentas/ensaio.py`): o código
  novo sobre uma cópia do banco e das abas, sem internet. Migrações e
  integridade, leituras do Desempenho e do modal, os 6 arquivos das abas no contrato,
  os bilhetes do dia montados de novo e lidos iguais, o `bilhetes.json`
  remontado, cada rota do servidor (o ao vivo com o estado de todo bilhete
  recente) e o vigia. Existe porque bugs que só aparecem com os dados de
  verdade e entre as peças passam pelos testes de cada peça. Pelo mesmo
  motivo, `tests/test_bilhetes_ponta_a_ponta.py` leva 16 jogos reais do
  gerador até o ao vivo. **Coisa nova (aba, rota, arquivo) ganha etapa no
  ensaio e regra no vigia;**
- **front:** `npm audit` no que vai para o site (falha alta reprova), os
  tipos do contrato em dia, Biome e Stylelint, os testes
  (Vitest, com o servidor simulado pelo MSW), o build, o Storybook, o
  Playwright em cada aba, o card, o modal e o menu no celular, o
  Lighthouse (piso 90 em desempenho) e o **orçamento de peso**
  (`scripts/orcamento.mjs`: a entrada até 115 KB de JS e 10 KB de CSS
  comprimidos; tudo, 140 e 17). O e2e e o Lighthouse usam um recorte das
  respostas de verdade (`e2e/amostras/`), servido comprimido como em
  produção (`scripts/servidor-de-amostra.mjs`).

### O servidor e a tela

O servidor (`servidor/app.py`, FastAPI) não calcula as abas: entrega o que
o pipeline gravou (`/api/meta`, `/api/jogos`, `/api/resultados`,
`/api/revisao`, `/api/desempenho`, `/api/bilhetes`), o jogo inteiro
(`/api/jogos/<id>`), o jogo encerrado (`/api/jogo/<id>`), o ao vivo
(`/api/ao-vivo`), a cotação da casa contra a chance do bilhete
(`/api/cotacao/<id>`) e a tela compilada. `/api/docs` lista tudo.

- **Leve:** tudo comprimido uma vez por versão, com ETag (304 sem corpo
  quando nada mudou). `/api/jogos` leva só o que o card fechado mostra
  (~216 KB comprimidos, contra ~6 MB do arquivo inteiro). Cada aba é
  baixada quando é aberta, com o esqueleto do que vem; listas compridas
  entram de 30 em 30.
- **Blindada:** barreiras de erro em cada aba, no menu, no modal e em cada
  card (um dado inesperado apaga só aquele pedaço); prazo de 20 s por
  pedido; faixa de conexão que diz de que horas é o que está na tela;
  cache offline (`public/sw.js`) das últimas versões.
- **Medida:** a tela manda os erros e as Core Web Vitals (LCP, INP, CLS)
  para `/api/telemetria`, que dá o resumo de 24h. OpenTelemetry
  (`servidor/observabilidade.py`) só liga com `OTEL_EXPORTER_OTLP_ENDPOINT`.

Para mexer na tela com o servidor local: `npm run dev` (porta 5173, com o
servidor na 8000).

---

## Próximos passos

**Combinados:**

- **Medir a v10** (desde 23/12/2026): os gols previstos seguem os que saem, e
  o exagero do desvio caiu como no backtest? Se sim, tirar o filtro das linhas exageradas das
  simples. E ler a banca e as falhas dos bilhetes (mais azar ou mais
  leitura errada?).
- **Primeiro e segundo tempo** acima do esperado (50,2% previsto, 54,9%
  aconteceu em 1.026 mercados, 02/10/2026): os mercados de gol por tempo
  saem mais do que o modelo diz. Investigar a fatia de gols de cada tempo.
- **Auditoria dos bilhetes** quando todo selo tiver 30+ conferidos.
- **Semáforo de confiança** (o caminho para o app sugerir bilhetes): cada
  família de mercado, em cada faixa de chance, verde (~300 seleções
  conferidas e calibrada dentro de ±3 a 5 pontos), amarela (aprendendo)
  ou vermelha. As sugestões só com o verde.
- **Faltas e impedimentos** como mercados próprios, com os números
  guardados desde 27/09/2026.
- **Desfalques no modelo**, quando houver meses de jogos com a leitura de
  antes guardada.

**Para acompanhar:** o histórico das ligas novas (o log diz "histórico da
BSD: ... ainda faltam"), o selo "ao vivo · bingo" acima do esperado (a
amostra ainda é pequena) e os minutos do Actions (Settings → Billing).

**Para depois:** ClubElo como segunda régua do fator entre ligas;
preço para dupla chance e "o time marca" (os mercados em que o modelo foi
melhor e sem teste contra odd; a Betfair bloqueia contas brasileiras desde
01/2025); avisos no celular, se as apostas voltarem a ser permitidas no
Brasil.
