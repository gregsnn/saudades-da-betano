"""
Aba de entradas: o que cada jogo dos proximos dias oferece.

A unidade aqui e o jogo, e nao o planilhas_publicas. Cada partida vira um bloco com as
entradas dela acima do corte - pode ter uma, pode ter dez -, ordenadas da mais
provavel para a menos. Um jogo sem nenhuma entrada acima do corte simplesmente
nao aparece, e o rodape diz quantos ficaram de fora.

O modulo nao gera pagina propria: entrega os pedacos (estilo, marcacao e
script) que painel_html monta junto da aba de jogos, no mesmo arquivo. Duas
paginas separadas se linkariam por caminho relativo, e o link quebra assim que
alguem abre so um dos arquivos.
"""

CSS = r"""
  /* ==================================================================
     ABA DE ENTRADAS
     ==================================================================
     Um bloco por jogo, com as entradas dele numa tabela. A tabela vira
     lista empilhada nas telas estreitas - os rotulos vem do data-rotulo
     de cada celula, entao nao ha marcacao duplicada.
     ================================================================== */
  .bloco {
    background: var(--sup-1);
    border: 1px solid var(--linha);
    border-radius: var(--r-g);
    overflow: hidden;
    margin-bottom: var(--esp-3);
    transition: border-color var(--transicao);
  }
  .bloco:hover { border-color: var(--linha-forte); }
  .bloco > summary {
    list-style: none;
    cursor: pointer;
    padding: var(--esp-3) clamp(14px, 2vw, 20px);
    background: linear-gradient(180deg, var(--sup-2), var(--sup-1));
    border-bottom: 1px solid var(--linha);
  }
  .bloco > summary::-webkit-details-marker { display: none; }

  .bloco-topo {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--esp-2) var(--esp-3);
    font-size: var(--t-pp);
    color: var(--ink-3);
  }
  .bloco-quando { color: var(--ink); font-weight: 700; }
  .bloco-liga { color: var(--ink-3); }
  .bloco-jogo {
    font-size: var(--t-m);
    font-weight: 800;
    color: var(--ink);
    letter-spacing: -.01em;
  }
  .bloco-xg { color: var(--ink-2); font-weight: 700; }
  .bloco-resumo { margin-left: auto; color: var(--ink-2); }
  .bloco-resumo b { color: var(--ink); }

  .pill {
    padding: 3px 9px;
    border-radius: 999px;
    font-size: var(--t-pp);
    font-weight: 800;
    background: rgba(52,211,153,.12);
    color: var(--bom);
    border: 1px solid rgba(52,211,153,.24);
    white-space: nowrap;
  }

  /* --- a tabela --- */
  .entradas {
    width: 100%;
    border-collapse: collapse;
    font-size: var(--t-p);
    min-width: 0;
  }
  .entradas th {
    text-align: right;
    padding: 9px clamp(10px, 1.4vw, 16px);
    color: var(--ink-3);
    font-size: var(--t-pp);
    font-weight: 800;
    letter-spacing: .06em;
    text-transform: uppercase;
    border-bottom: 1px solid var(--linha);
    white-space: nowrap;
  }
  .entradas th:first-child { text-align: left; }
  .entradas td {
    padding: 10px clamp(10px, 1.4vw, 16px);
    border-bottom: 1px solid var(--linha);
    text-align: right;
    vertical-align: middle;
  }
  .entradas tr:last-child td { border-bottom: 0; }
  .entradas tbody tr { transition: background var(--transicao); }
  .entradas tbody tr:hover { background: var(--sup-2); }

  .celula-mercado { text-align: left !important; }
  .mercado { display: block; color: var(--ink); font-weight: 700; }
  .familia {
    display: block;
    color: var(--ink-3);
    font-size: var(--t-pp);
    margin-top: 1px;
  }

  .prob { font-weight: 800; font-size: var(--t-m); }
  .p-alta { color: var(--bom); }
  .p-media { color: var(--ink); }
  .base { color: var(--ink-3); }
  .faixa-inc { color: var(--ink-3); font-size: var(--t-pp); }

  .dif { font-weight: 800; }
  .dif.up { color: var(--bom); }
  .dif.down { color: var(--ruim); }
  .dif.zero { color: var(--ink-3); }

  .odd { font-weight: 800; color: var(--alerta); }
  /* O preco real da casa, embaixo do preco de equilibrio. */
  .paga {
    display: block;
    font-weight: 700;
    font-size: var(--t-pp);
    margin-top: 2px;
  }
  .paga-bom { color: var(--bom); }
  .paga-ruim { color: var(--ruim); }

  .sem-entrada {
    padding: var(--esp-4);
    color: var(--ink-3);
    font-size: var(--t-p);
  }

  /* Telas estreitas: a tabela vira lista. Cada celula ganha o proprio
     rotulo, que ja vinha no data-rotulo da marcacao. */
  @media (max-width: 760px) {
    .entradas thead { display: none; }
    .entradas, .entradas tbody, .entradas tr, .entradas td { display: block; }
    .entradas tr {
      padding: var(--esp-3) clamp(12px, 2vw, 16px);
      border-bottom: 1px solid var(--linha);
    }
    .entradas td {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: var(--esp-3);
      padding: 3px 0;
      border: 0;
      text-align: right;
    }
    .entradas td::before {
      content: attr(data-rotulo);
      color: var(--ink-3);
      font-size: var(--t-pp);
      text-transform: uppercase;
      letter-spacing: .05em;
      font-weight: 700;
      text-align: left;
    }
    .celula-mercado { padding-bottom: var(--esp-2) !important; }
    .celula-mercado::before { content: none; }
    .bloco-resumo { margin-left: 0; width: 100%; }
  }

  /* ==================================================================
     ABA DAS RODADAS ENCERRADAS
     ================================================================== */
  .campeonato {
    background: var(--sup-1);
    border: 1px solid var(--linha);
    border-radius: var(--r-g);
    padding: clamp(14px, 2vw, 22px);
    margin-bottom: var(--esp-3);
  }
  .campeonato > summary {
    cursor: pointer;
    list-style: none;
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 6px var(--esp-3);
  }
  .campeonato > summary::-webkit-details-marker { display: none; }
  .campeonato-nome {
    font-size: var(--t-m);
    font-weight: 800;
    letter-spacing: -.01em;
  }
  .campeonato-media { color: var(--ink-3); font-size: var(--t-pp); }
  .campeonato-media b { color: var(--ink-2); }

  .rodada { margin-top: var(--esp-4); }
  .rodada-topo {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 6px var(--esp-3);
    padding-bottom: var(--esp-2);
    border-bottom: 1px solid var(--linha);
  }
  .rodada-nome {
    font-size: var(--t-pp);
    font-weight: 800;
    letter-spacing: .09em;
    text-transform: uppercase;
    color: var(--ink-2);
  }
  .rodada-datas { color: var(--ink-3); font-size: var(--t-pp); }

  .numeros {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(128px, 1fr));
    gap: var(--esp-2);
    margin: var(--esp-3) 0;
  }
  .numero {
    background: var(--fundo-2);
    border: 1px solid var(--linha);
    border-radius: var(--r-p);
    padding: 10px 12px;
  }
  .numero b {
    display: block;
    font-size: var(--t-g);
    font-weight: 800;
    letter-spacing: -.025em;
    line-height: 1.1;
  }
  .numero span { color: var(--ink-3); font-size: var(--t-pp); }
  .numero .contra {
    display: block;
    font-weight: 800;
    font-size: var(--t-pp);
    margin-top: 3px;
  }
  .acima { color: var(--bom); }
  .abaixo { color: var(--ruim); }
  .igual { color: var(--ink-3); }

  .placares {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(270px, 1fr));
    gap: 0 var(--esp-4);
  }
  .placar {
    display: flex;
    align-items: baseline;
    gap: var(--esp-2);
    padding: 6px 0;
    font-size: var(--t-p);
    border-bottom: 1px solid var(--linha);
  }
  .placar-times { flex: 1; min-width: 0; color: var(--ink-2); }
  .placar-gols { font-weight: 800; color: var(--ink); }
  .placar-previmos {
    color: var(--ink-3);
    font-size: var(--t-pp);
    white-space: nowrap;
  }
  .muitos-gols { color: var(--alerta); }
"""


SECAO = r"""
<div class="aviso">
  <b>Compare a odd mínima com o que a casa está pagando.</b>
  A última coluna é o preço em que a aposta empata no longo prazo: uma
  entrada de 87% precisa de odd acima de <b>1,15</b> só para não dar
  prejuízo. Se a casa oferece menos que isso, a entrada está certa e a
  aposta está errada.
  <br><br>
  A coluna <b>comparado ao normal</b> diz se aquilo é mais provável
  <i>neste jogo</i> do que num jogo qualquer do mesmo campeonato. Medimos em
  5.493 partidas do histórico:

  <br><br>
  &bull; desvio de <b>+8 pontos ou mais</b>: bateu 2,4 pontos <b>acima</b> do
  prometido<br>
  &bull; desvio perto de zero: ficou 1,1 ponto abaixo<br>
  &bull; desvio <b>negativo</b>: ficou 2,5 pontos abaixo

  <br><br>
  Por isso a lista abre só com o que é <b>mais</b> provável aqui do que o
  normal. Desvio negativo não é candidato a aposta &mdash; é sinal de que a
  casa provavelmente vai pagar menos do que o risco merece.
</div>

<div class="controls">
  <div class="chips" id="e-dias"></div>
  <div class="barra-filtros">
  <input class="busca" id="e-busca" type="search" placeholder="Buscar time...">
  <select id="e-ligas"></select>
  <select id="e-desvio">
    <option value="0.08">Só o que é bem mais provável aqui (8+ pontos)</option>
    <option value="0.15">Muito mais provável aqui (15+ pontos)</option>
    <option value="0.04">Um pouco mais provável (4+ pontos)</option>
    <option value="0">Tudo que não é abaixo do normal</option>
    <option value="-1">Mostrar tudo, inclusive o que rende menos</option>
  </select>
  <select id="e-ordem">
    <option value="data">Ordenar por horário do jogo</option>
    <option value="destaque">Jogos mais fora do normal primeiro</option>
    <option value="quantidade">Jogos com mais opções primeiro</option>
  </select>
  <details class="mais-filtros">
    <summary>Mais filtros</summary>
    <div class="selects">
  <select id="e-familia">
    <option value="todas">Todos os tipos de aposta</option>
    <option value="Quantidade de gols">Quantidade de gols</option>
    <option value="Quem marca">Quem marca e quem não leva gol</option>
    <option value="Quem ganha">Quem ganha o jogo</option>
    <option value="Primeiro e segundo tempo">Primeiro e segundo tempo</option>
    <option value="Combinadas">Duas coisas ao mesmo tempo</option>
  </select>
  <select id="e-minimo">
    <option value="0.70">Mostrar o que tem 70% de chance ou mais</option>
    <option value="0.80">Só o que tem 80% ou mais</option>
    <option value="0.90">Só o que tem 90% ou mais</option>
    <option value="0.60">Mostrar também o que tem 60% ou mais</option>
  </select>
  <select id="e-conf">
    <option value="todas">Com ou sem histórico suficiente</option>
    <option value="alta">Só jogos com bastante histórico</option>
    <option value="nao-baixa">Esconder os de histórico fraco</option>
  </select>
    </div>
  </details>
  </div>
</div>

<div class="wrap" id="e-blocos"></div>
<div class="empty" id="e-vazio" hidden>Nada encontrado com esses filtros. Tente baixar a chance mínima ou aceitar desvios menores.</div>
<div class="sem-entrada" id="e-resto"></div>
"""

# Roda no mesmo escopo do script da aba de jogos, entao reaproveita pct() e
# quando() e nomeia o resto sem colidir.
SCRIPT = r"""
let ligaEntradas = "todas";
let diaEntradas = diaInicial(JOGOS);

// Cada entrada traz so o id do jogo; horario, campeonato e confianca vem
// daqui, sem repetir os mesmos campos em centenas de linhas.
const JOGO = Object.fromEntries(JOGOS.map(j => [j.fixture_id, j]));

// O rotulo tem que concordar com a palavra: "historico forte", nao
// "historico alta".
const FORCA = {alta: "forte", media: "médio", baixa: "fraco"};

function classeDif(delta) {
  if (delta === null || delta === undefined) return "zero";
  const pontos = Math.round(delta * 100);
  if (Math.abs(pontos) < 3) return "zero";
  return pontos > 0 ? "up" : "down";
}

function textoDif(delta) {
  if (delta === null || delta === undefined) return "&mdash;";
  const pontos = Math.round(delta * 100);
  return (pontos > 0 ? "+" : "") + pontos;
}

// A faixa em que a probabilidade pode estar, dado o tamanho da amostra.
// 74% (61-84) e 74% (71-77) sao decisoes diferentes com o mesmo numero.
function faixa(e) {
  if (e.lo === null || e.lo === undefined) return "&mdash;";
  return `${Math.round(e.lo * 100)}&ndash;${Math.round(e.hi * 100)}`;
}

// Abaixo desta odd a aposta perde dinheiro no longo prazo, mesmo que a
// entrada esteja certa: 87% de chance pede mais de 1 / 0,87 = 1,15.
function oddMinima(prob) {
  if (!prob) return "&mdash;";
  return (1 / prob).toFixed(2);
}

// O preco que a casa esta pedindo, quando a fonte publica esse mercado - o
// que e minoria deles. Acima da odd minima, a aposta paga mais do que o
// risco pede SEGUNDO O NOSSO MODELO; e o modelo ja perdeu para a linha de
// fechamento das casas no teste historico. Trate como pista, nao como
// dinheiro na mesa.
function oddDaCasa(e) {
  if (!e.odd_mercado) return "";
  const bom = e.valor > 0;
  const sinal = e.valor > 0 ? "+" : "";
  return `<span class="paga ${bom ? "paga-bom" : "paga-ruim"}">`
    + `casa paga ${e.odd_planilhas_publicas.toFixed(2)} `
    + `(${sinal}${Math.round(e.valor * 100)}%)</span>`;
}

function linhaEntrada(e) {
  return `<tr>
    <td class="celula-mercado"><span class="mercado">${e.mercado}</span> <span class="familia">${e.familia}</span></td>
    <td class="num prob ${e.prob >= 0.85 ? "p-alta" : "p-media"}" data-rotulo="chance">${pct(e.prob)}</td>
    <td class="num base" data-rotulo="normal no campeonato">${pct(e.base)}</td>
    <td class="num dif ${classeDif(e.delta)}" data-rotulo="comparado ao normal">${textoDif(e.delta)}</td>
    <td class="num faixa-inc" data-rotulo="pode variar entre">${faixa(e)}</td>
    <td class="num odd" data-rotulo="odd mínima">${oddMinima(e.prob)}${oddDaCasa(e)}</td>
  </tr>`;
}

// Cada jogo vira um bloco com as entradas dele. Um jogo pode ter uma entrada
// ou dez; o que ele nao pode e aparecer espalhado em varias linhas soltas.
function blocoJogo(lista) {
  const j = JOGO[lista[0].fixture_id];
  const melhor = lista.reduce(
    (a, b) => Math.abs(b.delta || 0) > Math.abs(a.delta || 0) ? b : a
  );
  const pontos = Math.round((melhor.delta || 0) * 100);
  const destaque = Math.abs(pontos) >= 3
    ? `mais fora do normal: <span class="destaque">${melhor.mercado}
       (${textoDif(melhor.delta)} pontos)</span>`
    : `<span>nada foge do normal do campeonato</span>`;

  return `<details class="bloco" open>
    <summary>
    <div class="bloco-topo">
      <span class="bloco-quando">${quando(j.utc_date)}</span>
      <span class="bloco-liga">${j.league_nome}</span>
      <span class="bloco-jogo">${j.home_short} x ${j.away_short}</span>
      <span class="bloco-xg"><b>${j.expected_total.toFixed(2)}</b> gols esperados</span>
      <span class="bloco-resumo">
        <b>${lista.length}</b> ${lista.length === 1 ? "opção" : "opções"}
        &middot; ${destaque}
        &middot; <span class="pill ${j.confidence}">histórico ${FORCA[j.confidence]}</span>
      </span>
    </div>
    </summary>
    <table class="entradas">
      <thead><tr>
        <th>O que pode acontecer</th>
        <th class="num">Chance</th>
        <th class="num">Normal no campeonato</th>
        <th class="num">Comparado ao normal</th>
        <th class="num">Pode variar entre</th>
        <th class="num">Odd mínima</th>
      </tr></thead>
      <tbody>${lista.map(linhaEntrada).join("")}</tbody>
    </table>
  </details>`;
}

function renderEntradas() {
  const minimo = parseFloat(document.getElementById("e-minimo").value);
  const familia = document.getElementById("e-familia").value;
  const conf = document.getElementById("e-conf").value;
  const ordem = document.getElementById("e-ordem").value;

  const desvioMinimo = parseFloat(document.getElementById("e-desvio").value);
  const termo = document.getElementById("e-busca").value;

  const lista = ENTRADAS.filter(e => {
    const j = JOGO[e.fixture_id];
    if (!j) return false;
    // O corte tem direcao: desvio negativo significa "menos provavel aqui
    // do que num jogo qualquer daquele campeonato", e no historico essas
    // entradas entregaram 2,5 pontos ABAIXO do que prometiam. Nao sao
    // candidatas a aposta - sao aviso de preco ruim.
    if (desvioMinimo >= 0 && (e.delta || 0) < desvioMinimo) return false;
    if (!casaComBusca(j, termo)) return false;
    return e.prob >= minimo
      && passaNoDia(j, diaEntradas)
      && (ligaEntradas === "todas" || j.league_code === ligaEntradas)
      && (familia === "todas" || e.familia === familia)
      && (conf === "todas"
          || (conf === "alta" && j.confidence === "alta")
          || (conf === "nao-baixa" && j.confidence !== "baixa"));
  });

  // Agrupa por partida preservando a ordem de probabilidade dentro do jogo.
  const porJogo = new Map();
  lista.forEach(e => {
    if (!porJogo.has(e.fixture_id)) porJogo.set(e.fixture_id, []);
    porJogo.get(e.fixture_id).push(e);
  });
  porJogo.forEach(entradas => entradas.sort((a, b) => b.prob - a.prob));

  const blocos = [...porJogo.values()];
  const maiorDesvio = entradas =>
    Math.max(...entradas.map(e => Math.abs(e.delta || 0)));

  const chaves = {
    data: b => JOGO[b[0].fixture_id].utc_date,
    destaque: b => -maiorDesvio(b),
    quantidade: b => -b.length,
  };
  blocos.sort((a, b) => {
    const x = chaves[ordem](a), y = chaves[ordem](b);
    return x > y ? 1 : x < y ? -1 : 0;
  });

  document.getElementById("e-blocos").innerHTML = blocos.map(blocoJogo).join("");
  document.getElementById("e-vazio").hidden = blocos.length > 0;

  const semEntrada =
    JOGOS.filter(j => passaNoDia(j, diaEntradas)).length - blocos.length;
  document.getElementById("e-resto").textContent = semEntrada > 0
    ? `Outros ${semEntrada} ${semEntrada === 1 ? "jogo não tem" : "jogos não têm"} nada que passe desses filtros.`
    : "";

  const contador = document.getElementById("e-contagem");
  if (contador) contador.textContent = lista.length;
}

function montarFiltrosEntradas() {
  const alvo = document.getElementById("e-ligas");
  alvo.innerHTML = opcoesDeLiga(JOGOS)
    .map(([v, r]) => `<option value="${v}">${r}</option>`)
    .join("");
  alvo.addEventListener("change", () => {
    ligaEntradas = alvo.value;
    renderEntradas();
  });

  ["e-minimo", "e-familia", "e-conf", "e-ordem", "e-desvio"].forEach(id =>
    document.getElementById(id).addEventListener("change", renderEntradas)
  );
  document.getElementById("e-busca")
    .addEventListener("input", renderEntradas);
}

montarFiltrosEntradas();
montarChipsDia(
  document.getElementById("e-dias"), JOGOS,
  valor => { diaEntradas = valor; renderEntradas(); }, diaEntradas
);
renderEntradas();
"""

NOTA = r"""
  <h2>Como usar esta aba</h2>
  <p>
    Um bloco por jogo, com tudo o que aquela partida tem de mais provável.
    Um jogo pode aparecer com uma opção ou com dez; quando nada dele passa da
    chance mínima que você escolheu, ele some da lista e entra na contagem do
    rodapé.
  </p>
  <p>
    Todas as opções saem da mesma conta de placares: quantidade de gols, quem
    marca, quem fica sem levar gol, quem ganha, primeiro e segundo tempo, e
    duas dessas coisas ao mesmo tempo.
  </p>
  <p>
    A coluna <b>normal no campeonato</b> é a frequência com que aquilo
    acontece num jogo qualquer daquele campeonato, contada nos jogos de
    verdade das últimas temporadas. <b>Comparado ao normal</b> é a diferença
    entre as duas, em pontos &mdash; é o único número da tabela que diz se
    aquilo é um achado ou só o óbvio. O cabeçalho de cada jogo já mostra qual
    foi a maior diferença.
  </p>
  <p>
    A coluna <b>odd mínima</b> é 1 dividido pela chance: é o preço em que a
    aposta empata no longo prazo. Uma entrada de 87% precisa de odd acima de
    1,15 só para não dar prejuízo.
  </p>
  <p>
    Em alguns mercados a linha traz também <b>casa paga</b>, com o preço real
    de fechamento e a diferença para a odd mínima &mdash; verde quando paga
    mais do que o risco pede, vermelho quando paga menos. Só aparece em
    resultado do jogo e mais/menos de 2,5 gols, que é o que a fonte gratuita
    publica; nos outros a comparação continua sendo sua.
  </p>
  <p>
    <b>E não trate o verde como dinheiro na mesa.</b> Testamos este modelo
    contra o preço de fechamento das casas em 7.251 partidas: o preço previu
    melhor que nós. Simulando apostas nas entradas desta tela, o retorno
    ficou negativo, e filtrar pelas de "valor" piorou. O verde é uma pista de
    que o nosso número e o da casa discordam &mdash; e quando isso acontece,
    o histórico diz que costuma ser a casa que está certa.
  </p>
  <p>
    A coluna <b>pode variar entre</b> mostra o tamanho da dúvida. Uma chance
    de 74% que pode variar entre 61 e 84 é bem diferente de uma de 74% que
    varia entre 71 e 77 &mdash; o número na frente é o mesmo, a segurança
    não. Quanto mais jogos de histórico, mais estreita a faixa. Um traço quer
    dizer que aquela linha não passa por esse cálculo: é o caso das
    combinadas, dos tempos e do que já é quase certo.
  </p>
  <p>
    <b>Não há escanteio, falta, cartão nem chute aqui.</b> A fonte de dados
    que usamos entrega só o placar dos jogos, então tudo nesta aba é derivado
    de gols. Para escanteio e cartão seria preciso contratar outra fonte.
  </p>
"""
