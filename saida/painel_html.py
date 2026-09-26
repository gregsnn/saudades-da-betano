"""
Painel dos proximos jogos, em HTML, para abrir no navegador.

Um arquivo so, sem servidor e sem dependencia: os dados vao embutidos como
JSON e o filtro roda no proprio navegador.
"""

import json
from datetime import datetime
from pathlib import Path

from saida import (
    painel_ao_vivo,
    painel_entradas,
    painel_resultados,
    painel_revisao,
)
from saida.estilo import ESTILO

# Quantas casas decimais os numeros levam para o HTML. Probabilidade nao tem
# significado nenhum na decima quinta casa, e guardar todas elas triplicava o
# tamanho do arquivo.
CASAS = 4

# O que cada entrada repetia do jogo e agora consultado por id na tela.
# Com 465 entradas, repetir nome do campeonato e horario em cada uma
# dobrava o tamanho do arquivo.
CAMPOS_DO_JOGO = {
    "utc_date", "league", "league_code", "league_curto", "league_nome",
    "jogo", "confidence", "confidence_text", "expected_total",
}

# Estes o card nao usa: servem so para montar as entradas, no Python.
CAMPOS_INTERNOS = {"base_completa", "combinadas", "referee_stats"}


def compacto(valor):
    """Arredonda os numeros antes de virarem JSON, recursivamente."""
    if isinstance(valor, float):
        return round(valor, CASAS)
    if isinstance(valor, dict):
        return {k: compacto(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [compacto(v) for v in valor]
    return valor

TEMPLATE = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chance de gol nos próximos jogos</title>
__ESTILO__
</head>
<body>
<header>
  <h1>Chance de gol nos próximos jogos<span class="ponto">.</span></h1>
  <div class="sub">__SUBTITULO__</div>

  <div class="nav">
    <button class="atual" data-tela="jogos">Jogos</button>
    <button data-tela="entradas">Entradas <span id="e-contagem" class="conta"></span></button>
    <button data-tela="ao-vivo">Ao vivo</button>
    <button data-tela="resultados">Já aconteceram</button>
    <button data-tela="revisao">Revisão</button>
    <button data-tela="desempenho">Desempenho</button>
  </div>
</header>

<section id="tela-jogos">
<div class="controls">
  <div class="chips" id="dias"></div>
  <div class="barra-filtros">
  <input class="busca" id="busca" type="search" placeholder="Buscar time...">
  <select id="ligas"></select>
  <select id="ordem">
    <option value="leitura">Jogos que mais fogem do normal primeiro</option>
    <option value="data">Por horário do jogo</option>
    <option value="gols">Mais gols esperados primeiro</option>
    <option value="over">Maior chance de sair 3 gols ou mais</option>
    <option value="btts">Maior chance de os dois times marcarem</option>
    <option value="under">Maior chance de sair no máximo 2 gols</option>
  </select>
  </div>
</div>

<div class="grid" id="grid"></div>
<div class="empty" id="vazio" hidden>Nenhum jogo marcado para os próximos dias.</div>
</section>

<section id="tela-entradas" hidden>
__SECAO_ENTRADAS__
</section>

<section id="tela-ao-vivo" hidden>
__SECAO_AO_VIVO__
</section>

<section id="tela-resultados" hidden>
__SECAO_RESULTADOS__
</section>

<section id="tela-revisao" hidden>
__SECAO_REVISAO__
</section>

<section id="tela-desempenho" hidden>
<div class="aviso">
  <b>O modelo pode ser bom e o painel, ruim &mdash; ou o contrário.</b> Aqui
  é onde as duas coisas são medidas separadamente, contra o que de fato
  aconteceu. Nenhum número aqui é opinião: cada linha é conferida sozinha,
  a cada rodada, contra o placar real.
</div>
<div class="painel-desempenho">
__RODAPE__
</div>
</section>

<script>
const JOGOS = __DADOS__;
const ENTRADAS = __ENTRADAS__;
let ligaAtiva = "todas";
let diaAtivo = diaInicial(JOGOS);



// Quantos dias faltam para o jogo, na data local de quem esta lendo.
function diasAte(iso) {
  const d = new Date(iso);
  const hoje = new Date();
  const so = x => new Date(x.getFullYear(), x.getMonth(), x.getDate());
  return Math.round((so(d) - so(hoje)) / 86400000);
}

// Os dias que realmente tem jogo viram filtro. Em parada de selecao as
// ligas ficam duas semanas sem jogar, entao os recortes curtos so aparecem
// quando ha jogo neles - e o padrao cai para o primeiro que tiver.
function passaNoDia(j, filtro) {
  const d = diasAte(j.utc_date);
  if (filtro === "todos") return true;
  if (filtro === "3") return d <= 2;
  if (filtro === "7") return d <= 6;
  return d === Number(filtro);
}

function opcoesDeDia(lista) {
  const dias = lista.map(j => diasAte(j.utc_date));
  const tem = filtro => lista.some(j => passaNoDia(j, filtro));
  const nomes = {0: "Hoje", 1: "Amanhã", 2: "Depois de amanhã"};

  const opcoes = [];
  if (tem("3")) opcoes.push(["3", "Próximos 3 dias"]);
  [0, 1, 2].forEach(d => {
    if (dias.includes(d)) opcoes.push([String(d), nomes[d]]);
  });
  if (tem("7") && dias.some(d => d > 2)) opcoes.push(["7", "Próximos 7 dias"]);
  if (dias.some(d => d > 6)) opcoes.push(["todos", "Tudo o que já tem data"]);
  return opcoes.length ? opcoes : [["todos", "Tudo o que já tem data"]];
}

// Se o recorte padrao estiver vazio - parada de selecao, por exemplo - o
// filtro abre no primeiro que tenha jogo, em vez de mostrar uma tela vazia.
function diaInicial(lista) {
  const opcoes = opcoesDeDia(lista);
  return opcoes[0][0];
}

// Ordena por nome e conta quantos jogos cada competicao tem.
function opcoesDeLiga(lista) {
  const contagem = new Map();
  lista.forEach(j => {
    const atual = contagem.get(j.league_code) || {nome: j.league_curto, n: 0};
    atual.n += 1;
    contagem.set(j.league_code, atual);
  });
  const ordenadas = [...contagem].sort(
    (a, b) => a[1].nome.localeCompare(b[1].nome)
  );
  return [
    ["todas", `Todos os campeonatos (${lista.length})`],
    ...ordenadas.map(([codigo, {nome, n}]) => [codigo, `${nome} (${n})`]),
  ];
}

function montarChipsDia(alvo, lista, aoTrocar, atual) {
  const opcoes = opcoesDeDia(lista);
  alvo.innerHTML = opcoes
    .map(([v, r]) => `<button class="chip${v === atual ? " on" : ""}" data-dia="${v}">${r}</button>`)
    .join(" ");
  alvo.querySelectorAll(".chip").forEach(b => b.addEventListener("click", () => {
    alvo.querySelectorAll(".chip").forEach(x => x.classList.toggle("on", x === b));
    aoTrocar(b.dataset.dia);
  }));
}


// Busca sem acento e sem caixa: quem digita "sao paulo" acha "São Paulo".
function normalizar(texto) {
  return (texto || "")
    .normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

function casaComBusca(jogo, termo) {
  if (!termo) return true;
  const alvo = normalizar(
    `${jogo.home_short} ${jogo.away_short} ${jogo.home} ${jogo.away}`
  );
  return normalizar(termo).split(/\s+/).every(parte => alvo.includes(parte));
}

//
// Os dois lambdas ja vem prontos do Python. A matriz de placares e a
// distribuicao de gols saem deles em dez linhas de conta - mandar as duas
// prontas custaria uns 400 bytes por jogo e cem jogos por pagina.

function distPoisson(media, teto) {
  const saida = [];
  let termo = Math.exp(-media);
  for (let k = 0; k <= teto; k++) {
    saida.push(termo);
    termo *= media / (k + 1);
  }
  return saida;
}

// A chance de cada placar ate 5 a 5, normalizada. O resto da cauda e
// desprezivel e entraria como "5+" se precisassemos dele.
function matrizPlacares(lc, lf, teto) {
  const casa = distPoisson(lc, teto);
  const fora = distPoisson(lf, teto);
  const grade = casa.map(c => fora.map(f => c * f));
  const soma = grade.flat().reduce((a, b) => a + b, 0);
  return grade.map(linha => linha.map(v => v / soma));
}

// Quantos gols saem no jogo: 0, 1, 2, 3, 4, 5 ou mais.
function distTotal(lc, lf) {
  const d = distPoisson(lc + lf, 14);
  const ate4 = d.slice(0, 5);
  return [...ate4, d.slice(5).reduce((a, b) => a + b, 0)];
}

function pct(v) { return Math.round(v * 100) + "%"; }

function quando(iso) {
  const d = new Date(iso);
  const dia = d.toLocaleDateString("pt-BR", { weekday: "short", day: "2-digit",
                                              month: "2-digit" });
  const hora = d.toLocaleTimeString("pt-BR", { hour: "2-digit",
                                               minute: "2-digit" });
  return dia.replace(".", "") + " · " + hora;
}

// ====================================================================
// Pecas do card
// ====================================================================

function chip(delta) {
  if (delta === null || delta === undefined) return `<div class="delta"></div>`;
  const pontos = Math.round(delta * 100);
  if (Math.abs(pontos) < 3) return `<div class="delta zero">=</div>`;
  const classe = pontos > 0 ? "up" : "down";
  return `<div class="delta ${classe}">${pontos > 0 ? "+" : ""}${pontos}</div>`;
}

// Barras finas, ponta arredondada, ancoradas na base. A cor vem do papel:
// azul quando e sobre o mandante, laranja sobre o visitante, neutra quando
// e sobre o jogo inteiro.
function barra(rotulo, valor, cor, delta) {
  return `<div class="linha-barra">
    <label>${rotulo}</label>
    <div class="valor">${pct(valor)}</div>
    ${chip(delta)}
    <div class="trilho">
      <div class="preenche" style="width:${(valor * 100).toFixed(1)}%;
           background:${cor || "var(--ink-3)"}"></div>
    </div>
  </div>`;
}

// Quem ganha, como escala divergente: mandante de um lado, visitante do
// outro, empate no cinza do meio. Dar cor propria ao empate faria ele
// competir por atencao com os dois lados.
function faixaResultado(j) {
  return `<div class="quemganha">
    <div class="faixa">
      <i style="width:${j.home_win * 100}%;background:var(--casa)"></i>
      <i style="width:${j.draw * 100}%;background:var(--neutro)"></i>
      <i style="width:${j.away_win * 100}%;background:var(--fora)"></i>
    </div>
    <div class="faixa-legenda">
      <span class="l-casa"><b>${pct(j.home_win)}</b> ${j.home_short}</span>
      <span>empate <b>${pct(j.draw)}</b></span>
      <span class="l-fora">${j.away_short} <b>${pct(j.away_win)}</b></span>
    </div>
  </div>`;
}

// A matriz: 36 celulas, escala sequencial de um tom so (azul), claro para
// escuro. O placar mais provavel ganha contorno, que e rotulo direto e
// dispensa legenda.
function matrizPlacar(j) {
  const teto = 5;
  const grade = matrizPlacares(j.lambda_home, j.lambda_away, teto);
  const maior = Math.max(...grade.flat());

  let linhas = `<div class="eixo"></div>`;
  for (let f = 0; f <= teto; f++) linhas += `<div class="eixo">${f}</div>`;

  for (let c = 0; c <= teto; c++) {
    linhas += `<div class="eixo">${c}</div>`;
    for (let f = 0; f <= teto; f++) {
      const p = grade[c][f];
      // A intensidade e a raiz da razao: sem isso so a celula do topo
      // aparece e as outras somem no fundo.
      const forca = Math.sqrt(p / maior);
      const top = p === maior ? " top" : "";
      const rotulo = `${c}-${f}: ${(p * 100).toFixed(1)}%`;
      linhas += `<div class="celula${top}" title="${rotulo}"
        style="background:rgba(74,149,238,${(forca * 0.92).toFixed(3)});
               color:${forca > .55 ? "#fff" : "var(--ink-3)"}"
        >${p >= 0.04 ? Math.round(p * 100) : ""}</div>`;
    }
  }

  return `<div class="painel-titulo">Placar mais provável
      <i>quanto mais claro, mais provável &mdash; passe o mouse para o número</i></div>
    <div class="matriz">${linhas}</div>
    <div class="matriz-eixos">
      <span><b style="color:var(--casa)">↓</b> gols do ${j.home_short}</span>
      <span>gols do ${j.away_short} <b style="color:var(--fora)">→</b></span>
    </div>`;
}

// Quantos gols saem no jogo, em barras. Responde de um olhar se o jogo e
// travado ou aberto - coisa que "2,61 esperados" sozinho nao diz.
function distribuicaoGols(j) {
  const d = distTotal(j.lambda_home, j.lambda_away);
  const maior = Math.max(...d);
  const rotulos = ["0", "1", "2", "3", "4", "5+"];

  const colunas = d.map((p, i) => `<div class="dist-col${p === maior ? " pico" : ""}">
      <span>${Math.round(p * 100)}</span>
      <div class="dist-barra" style="height:${(p / maior * 100).toFixed(1)}%"
           title="${rotulos[i]} gols: ${(p * 100).toFixed(1)}%"></div>
    </div>`).join("");

  return `<div class="painel-titulo">Quantos gols saem
      <i>a chance de cada total, do 0 ao 5 ou mais</i></div>
    <div class="dist">${colunas}</div>
    <div class="dist-eixo">${rotulos.map(r => `<span>${r}</span>`).join("")}</div>`;
}

function leitura(j) {
  const h = j.highlight;
  if (!h || h.base === null || h.base === undefined) return "";
  const pontos = Math.round(h.delta * 100);
  if (Math.abs(pontos) < 3) {
    return `<div class="leitura">Nada neste jogo foge do que costuma acontecer
      no campeonato. <b>Pelos números, é uma partida comum.</b></div>`;
  }
  const direcao = pontos > 0 ? "acima" : "abaixo";
  const iv = (j.intervals || {})[h.chave];
  const faixa = iv
    ? ` (faixa ${Math.round(iv.lo * 100)}&ndash;${Math.round(iv.hi * 100)}%)`
    : "";
  return `<div class="leitura">
    O que mais chama atenção: <b>${h.market}</b> tem <b>${pct(h.prob)}</b> de
    chance${faixa}. No ${j.league_nome} isso acontece em ${pct(h.base)} dos
    jogos &mdash; ${Math.abs(pontos)} pontos ${direcao} do normal.
  </div>`;
}

function resumoDestaque(j) {
  const h = j.highlight;
  if (!h || h.delta === null || h.delta === undefined) return "";
  const pontos = Math.round(h.delta * 100);
  if (Math.abs(pontos) < 3) return `<span>nada foge do normal</span>`;
  const classe = pontos > 0 ? "up" : "down";
  return `<span><b>${h.market}</b> ${pct(h.prob)}
    <i class="delta ${classe}" style="display:inline;font-style:normal">
      ${pontos > 0 ? "+" : ""}${pontos}</i></span>`;
}

function blocoExtras(j) {
  const e = j.extras;
  if (!e) return "";
  const parte = (dados, titulo) => {
    if (!dados) return "";
    const linhas = Object.entries(dados.linhas)
      .map(([n, p]) => `<span><i>+${n.replace(".", ",")}</i> ${pct(p)}</span>`)
      .join("");
    // O arbitro, quando entrou na conta dos cartoes: quem e e quanto mexeu.
    const juiz = dados.arbitro
      ? `<i>com ${dados.arbitro.nome} (${dados.arbitro.jogos} jogos):
           ${dados.arbitro.fator >= 1 ? "+" : ""}${Math.round((dados.arbitro.fator - 1) * 100)}%</i>`
      : "";
    return `<div class="extra">
      <div class="extra-topo"><b>${dados.total.toFixed(1)}</b> ${titulo}
        <i>${dados.casa.toFixed(1)} do ${j.home_short} ·
           ${dados.fora.toFixed(1)} do ${j.away_short}</i> ${juiz}</div>
      <div class="extra-linhas">${linhas}</div>
    </div>`;
  };
  return `<div class="painel-titulo">Escanteios e cartões
      <i>estimativa mais fraca que a de gols &mdash; leia como ordem de grandeza</i></div>
    <div class="extras">
      ${parte(e.escanteios, "escanteios")}
      ${parte(e.cartoes, "cartões amarelos")}
    </div>`;
}

function escudo(url, alt) {
  if (!url) return `<div class="escudo"></div>`;
  // A copia publicada no claude.ai nao pode buscar imagem de fora: la os
  // escudos vem embutidos em window.ESCUDOS (ferramentas/preparar_artifact.py).
  url = (window.ESCUDOS && window.ESCUDOS[url]) || url;
  return `<img class="escudo" src="${url}" alt="" loading="lazy"
    onerror="this.style.visibility='hidden'">`;
}

function colocacaoAntes(posicao) {
  // Visitante: posicao perto do centro do card, rotulo ("visitante") do
  // lado de fora, perto do escudo.
  return posicao ? `<span class="colocacao">${posicao}&ordm; &middot; </span>` : "";
}

function colocacaoDepois(posicao) {
  // Mandante: mesma ideia espelhada - rotulo ("em casa") perto do escudo,
  // posicao perto do centro.
  return posicao ? `<span class="colocacao"> &middot; ${posicao}&ordm;</span>` : "";
}

function forma(jogos) {
  if (!jogos || !jogos.length) return "";
  const classe = { V: "bom", E: "alerta", D: "ruim" };
  const rotulo = { V: "Vitória", E: "Empate", D: "Derrota" };
  const pontos = jogos.map(jogo => {
    const mando = jogo.mando === "casa" ? "em casa" : "fora";
    // Sem a colocacao do adversario, "venceu" sozinho nao diz se foi
    // contra o lider ou o lanterna - por isso ela entra no hover sempre
    // que existir.
    const colocacao = jogo.colocacao_adversario
      ? ` (${jogo.colocacao_adversario}º colocado)` : "";
    const titulo = `${rotulo[jogo.resultado]} ${jogo.gols_time}-`
      + `${jogo.gols_adversario} vs ${jogo.adversario}${colocacao} &middot; ${mando}`;
    return `<i class="forma-ponto ${classe[jogo.resultado] || ""}" title="${titulo}">${jogo.resultado}</i>`;
  }).join("");
  return `<span class="forma">${pontos}</span>`;
}

function resumoDeForma(sequencia, saldo) {
  // Sequencia e saldo_recente sempre chegam juntos (os dois so existem
  // quando a colocacao existe) - se um falta, o outro nao teria com o que
  // formar uma frase completa.
  if (!sequencia || saldo === undefined || saldo === null) return "";
  const jogoOuJogos = sequencia.contagem === 1 ? "jogo" : "jogos";
  const texto = sequencia.tipo === "invicto"
    ? `Invicto há ${sequencia.contagem} ${jogoOuJogos}`
    : `${sequencia.contagem} ${jogoOuJogos} sem vencer`;
  const sinal = saldo > 0 ? "+" : "";
  return `<span class="resumo-forma">${texto} &middot; saldo ${sinal}${saldo}</span>`;
}

// ====================================================================
// O card
// ====================================================================

function card(j) {
  const d = j.deltas || {};
  const porques = (j.why || []).map(t => `<li>${t}</li>`).join("");

  return `<details class="card">
    <summary>
      <div class="card-topo">
        <span class="quando">${quando(j.utc_date)}</span>
        <span class="liga">${j.league_nome}</span>
        <span class="direita">
          <span class="selo ${j.tag}">${j.tag_label}</span>
          <span class="selo ${j.confidence}">Confiança ${j.confidence}</span>
        </span>
      </div>

      <div class="confronto">
        <div class="lado dono">
          ${escudo(j.home_crest)}
          <div>
            <div class="nome-time">${j.home_short}</div>
            <span class="mando">em casa${colocacaoDepois(j.home_colocacao)}</span>
            ${forma(j.home_forma)}
            ${resumoDeForma(j.home_sequencia, j.home_saldo_recente)}
          </div>
        </div>
        <div class="mega-bloco">
          <div class="mega">${j.expected_total.toFixed(2)}</div>
          <span class="mega-rotulo">gols esperados</span>
        </div>
        <div class="lado visita">
          ${escudo(j.away_crest)}
          <div>
            <div class="nome-time">${j.away_short}</div>
            <span class="mando">${colocacaoAntes(j.away_colocacao)}visitante</span>
            ${forma(j.away_forma)}
            ${resumoDeForma(j.away_sequencia, j.away_saldo_recente)}
          </div>
        </div>
      </div>

      ${faixaResultado(j)}

      <div class="destaque">
        ${resumoDestaque(j)}
        <span class="abrir">ver o jogo inteiro &rsaquo;</span>
      </div>
    </summary>

    <div class="corpo">
      <div class="painel">
        <div class="painel-titulo">Chance de cada coisa acontecer
          <i>o número à direita compara com o normal do campeonato</i></div>
        <div class="barras">
          ${barra("Mais de 0.5 gols", j.over_0_5, "var(--ink-2)", d.over_0_5)}
          ${barra("Mais de 1.5 gols", j.over_1_5, "var(--ink-2)", d.over_1_5)}
          ${barra("Mais de 2.5 gols", j.over_2_5, "var(--ink-2)", d.over_2_5)}
          ${barra("Mais de 3.5 gols", j.over_3_5, "var(--ink-2)", d.over_3_5)}
          ${barra("Mais de 4.5 gols", j.over_4_5, "var(--ink-2)", d.over_4_5)}
          ${barra("Ambas equipes marcam", j.btts, "var(--ink-2)", d.btts)}
          ${barra(j.home_short + " marca", j.home_scores, "var(--casa)", d.home_scores)}
          ${barra(j.home_short + " não leva gol", j.home_clean_sheet, "var(--casa-fraca)")}
          ${barra(j.away_short + " marca", j.away_scores, "var(--fora)", d.away_scores)}
          ${barra(j.away_short + " não leva gol", j.away_clean_sheet, "var(--fora-fraca)")}
          ${barra("Mais de 0.5 gols no 1º tempo", j.ht_over_0_5, "var(--alerta)", d.ht_over_0_5)}
          ${barra("Sai gol nos dois tempos", j.gol_nos_dois_tempos, "var(--alerta)")}
        </div>
      </div>

      <div class="painel">
        ${matrizPlacar(j)}
        <div style="margin-top:var(--esp-4)">${distribuicaoGols(j)}</div>
      </div>

      <div class="painel">
        <div class="painel-titulo">Leitura do jogo</div>
        ${leitura(j)}
        <ul class="porques">${porques}</ul>
        ${blocoExtras(j)}
        <div class="amostra">
          <b>${j.lambda_home.toFixed(2)}</b> gols do ${j.home_short} e
          <b>${j.lambda_away.toFixed(2)}</b> do ${j.away_short};
          ${j.ht_expected.toFixed(2)} no primeiro tempo e
          ${j.sh_expected.toFixed(2)} no segundo.<br>
          Calculado com ${j.home_games} jogos do ${j.home_short} em casa e
          ${j.away_games} do ${j.away_short} fora. Jogos antigos contam menos,
          então valem como ${j.home_games_eff} e ${j.away_games_eff} jogos
          recentes.
        </div>
      </div>
    </div>
  </details>`;
}

function render() {
  const ordem = document.getElementById("ordem").value;
  const termo = document.getElementById("busca").value;
  const lista = JOGOS.filter(j =>
    (ligaAtiva === "todas" || j.league_code === ligaAtiva)
    && passaNoDia(j, diaAtivo)
    && casaComBusca(j, termo)
  );

  const chaves = {
    // Confianca baixa desce na lista: o desvio existe, mas apoiado em pouco.
    leitura: j => -Math.abs((j.highlight || {}).delta || 0) * (j.confidence === "baixa" ? 0.5 : 1),
    data: j => j.utc_date,
    gols: j => -j.expected_total,
    over: j => -j.over_2_5,
    btts: j => -j.btts,
    under: j => -j.under_2_5,
  };
  lista.sort((a, b) => chaves[ordem](a) > chaves[ordem](b) ? 1 : -1);

  document.getElementById("grid").innerHTML = lista.map(card).join("");
  document.getElementById("vazio").hidden = lista.length > 0;
  document.getElementById("vazio").textContent = JOGOS.length
    ? "Nenhum jogo nesse dia. Tente outro filtro."
    : "Nenhum jogo marcado para os próximos dias.";
}

// Com 13 competicoes, chip por campeonato viraria uma parede de botoes.
// Lista ocupa uma linha e cabe qualquer quantidade.
function montarFiltros() {
  const alvo = document.getElementById("ligas");
  alvo.innerHTML = opcoesDeLiga(JOGOS)
    .map(([v, r]) => `<option value="${v}">${r}</option>`)
    .join("");
  alvo.addEventListener("change", () => {
    ligaAtiva = alvo.value;
    render();
  });
}

montarFiltros();
montarChipsDia(
  document.getElementById("dias"), JOGOS,
  valor => { diaAtivo = valor; render(); }, diaAtivo
);
document.getElementById("ordem").addEventListener("change", render);
document.getElementById("busca").addEventListener("input", render);
render();

__SCRIPT_ENTRADAS__

__SCRIPT_RESULTADOS__

__SCRIPT_AO_VIVO__

__SCRIPT_REVISAO__

// Troca de aba: as duas ja estao na pagina, so uma fica visivel. Nada de
// link para outro arquivo, que quebraria se alguem abrisse so este.
document.querySelectorAll(".nav button").forEach(botao => {
  botao.addEventListener("click", () => {
    const alvo = botao.dataset.tela;
    ["jogos", "entradas", "ao-vivo", "resultados", "revisao", "desempenho"]
      .forEach(tela => {
      document.getElementById("tela-" + tela).hidden = tela !== alvo;
    });
    document.querySelectorAll(".nav button")
      .forEach(b => b.classList.toggle("atual", b === botao));
  });
});
</script>
</body>
</html>
"""

NOTA = """
  <h2>De onde vêm esses números</h2>
  <p>
    A conta parte do que os dois times já fizeram: quantos gols o mandante
    costuma marcar jogando em casa, quantos o visitante costuma levar jogando
    fora, e assim por diante. Cruzando as duas coisas sai quantos gols cada
    lado deve fazer neste jogo. A partir daí, dá para calcular a chance de
    cada placar possível &mdash; e de tudo o mais: o total de gols, os dois
    times marcarem, quem ganha, o primeiro tempo.
  </p>
  <p>
    Jogos antigos contam, mas contam menos: um jogo de um ano atrás vale
    metade de um de hoje. E time com pouco histórico tem os números puxados
    para a média do campeonato, porque com quatro ou cinco jogos a diferença
    entre um time e outro ainda é quase sorteio. É isso que a etiqueta de
    confiança em cada jogo está dizendo.
  </p>
  <h2>E o árbitro?</h2>
  <p>
    Nos <b>gols</b>, ele não entra: descontada a liga, a variação de gols
    entre árbitros é <b>menor</b> que a de um sorteio aleatório.
  </p>
  <p>
    Nos <b>cartões</b>, entra. Quando a fonte já publicou quem apita (as
    planilhas e o FotMob publicam antes do jogo), os cartões esperados são
    corrigidos pelo histórico do árbitro: o quanto os jogos dele saíram acima
    ou abaixo do que os times previam, encolhido como se ele tivesse mais 40
    jogos na média. Medido em 5.813 jogos: melhora pequena (+0,5% nas linhas
    de cartões), mas acima do que o sorteio explica. O card mostra o árbitro
    e quanto ele mexeu.
  </p>
  <p>
    Tudo aqui descreve o que já aconteceu em campo. Não entra escalação,
    lesão, suspensão, importância do jogo nem troca de técnico. E não entram
    as cotações das casas de aposta, então este painel diz o que é provável,
    não o que está mal pago.
  </p>
"""


def _tabela_lucro(lucro):
    """
    Acertar muito e ganhar dinheiro nao sao a mesma coisa.

    Esta e a unica tabela do painel que fala de dinheiro, e so consegue falar
    das entradas cujo preco estava publicado quando elas apareceram - hoje
    uma minoria, porque a fonte gratuita de odds cobre poucos mercados.
    """
    if not lucro or not lucro.get("entradas"):
        return (
            "<h2>E deu lucro?</h2><p>Ainda não há entrada encerrada com o "
            "preço da casa guardado. A partir de agora, sempre que uma "
            "entrada aparecer num mercado com odd publicada, o preço fica "
            "gravado junto com ela. Quando o jogo termina, dá para somar: "
            "apostando 1 real em cada uma, sobrou ou faltou. É uma pergunta "
            "diferente de “a entrada bateu?” &mdash; e é a que paga a "
            "conta.</p>"
        )

    linhas = "".join(
        f"<tr><td>{f['familia']}</td><td>{f['entradas']}</td>"
        f"<td>{f['odd_media']:.2f}</td><td>{f['bateu']:.0%}</td>"
        f"<td>{f['retorno']:+.1%}</td></tr>"
        for f in lucro["familias"]
    )
    veredito = (
        "Está no azul, mas com pouca amostra ainda: no teste histórico o "
        "nosso modelo perdeu para o preço de fechamento das casas, então "
        "desconfie deste número antes de comemorar."
        if lucro["retorno"] > 0 else
        "Está no vermelho &mdash; que é, honestamente, o resultado esperado: "
        "no teste histórico o preço das casas previu os jogos melhor do que "
        "o nosso modelo."
    )

    return f"""
  <h2>E deu lucro?</h2>
  <p>
    {lucro['entradas']} entradas encerradas tinham o preço da casa guardado.
    Apostando 1 real em cada uma delas, o saldo seria de
    <b>{lucro['lucro']:+.2f}</b> &mdash; um retorno de
    <b>{lucro['retorno']:+.1%}</b> sobre o que foi apostado. {veredito}
  </p>
  <div class="tabela-rolavel">
    <table>
      <tr><th>Tipo de aposta</th><th>Entradas</th><th>Odd média</th>
          <th>Bateu</th><th>Retorno</th></tr>
      {linhas}
    </table>
  </div>
"""


def _tabela_entradas(acerto):
    """
    O modelo pode ser bom e a lista de entradas, ruim.

    A tabela de cima mede o modelo em cinco mercados fixos; esta mede as
    entradas que o painel de fato destacou, que e o que a pessoa usa.
    """
    if not acerto or not acerto.get("total"):
        return (
            "<h2>As entradas destacadas batem?</h2><p>Nenhuma entrada "
            "mostrada aqui chegou ao fim ainda. Cada execução guarda as que "
            "aparecem no painel e, quando o jogo termina, confere uma por "
            "uma contra o placar. Em poucas rodadas esta tabela começa a "
            "responder.</p>"
        )

    faixas = "".join(
        f"<tr><td>{f['faixa']}</td><td>{f['entradas']}</td>"
        f"<td>{f['previsto']:.0%}</td><td>{f['bateu']:.0%}</td></tr>"
        for f in acerto["faixas"]
    )
    familias = "".join(
        f"<tr><td>{f['familia']}</td><td>{f['entradas']}</td>"
        f"<td>{f['previsto']:.0%}</td><td>{f['bateu']:.0%}</td></tr>"
        for f in acerto["familias"]
    )

    return f"""
  <h2>As entradas destacadas batem?</h2>
  <p>
    {acerto['total']} entradas que apareceram neste painel já foram
    conferidas contra o placar. Se as duas últimas colunas andarem juntas, a
    chance mostrada é para ser levada a sério; se a última for menor, o
    painel está prometendo mais do que entrega.
  </p>
  <div class="tabela-rolavel">
    <table>
      <tr><th>Faixa de chance</th><th>Entradas</th><th>Prometido</th>
          <th>Bateu</th></tr>
      {faixas}
    </table>
  </div>
  <div class="tabela-rolavel">
    <table>
      <tr><th>Tipo de aposta</th><th>Entradas</th><th>Prometido</th>
          <th>Bateu</th></tr>
      {familias}
    </table>
  </div>
"""


def _tabela_acerto(metricas):
    """Brier, log loss e o ganho sobre o chute preguicoso."""
    if not metricas:
        return (
            "<h2>O quanto estas contas acertam</h2><p>Nenhum jogo que eu "
            "previ terminou ainda. Assim que a primeira rodada passar, esta "
            "tabela começa a comparar o que foi previsto com o que "
            "aconteceu.</p>"
        )

    linhas = "".join(
        f"<tr><td>{m['mercado']}</td><td>{m['jogos']}</td>"
        f"<td>{m['brier']:.3f}</td><td>{m['log_loss']:.3f}</td>"
        f"<td>{m['ganho']:+.1%}</td></tr>"
        for m in metricas
    )
    return f"""
  <h2>O quanto estas contas acertam</h2>
  <p>
    As duas primeiras colunas medem o tamanho do erro &mdash; quanto menor,
    melhor &mdash; e a segunda castiga com força quem crava um número alto e
    erra. A coluna que importa é a última: ela compara estas contas com o
    chute preguiçoso de sempre responder a taxa histórica do mercado
    (a de todos os jogos encerrados que o painel conhece).
    <b>0% quer dizer que não estou acrescentando nada</b>; negativo quer
    dizer que estou atrapalhando.
  </p>
  <div class="tabela-rolavel">
    <table>
      <tr><th>O que foi previsto</th><th>Jogos</th><th>Erro médio</th>
          <th>Erro com castigo</th><th>Ganho sobre o chute</th></tr>
      {linhas}
    </table>
  </div>
"""


def _tabela_calibracao(calibracao):
    if not calibracao:
        return (
            "<h2>Quando eu digo 70%, acontece 70% das vezes?</h2><p>Ainda não "
            "há jogo previsto que tenha terminado. A partir da próxima rodada "
            "esta tabela começa a responder.</p>"
        )

    linhas = "".join(
        f"<tr><td>{c['faixa']}</td><td>{c['jogos']}</td>"
        f"<td>{c['previsto']:.0%}</td><td>{c['observado']:.0%}</td></tr>"
        for c in calibracao
    )
    return f"""
  <h2>Quando eu digo 70%, acontece 70% das vezes?</h2>
  <p>
    Cada linha junta os jogos em que a previsão de <b>saírem 3 gols ou
    mais</b> caiu naquela faixa. Se as duas últimas colunas forem parecidas,
    o número é confiável; se forem distantes, ele está torto para mais ou
    para menos.
  </p>
  <div class="tabela-rolavel">
    <table>
      <tr><th>Faixa de chance</th><th>Jogos</th><th>Eu previ</th>
          <th>Aconteceu</th></tr>
      {linhas}
    </table>
  </div>
"""


def _rotulo_do_mercado(chave):
    """O nome do mercado na tela, com mandante/visitante no lugar dos times."""
    from modelo.modelo_de_gols import ENTRADAS

    frase = next((f for _, f, c in ENTRADAS if c == chave), chave)
    return frase.format(casa="Mandante", fora="Visitante")


def _tabela_todos_os_mercados(acerto):
    """
    Todos os mercados de todas as previsoes conferidas - nao so as entradas
    de 70%. Por faixa de chance (a pergunta "quando dizemos 40%, acontece
    40%?") e por mercado.
    """
    if not acerto:
        return ""
    if not acerto["conferidos"]:
        return f"""
  <h2>Todos os mercados, em todas as faixas</h2>
  <p>
    Cada mercado de cada previsão fica guardado, com qualquer chance, e é
    conferido depois do jogo. {acerto['pendentes']} esperando o apito final.
  </p>
"""

    def linha(rotulo, m):
        return (
            f"<tr><td>{rotulo}</td><td>{m['jogos']}</td>"
            f"<td>{m['previsto']:.0%}</td><td>{m['aconteceu']:.0%}</td>"
            f"<td>{m['veredito']}</td></tr>"
        )

    faixas = "".join(linha(f["faixa"], f) for f in acerto["faixas"])
    mercados = "".join(
        linha(_rotulo_do_mercado(m["chave"]), m) for m in acerto["mercados"]
    )
    cabecalho = (
        "<tr><th></th><th>conferidos</th><th>previsto</th>"
        "<th>aconteceu</th><th></th></tr>"
    )
    return f"""
  <h2>Todos os mercados, em todas as faixas</h2>
  <p>
    Não só as entradas de 70%: cada mercado de cada previsão, com qualquer
    chance, conferido depois do jogo. {acerto['conferidos']} conferidos,
    {acerto['pendentes']} esperando. "Dentro do esperado" é a diferença que o
    sorteio explica (menos de dois desvios); com menos de 30 conferidos, nenhum
    veredito.
  </p>
  <h3>Por faixa de chance</h3>
  <div class="tabela-rolavel"><table>{cabecalho}{faixas}</table></div>
  <h3>Por mercado</h3>
  <div class="tabela-rolavel"><table>{cabecalho}{mercados}</table></div>
"""


def _tabela_recalibracao(recalibracao):
    """
    A calibracao remedida nas previsoes conferidas (modelo.recalibracao):
    mercado a mercado, se o modelo esta confiante demais, timido demais ou
    calibrado - e se ja houve ajuste automatico.
    """
    if not recalibracao or not recalibracao.get("medicao"):
        return ""
    ajuste = recalibracao.get("ajuste") or {}
    novo = recalibracao.get("novo")
    if novo:
        estado = (
            f"<p><b>Ajuste novo hoje</b> em {', '.join(novo['mercados'])}: "
            "vale a partir da próxima atualização.</p>"
        )
    elif ajuste.get("quando"):
        estado = f"<p>Último ajuste automático em {ajuste['quando']}.</p>"
    else:
        estado = (
            "<p>Nenhum ajuste automático até agora: os k são os do "
            "backtest.</p>"
        )

    def numero(valor, formato):
        return format(valor, formato) if valor is not None else "&ndash;"

    linhas = "".join(
        "<tr>"
        f"<td>{m['mercado']}</td>"
        f"<td>{m['jogos']}</td>"
        f"<td>{numero(m['previsto'], '.0%')}</td>"
        f"<td>{numero(m['aconteceu'], '.0%')}</td>"
        f"<td>{numero(m['inclinacao'], '.2f')}</td>"
        f"<td>{m['veredito']}</td>"
        "</tr>"
        for m in recalibracao["medicao"]
    )
    return f"""
  <h2>Calibração, remedida sozinha</h2>
  <p>
    Quando o modelo diz 70%, acontece 70%? A inclinação responde: 1,00 é
    calibrado, abaixo disso o modelo está confiante demais, acima, tímido
    demais. Com 500 previsões conferidas ou mais e evidência forte, o k do
    mercado é ajustado sozinho (o 1X2 só é avisado, nunca ajustado).
  </p>
  {estado}
  <div class="tabela-rolavel">
    <table>
      <tr><th>mercado</th><th>jogos</th><th>previsto</th><th>aconteceu</th>
          <th>inclinação</th><th></th></tr>
      {linhas}
    </table>
  </div>
"""


def render(
    path, previsoes, entradas=(), calibracao=None, ignorados=None,
    metricas=None, minimo=0.70, acerto_entradas=None, lucro_entradas=None,
    resultados=None, revisao=None, recalibracao=None, acerto_dos_mercados=None,
):
    """Escreve o painel inteiro - as duas abas - em um arquivo so."""
    agora = datetime.now().astimezone().strftime("%d/%m/%Y %H:%M")
    ligas = len({p["league"] for p in previsoes})
    entradas_css = (
        painel_entradas.CSS + painel_resultados.CSS + painel_ao_vivo.CSS
        + painel_revisao.CSS
    )
    plural = "jogo" if len(previsoes) == 1 else "jogos"
    subtitulo = (
        f"{len(previsoes)} {plural} nos próximos dias, em "
        f"{ligas} campeonatos. Atualizado em {agora}."
    )
    if entradas:
        opcoes = "opção" if len(entradas) == 1 else "opções"
        subtitulo += (
            f" Ao todo, {len(entradas)} {opcoes} de aposta com "
            f"{minimo:.0%} de chance ou mais — o número na aba Entradas "
            "é o do dia que estiver filtrado."
        )
    if ignorados:
        if len(ignorados) == 1:
            subtitulo += (
                " Outro jogo ficou de fora porque ainda não coletamos o "
                "histórico do campeonato dele."
            )
        else:
            subtitulo += (
                f" Outros {len(ignorados)} jogos ficaram de fora porque "
                "ainda não coletamos o histórico dos campeonatos deles."
            )

    enxutas = [
        {k: v for k, v in e.items() if k not in CAMPOS_DO_JOGO}
        for e in entradas
    ]
    jogos = [
        {k: v for k, v in p.items() if k not in CAMPOS_INTERNOS}
        for p in previsoes
    ]

    html = (
        TEMPLATE
        .replace("__ESTILO__", ESTILO.replace("__CSS_ENTRADAS__", entradas_css))
        .replace("__SECAO_ENTRADAS__", painel_entradas.SECAO)
        .replace("__SCRIPT_ENTRADAS__", painel_entradas.SCRIPT)
        .replace("__SECAO_RESULTADOS__", painel_resultados.SECAO)
        .replace("__SECAO_AO_VIVO__", painel_ao_vivo.SECAO)
        .replace("__SCRIPT_AO_VIVO__", painel_ao_vivo.SCRIPT)
        .replace("__SECAO_REVISAO__", painel_revisao.SECAO)
        .replace(
            "__SCRIPT_REVISAO__",
            painel_revisao.SCRIPT.replace(
                "__REVISAO__",
                json.dumps(
                    compacto(revisao or {"ligas": [], "jogos": 0}),
                    ensure_ascii=False,
                ),
            ),
        )
        .replace(
            "__SCRIPT_RESULTADOS__",
            painel_resultados.SCRIPT.replace(
                "__RESULTADOS__",
                json.dumps(
                    compacto(resultados or {"campeonatos": []}),
                    ensure_ascii=False,
                ),
            ),
        )
        .replace("__ENTRADAS__", json.dumps(compacto(enxutas), ensure_ascii=False))
        .replace("__SUBTITULO__", subtitulo)
        .replace(
            "__RODAPE__",
            _tabela_entradas(acerto_entradas)
            + _tabela_lucro(lucro_entradas)
            + _tabela_acerto(metricas)
            + _tabela_calibracao(calibracao)
            + _tabela_todos_os_mercados(acerto_dos_mercados)
            + _tabela_recalibracao(recalibracao)
            + NOTA
            + painel_entradas.NOTA
            + painel_resultados.NOTA
            + painel_ao_vivo.NOTA
            + painel_revisao.NOTA,
        )
        .replace("__DADOS__", json.dumps(compacto(jogos), ensure_ascii=False))
    )

    destino = Path(path)
    destino.write_text(html, encoding="utf-8")
    return destino
