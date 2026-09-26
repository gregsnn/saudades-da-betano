"""
O sistema de design do painel.

Um arquivo so para tudo que e medida, cor e tipografia. Antes isto morava
numa string de quinhentas linhas dentro do gerador de HTML, e mexer numa cor
significava rolar por dentro de outro arquivo.

Tres decisoes sustentam o resto:

**Cor carrega identidade, nao enfeite.** Mandante e azul, visitante e laranja,
em toda a pagina - na barra de quem ganha, no numero de gols esperados, na
matriz de placares. Sao os slots 1 e 2 de uma paleta validada para daltonismo
(separacao CVD de 9,4 no verde-vermelho, contra um piso de 8). Verde, ambar e
vermelho ficam reservados para estado - acima do normal, atencao, abaixo - e
nunca viram "mais uma serie".

**O empate e o meio, nao uma terceira cor.** Quem ganha e uma escala
divergente: azul de um lado, laranja do outro, cinza neutro no meio. Dar ao
empate uma cor propria faria ele competir por atencao com os dois lados.

**Numero e tipografia, nao decoracao.** Os gols esperados sao o unico numero
grande do card; todo o resto se organiza em volta dele. Tudo que e numero usa
algarismo tabular, para as colunas nao dancarem quando o valor muda.
"""

ESTILO = r"""<style>
  /* ==================================================================
     TOKENS
     ================================================================== */
  :root {
    /* Superficies: cinco degraus, do fundo ao card levantado. Mais de
       cinco e ninguem distingue; menos e tudo fica chapado. */
    --fundo: #0b0d12;
    --fundo-2: #0f1218;
    --sup-1: #151922;
    --sup-2: #1b2029;
    --sup-3: #222834;
    --linha: #262c38;
    --linha-forte: #38414f;

    /* Tinta: tres niveis. O terceiro e para o que so precisa estar la. */
    --ink: #f2f5f9;
    --ink-2: #9aa4b5;
    --ink-3: #626c7d;

    /* Identidade. Mandante e visitante, sempre os mesmos dois. */
    --casa: #4a95ee;
    --casa-forte: #7db3f4;
    --casa-fraca: #1d4a80;
    --fora: #d95926;
    --fora-forte: #f08a52;
    --fora-fraca: #5c290f;
    --neutro: #4e5768;

    /* Estado. Reservados: nunca viram serie de dado. */
    --bom: #34d399;
    --alerta: #fbbf24;
    --ruim: #fb7185;

    /* Raios e espacos */
    --r-g: 18px;
    --r-m: 12px;
    --r-p: 8px;
    --r-mini: 5px;

    --esp-1: 4px;
    --esp-2: 8px;
    --esp-3: 12px;
    --esp-4: 16px;
    --esp-5: 24px;
    --esp-6: 32px;

    --larg: min(1360px, 100%);

    /* Escala tipografica. Cada degrau cresce com a tela, sem breakpoint. */
    --t-mega: clamp(38px, 3.4vw + 22px, 62px);
    --t-g: clamp(20px, 0.8vw + 17px, 27px);
    --t-m: clamp(15px, 0.3vw + 14px, 17px);
    --t-base: clamp(13.5px, 0.2vw + 13px, 15px);
    --t-p: clamp(11.5px, 0.14vw + 11px, 12.5px);
    --t-pp: clamp(10px, 0.1vw + 9.7px, 11px);

    --fonte: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto,
             "Helvetica Neue", Arial, sans-serif;

    --sombra: 0 1px 2px rgba(0,0,0,.4), 0 8px 24px -12px rgba(0,0,0,.6);
    --transicao: 160ms cubic-bezier(.4, 0, .2, 1);
  }

  * { box-sizing: border-box; }

  html { -webkit-text-size-adjust: 100%; }

  body {
    margin: 0;
    background: var(--fundo);
    /* Duas luzes frias no topo: dao profundidade sem virar gradiente
       colorido, que competiria com a cor dos dados. */
    /* Sem attachment fixo: numa pagina longa, um fundo fixo forca o
       navegador a recompor a cada rolagem e pode piscar ou sumir em
       alguns motores de renderizacao. O brilho decai bem antes da
       dobra, entao rolar com ele nao muda nada visivel mesmo assim. */
    background-image:
      radial-gradient(1100px 520px at 12% -12%, #16233a 0%, transparent 62%),
      radial-gradient(900px 440px at 88% -8%, #221a2e 0%, transparent 58%);
    background-repeat: no-repeat;
    color: var(--ink);
    font-family: var(--fonte);
    font-size: var(--t-base);
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }

  /* Todo numero usa algarismo tabular: sem isso as colunas dancam quando
     o valor muda de 1 para 8. */
  .num, .valor, table, .mega, .stat b, .odd, .placar-gols {
    font-variant-numeric: tabular-nums;
    font-feature-settings: "tnum" 1;
  }

  ::selection { background: var(--casa); color: #fff; }

  /* Foco visivel, sempre. Navegar por teclado nao pode ser adivinhacao. */
  :focus-visible {
    outline: 2px solid var(--casa-forte);
    outline-offset: 2px;
    border-radius: var(--r-p);
  }

  /* Nao ha elemento embrulhando a pagina: a largura maxima vai direto nos
     filhos do body - header e as quatro telas (uma visivel por vez). */
  body > header,
  body > section {
    width: var(--larg);
    margin-inline: auto;
    padding-inline: clamp(14px, 2.4vw, 32px);
  }
  body > section { padding-bottom: var(--esp-6); }

  /* ==================================================================
     CABECALHO
     ================================================================== */
  header {
    padding: clamp(26px, 4vw, 48px) 0 var(--esp-4);
  }
  h1 {
    margin: 0;
    font-size: var(--t-g);
    font-weight: 800;
    letter-spacing: -.02em;
  }
  h1 .ponto { color: var(--casa); }
  .sub {
    margin-top: var(--esp-2);
    color: var(--ink-2);
    font-size: var(--t-p);
    max-width: 78ch;
  }

  /* Navegacao: controle segmentado, nao botoes soltos. */
  .nav {
    display: inline-flex;
    gap: 2px;
    margin-top: var(--esp-4);
    padding: 3px;
    background: var(--sup-1);
    border: 1px solid var(--linha);
    border-radius: 999px;
    /* No celular as seis abas nao cabem: a barra rola dentro dela mesma,
       em vez de alargar a pagina inteira. */
    max-width: 100%;
    box-sizing: border-box;
    overflow-x: auto;
    scrollbar-width: none;
  }
  .nav button { flex-shrink: 0; white-space: nowrap; }
  .nav button {
    appearance: none;
    border: 0;
    background: transparent;
    color: var(--ink-2);
    font: inherit;
    font-size: var(--t-p);
    font-weight: 700;
    padding: 7px clamp(12px, 1.6vw, 20px);
    border-radius: 999px;
    cursor: pointer;
    white-space: nowrap;
    transition: color var(--transicao), background var(--transicao);
  }
  .nav button:hover { color: var(--ink); }
  .nav button.atual {
    background: var(--sup-3);
    color: var(--ink);
    box-shadow: var(--sombra);
  }
  .nav .conta {
    display: inline-block;
    margin-left: 5px;
    padding: 1px 6px;
    border-radius: 999px;
    background: var(--casa-fraca);
    color: var(--casa-forte);
    font-size: var(--t-pp);
    font-weight: 800;
  }

  /* ==================================================================
     CONTROLES
     ==================================================================
     Um painel so, com duas fileiras: os atalhos de dia em cima (quando
     existem) e a busca com os selects embaixo, separados por uma linha
     fina. Antes cada campo flutuava solto direto no fundo da pagina -
     sem superficie nenhuma agrupando eles, o que e o motivo mais comum
     de um formulario parecer "sem design".
     ================================================================== */
  .controls {
    display: flex;
    flex-direction: column;
    gap: var(--esp-3);
    margin-bottom: var(--esp-4);
    padding: var(--esp-3);
    background: var(--sup-1);
    border: 1px solid var(--linha);
    border-radius: var(--r-m);
  }

  .chips { display: flex; flex-wrap: wrap; gap: 7px; }
  .chip {
    appearance: none;
    padding: 7px 14px;
    border-radius: 999px;
    border: 1px solid var(--linha);
    background: var(--sup-2);
    color: var(--ink-2);
    font: inherit;
    font-size: var(--t-p);
    font-weight: 700;
    cursor: pointer;
    transition: all var(--transicao);
  }
  .chip:hover {
    border-color: var(--linha-forte);
    background: var(--sup-3);
    color: var(--ink);
  }
  .chip.on {
    background: var(--casa);
    border-color: var(--casa);
    color: #05121f;
    /* Um halo sutil na cor do mandante: o mesmo azul que identifica tudo
       o mais na pagina, entao o filtro ativo nao parece um elemento
       novo, so o mesmo sistema aplicado a um botao. */
    box-shadow: 0 0 0 3px var(--casa-fraca);
  }

  /* A fileira de baixo so ganha separador quando ha chips acima dela -
     na aba de resultados, que nao tem atalho de dia, ela e a unica linha
     e nao precisa de divisoria. */
  .chips + .barra-filtros {
    padding-top: var(--esp-3);
    border-top: 1px solid var(--linha);
  }

  .barra-filtros {
    display: flex;
    flex-wrap: wrap;
    gap: var(--esp-2);
  }

  .busca, select {
    appearance: none;
    background: var(--sup-2);
    border: 1px solid var(--linha);
    border-radius: var(--r-p);
    color: var(--ink);
    font: inherit;
    font-size: var(--t-p);
    padding: 9px 13px;
    line-height: 1.3;
    transition: border-color var(--transicao), background var(--transicao);
  }
  .busca:hover, select:hover { border-color: var(--linha-forte); }
  .busca:focus, select:focus {
    border-color: var(--casa);
    background: var(--sup-3);
    outline: none;
  }

  /* Lupa embutida no campo de busca - nao precisa de markup extra, e um
     background-image posicionado atras do texto. */
  .busca {
    flex: 2 1 220px;
    min-width: 160px;
    padding-left: 36px;
    background-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20width='16'%20height='16'%20viewBox='0%200%2016%2016'%20fill='none'%20stroke='%23747f92'%20stroke-width='1.6'%20stroke-linecap='round'%3E%3Ccircle%20cx='7'%20cy='7'%20r='5'/%3E%3Cpath%20d='M11%2011l4%204'/%3E%3C/svg%3E");
    background-repeat: no-repeat;
    background-position: 12px center;
  }
  .busca::placeholder { color: var(--ink-3); }
  .busca[type="search"]::-webkit-search-cancel-button { cursor: pointer; }

  /* Seta unica e nitida no lugar do truque de dois gradientes cruzados,
     que ficava borrado em telas de densidade normal. */
  select {
    flex: 1 1 210px;
    min-width: 150px;
    cursor: pointer;
    padding-right: 34px;
    background-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20width='12'%20height='12'%20viewBox='0%200%2012%2012'%20fill='none'%20stroke='%23747f92'%20stroke-width='1.7'%20stroke-linecap='round'%20stroke-linejoin='round'%3E%3Cpath%20d='M3%204.5l3%203%203-3'/%3E%3C/svg%3E");
    background-repeat: no-repeat;
    background-position: right 13px center;
    text-overflow: ellipsis;
  }

  /* "Mais filtros": um <details>, nao um botao - a marca padrao do
     navegador sai e entra uma seta que gira ao abrir, no mesmo estilo
     visual dos selects ao lado dela. */
  .mais-filtros {
    border: 1px solid var(--linha);
    border-radius: var(--r-p);
    background: var(--sup-2);
    transition: border-color var(--transicao), background var(--transicao);
  }
  .mais-filtros:hover { border-color: var(--linha-forte); }
  .mais-filtros[open] { background: var(--sup-3); border-color: var(--linha-forte); }
  .mais-filtros > summary {
    list-style: none;
    cursor: pointer;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 9px 13px;
    color: var(--ink-2);
    font-size: var(--t-p);
    font-weight: 700;
    user-select: none;
  }
  .mais-filtros > summary::-webkit-details-marker { display: none; }
  .mais-filtros > summary:hover { color: var(--ink); }
  .mais-filtros > summary::after {
    content: "";
    width: 9px;
    height: 9px;
    flex-shrink: 0;
    background-image: url("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20width='12'%20height='12'%20viewBox='0%200%2012%2012'%20fill='none'%20stroke='%23747f92'%20stroke-width='1.7'%20stroke-linecap='round'%20stroke-linejoin='round'%3E%3Cpath%20d='M3%204.5l3%203%203-3'/%3E%3C/svg%3E");
    background-repeat: no-repeat;
    background-size: contain;
    transition: transform var(--transicao);
  }
  .mais-filtros[open] > summary::after { transform: rotate(180deg); }

  .selects {
    display: flex;
    flex-wrap: wrap;
    gap: var(--esp-2);
    padding: var(--esp-2) 13px var(--esp-3);
    border-top: 1px solid var(--linha);
  }
  .selects select { flex: 1 1 200px; background-color: var(--sup-1); }

  /* ==================================================================
     AVISO
     ================================================================== */
  .aviso {
    background: var(--sup-1);
    border: 1px solid var(--linha);
    border-left: 3px solid var(--alerta);
    border-radius: var(--r-m);
    padding: var(--esp-4);
    margin-bottom: var(--esp-4);
    color: var(--ink-2);
    font-size: var(--t-p);
    line-height: 1.65;
  }
  .aviso b { color: var(--ink); }

  /* ==================================================================
     O CARD DO JOGO
     ================================================================== */
  .grid { display: flex; flex-direction: column; gap: var(--esp-3); }

  .card {
    background: var(--sup-1);
    border: 1px solid var(--linha);
    border-radius: var(--r-g);
    overflow: hidden;
    transition: border-color var(--transicao);
  }
  .card:hover { border-color: var(--linha-forte); }
  .card[open] {
    border-color: var(--linha-forte);
    box-shadow: var(--sombra);
  }
  .card > summary {
    list-style: none;
    cursor: pointer;
    padding: var(--esp-4) clamp(14px, 2vw, 22px);
  }
  .card > summary::-webkit-details-marker { display: none; }

  /* --- linha de cima: hora, liga, etiquetas --- */
  .card-topo {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--esp-2) var(--esp-3);
    margin-bottom: var(--esp-3);
    font-size: var(--t-pp);
  }
  .quando { color: var(--ink); font-weight: 700; }
  .liga { color: var(--ink-3); }
  .card-topo .direita { margin-left: auto; display: flex; gap: var(--esp-2); }

  .selo {
    padding: 3px 9px;
    border-radius: 999px;
    font-weight: 700;
    letter-spacing: .01em;
    border: 1px solid transparent;
  }
  .selo.alta { background: rgba(52,211,153,.12); color: var(--bom);
               border-color: rgba(52,211,153,.24); }
  .selo.média, .selo.media { background: rgba(251,191,36,.12);
               color: var(--alerta); border-color: rgba(251,191,36,.24); }
  .selo.baixa { background: rgba(251,113,133,.12); color: var(--ruim);
               border-color: rgba(251,113,133,.24); }
  .selo.neutro { background: var(--sup-3); color: var(--ink-2); }

  /* --- o confronto, fechado --- */
  .confronto {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: var(--esp-3);
  }
  .lado {
    display: flex;
    align-items: center;
    gap: var(--esp-3);
    min-width: 0;
  }
  .lado.visita { flex-direction: row-reverse; text-align: right; }
  .escudo {
    width: clamp(30px, 3.4vw, 42px);
    height: clamp(30px, 3.4vw, 42px);
    object-fit: contain;
    flex-shrink: 0;
    filter: drop-shadow(0 2px 6px rgba(0,0,0,.5));
  }
  .nome-time {
    font-size: var(--t-m);
    font-weight: 800;
    letter-spacing: -.01em;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .mando {
    display: block;
    font-size: var(--t-pp);
    font-weight: 600;
    color: var(--ink-3);
    letter-spacing: .04em;
    text-transform: uppercase;
  }
  .lado.dono .mando { color: var(--casa); }
  .lado.visita .mando { color: var(--fora); }

  /* --- colocacao e forma recente, embaixo do nome do time ---
     A forma le sempre do mais antigo (esquerda) para o mais recente
     (direita), nos dois lados - nao espelha com o resto do card visitante,
     porque uma linha do tempo que troca de sentido conforme o lado confunde
     mais do que ajuda. */
  .colocacao { color: var(--ink-3); }
  .forma {
    display: inline-flex;
    gap: 3px;
    margin-top: 5px;
  }
  .forma-ponto {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 15px;
    height: 15px;
    border-radius: 4px;
    font-size: 9px;
    font-weight: 800;
  }
  .forma-ponto.bom { background: rgba(52,211,153,.18); color: var(--bom); }
  .forma-ponto.alerta { background: rgba(251,191,36,.18); color: var(--alerta); }
  .forma-ponto.ruim { background: rgba(251,113,133,.18); color: var(--ruim); }

  .resumo-forma {
    display: block;
    margin-top: 4px;
    font-size: var(--t-pp);
    color: var(--ink-3);
  }

  /* O unico numero grande da tela. */
  .mega-bloco { text-align: center; padding: 0 var(--esp-2); }
  .mega {
    font-size: var(--t-mega);
    font-weight: 800;
    line-height: .95;
    letter-spacing: -.045em;
    background: linear-gradient(180deg, var(--ink) 30%, var(--ink-2) 140%);
    -webkit-background-clip: text;
    background-clip: text;
    color: transparent;
  }
  .mega-rotulo {
    display: block;
    margin-top: 3px;
    font-size: var(--t-pp);
    color: var(--ink-3);
    letter-spacing: .05em;
    text-transform: uppercase;
    font-weight: 700;
  }

  /* --- a faixa de quem ganha: escala divergente --- */
  .quemganha { margin-top: var(--esp-4); }
  .faixa {
    display: flex;
    gap: 2px;              /* 2px de superficie entre segmentos */
    height: 10px;
    border-radius: 999px;
    overflow: hidden;
  }
  .faixa i { display: block; transition: filter var(--transicao); }
  .faixa i:first-child { border-radius: 999px 0 0 999px; }
  .faixa i:last-child { border-radius: 0 999px 999px 0; }
  .card:hover .faixa i { filter: brightness(1.12); }
  .faixa-legenda {
    display: flex;
    justify-content: space-between;
    margin-top: 5px;
    font-size: var(--t-pp);
    color: var(--ink-3);
  }
  .faixa-legenda b { font-weight: 800; }
  .faixa-legenda .l-casa b { color: var(--casa); }
  .faixa-legenda .l-fora b { color: var(--fora); }

  /* --- a frase do destaque, no card fechado --- */
  .destaque {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: var(--esp-2);
    margin-top: var(--esp-3);
    padding-top: var(--esp-3);
    border-top: 1px solid var(--linha);
    font-size: var(--t-p);
    color: var(--ink-2);
  }
  .destaque b { color: var(--ink); }
  .destaque .abrir {
    margin-left: auto;
    color: var(--ink-3);
    font-weight: 700;
    white-space: nowrap;
  }
  .card[open] .destaque .abrir { color: var(--casa); }

  /* ==================================================================
     O CARD ABERTO
     ================================================================== */
  /* Sem animacao de entrada aqui de proposito: um <details> que anima o
     proprio conteudo no instante em que abre e um gatilho conhecido de bug
     de pintura em motores baseados em Chromium - o navegador troca
     content-visibility de hidden para visible e comeca a animacao no
     mesmo frame, e a primeira pintura as vezes nunca acontece ate a
     proxima rolagem ou redimensionamento. O corpo aparece na hora, sem
     transicao, o que e mais seguro do que um efeito bonito que falha em
     silencio para parte de quem visita.
     ---------------------------------------------------------------- */
  .corpo {
    padding: 0 clamp(14px, 2vw, 22px) var(--esp-5);
    display: grid;
    gap: var(--esp-4);
    grid-template-columns: 1fr;
    container-type: inline-size;
  }
  @media (min-width: 880px) {
    .corpo { grid-template-columns: 1.15fr 1fr; }
  }
  @media (min-width: 1200px) {
    .corpo { grid-template-columns: 1.1fr .95fr .95fr; }
  }

  .painel {
    background: var(--fundo-2);
    border: 1px solid var(--linha);
    border-radius: var(--r-m);
    padding: var(--esp-4);
  }
  .painel-titulo {
    font-size: var(--t-pp);
    margin-top: var(--esp-5);
    font-weight: 800;
    letter-spacing: .09em;
    text-transform: uppercase;
    color: var(--ink-3);
    margin-bottom: var(--esp-3);
  }
  /* O primeiro titulo de cada painel nao afasta do topo; os seguintes sim,
     senao a secao nova encosta no fim da anterior. */
  .painel > .painel-titulo:first-child { margin-top: 0; }
  .painel-titulo i {
    display: block;
    font-style: normal;
    font-weight: 500;
    letter-spacing: 0;
    text-transform: none;
    color: var(--ink-3);
    margin-top: 3px;
  }

  /* --- barras de probabilidade --- */
  .barras { display: flex; flex-direction: column; gap: 9px; }
  .linha-barra {
    display: grid;
    grid-template-columns: 1fr auto auto;
    align-items: center;
    gap: var(--esp-2);
  }
  .linha-barra label { font-size: var(--t-p); color: var(--ink-2); }
  .linha-barra .valor {
    font-weight: 800;
    font-size: var(--t-p);
    min-width: 34px;
    text-align: right;
  }
  .trilho {
    grid-column: 1 / -1;
    height: 5px;
    background: var(--sup-3);
    border-radius: 999px;
    overflow: hidden;
  }
  .preenche {
    height: 100%;
    border-radius: 999px;   /* pontas arredondadas, ancoradas na base */
    transition: width var(--transicao);
  }
  .delta {
    font-size: var(--t-pp);
    font-weight: 800;
    min-width: 30px;
    text-align: right;
  }
  .delta.up { color: var(--bom); }
  .delta.down { color: var(--ruim); }
  .delta.zero { color: var(--ink-3); }

  /* --- matriz de placares --- */
  .matriz {
    display: grid;
    grid-template-columns: auto repeat(6, 1fr);
    gap: 2px;
    margin-top: var(--esp-2);
  }
  .matriz div {
    aspect-ratio: 1;
    display: grid;
    place-items: center;
    border-radius: var(--r-mini);
    font-size: var(--t-pp);
    font-weight: 700;
  }
  .matriz .eixo {
    background: none;
    color: var(--ink-3);
    font-weight: 800;
  }
  .matriz .celula {
    color: var(--ink);
    cursor: default;
    transition: transform var(--transicao);
  }
  .matriz .celula:hover { transform: scale(1.12); }
  .matriz .celula.top {
    outline: 2px solid var(--ink);
    outline-offset: -2px;
  }
  .matriz-eixos {
    display: flex;
    justify-content: space-between;
    margin-top: 6px;
    font-size: var(--t-pp);
    color: var(--ink-3);
  }
  .matriz-eixos b { font-weight: 800; }

  /* --- distribuicao de gols --- */
  .dist {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 3px;
    align-items: end;
    height: 74px;
    margin-top: var(--esp-2);
  }
  .dist-col { display: flex; flex-direction: column; justify-content: flex-end;
              height: 100%; gap: 3px; }
  .dist-col span {
    font-size: var(--t-pp);
    color: var(--ink-2);
    text-align: center;
    font-weight: 700;
  }
  .dist-barra {
    background: var(--casa-fraca);
    border-radius: var(--r-mini) var(--r-mini) 0 0;
    min-height: 2px;
    transition: background var(--transicao);
  }
  .dist-col.pico .dist-barra { background: var(--casa); }
  .dist-eixo {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 3px;
    margin-top: 4px;
    font-size: var(--t-pp);
    color: var(--ink-3);
    text-align: center;
  }

  /* --- leitura --- */
  .leitura {
    background: linear-gradient(180deg, var(--sup-2), var(--sup-1));
    border: 1px solid var(--linha);
    border-left: 3px solid var(--casa);
    border-radius: var(--r-p);
    padding: var(--esp-3);
    font-size: var(--t-p);
    line-height: 1.6;
    color: var(--ink-2);
  }
  .leitura b { color: var(--ink); }
  .porques {
    margin: var(--esp-3) 0 0;
    padding: 0;
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .porques li {
    position: relative;
    padding-left: 15px;
    font-size: var(--t-p);
    color: var(--ink-2);
  }
  .porques li::before {
    content: "";
    position: absolute;
    left: 0;
    top: .55em;
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: var(--casa);
  }
  .amostra {
    margin-top: var(--esp-4);
    padding-top: var(--esp-3);
    border-top: 1px solid var(--linha);
    font-size: var(--t-pp);
    color: var(--ink-3);
    line-height: 1.55;
  }

  /* --- escanteios e cartoes --- */
  .extras { display: flex; flex-direction: column; gap: var(--esp-2); }
  .extra {
    background: var(--sup-2);
    border-radius: var(--r-p);
    padding: 10px 12px;
  }
  .extra-topo { font-size: var(--t-p); color: var(--ink-2); }
  .extra-topo b {
    font-size: var(--t-g);
    color: var(--ink);
    font-weight: 800;
    letter-spacing: -.02em;
  }
  .extra-topo i {
    display: block;
    font-style: normal;
    color: var(--ink-3);
    font-size: var(--t-pp);
    margin-top: 2px;
  }
  .extra-linhas {
    display: flex;
    flex-wrap: wrap;
    gap: 3px 13px;
    margin-top: 7px;
    font-size: var(--t-p);
    font-weight: 800;
    color: var(--alerta);
  }
  .extra-linhas i { color: var(--ink-3); font-style: normal; font-weight: 500; }

  /* ==================================================================
     VAZIO E RODAPE
     ================================================================== */
  .empty {
    padding: var(--esp-6);
    text-align: center;
    color: var(--ink-3);
    background: var(--sup-1);
    border: 1px dashed var(--linha-forte);
    border-radius: var(--r-g);
  }

  /* A aba de desempenho: um painel so, com varias secoes h2 dentro. Sem a
     borda de separacao que o rodape tinha - aqui e a pagina inteira, nao
     um apendice embaixo de outra coisa. */
  .painel-desempenho {
    background: var(--sup-1);
    border: 1px solid var(--linha);
    border-radius: var(--r-g);
    padding: clamp(18px, 2.4vw, 30px);
    color: var(--ink-2);
    font-size: var(--t-p);
    line-height: 1.7;
  }
  .painel-desempenho h2 {
    font-size: var(--t-m);
    font-weight: 800;
    color: var(--ink);
    margin: var(--esp-5) 0 var(--esp-2);
    letter-spacing: -.01em;
  }
  .painel-desempenho h2:first-child { margin-top: 0; }
  .painel-desempenho p { max-width: 82ch; }
  .painel-desempenho b { color: var(--ink); }

  .tabela-rolavel { overflow-x: auto; margin: var(--esp-3) 0; }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: var(--t-p);
    min-width: 440px;
  }
  th {
    text-align: left;
    padding: 8px 12px;
    color: var(--ink-3);
    font-size: var(--t-pp);
    font-weight: 800;
    letter-spacing: .06em;
    text-transform: uppercase;
    border-bottom: 1px solid var(--linha-forte);
    white-space: nowrap;
  }
  td {
    padding: 9px 12px;
    border-bottom: 1px solid var(--linha);
    color: var(--ink-2);
  }
  tr:last-child td { border-bottom: 0; }
  td:first-child { color: var(--ink); font-weight: 600; }

  __CSS_ENTRADAS__

  /* ==================================================================
     TELAS ESTREITAS
     ================================================================== */
  @media (max-width: 620px) {
    .confronto { grid-template-columns: 1fr; gap: var(--esp-2); }
    .lado.visita { flex-direction: row; text-align: left; }
    .mega-bloco { text-align: left; padding: var(--esp-2) 0; }
    .card-topo .direita { margin-left: 0; width: 100%; }
    /* "safe": centra quando cabe; quando nao cabe, encosta no comeco - senao
       a primeira aba fica para fora, onde a rolagem nao alcanca. */
    .nav { width: 100%; justify-content: safe center; }
  }

  /* Quem prefere menos movimento nao recebe nenhum. */
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
      transition-duration: .01ms !important;
      animation-duration: .01ms !important;
    }
  }
</style>
"""
