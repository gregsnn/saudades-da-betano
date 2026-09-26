// Aba Jogos: os proximos jogos, um card por jogo. Mesma leitura do
// jogos.html (saida/painel_html.py), agora como componentes: o card, os
// filtros e a lista se desenham de novo sozinhos quando um filtro muda.

import { useMemo, useState } from "preact/hooks";
import {
  html, pct, quando, diasAte, normalizar, matrizPlacares, distTotal, Escudo,
  Carregando, useDados,
} from "./util.js";

// ====================================================================
// Filtros
// ====================================================================

function passaNoDia(j, filtro) {
  const d = diasAte(j.utc_date);
  if (filtro === "todos") return true;
  if (filtro === "3") return d <= 2;
  if (filtro === "7") return d <= 6;
  return d === Number(filtro);
}

// Os dias que realmente tem jogo viram filtro. Em parada de selecao as
// ligas ficam semanas sem jogar: os recortes curtos so aparecem quando ha
// jogo neles, e o padrao cai para o primeiro que tiver.
function opcoesDeDia(lista) {
  const dias = lista.map(j => diasAte(j.utc_date));
  const tem = filtro => lista.some(j => passaNoDia(j, filtro));
  const nomes = { 0: "Hoje", 1: "Amanhã", 2: "Depois de amanhã" };
  const opcoes = [];
  if (tem("3")) opcoes.push(["3", "Próximos 3 dias"]);
  [0, 1, 2].forEach(d => { if (dias.includes(d)) opcoes.push([String(d), nomes[d]]); });
  if (tem("7") && dias.some(d => d > 2)) opcoes.push(["7", "Próximos 7 dias"]);
  if (dias.some(d => d > 6)) opcoes.push(["todos", "Tudo o que já tem data"]);
  return opcoes.length ? opcoes : [["todos", "Tudo o que já tem data"]];
}

// Por nome, com quantos jogos cada competicao tem.
function opcoesDeLiga(lista) {
  const contagem = new Map();
  lista.forEach(j => {
    const atual = contagem.get(j.league_code) || { nome: j.league_curto, n: 0 };
    atual.n += 1;
    contagem.set(j.league_code, atual);
  });
  const ordenadas = [...contagem].sort((a, b) => a[1].nome.localeCompare(b[1].nome));
  return [
    ["todas", `Todos os campeonatos (${lista.length})`],
    ...ordenadas.map(([codigo, { nome, n }]) => [codigo, `${nome} (${n})`]),
  ];
}

function casaComBusca(jogo, termo) {
  if (!termo) return true;
  const alvo = normalizar(`${jogo.home_short} ${jogo.away_short} ${jogo.home} ${jogo.away}`);
  return normalizar(termo).split(/\s+/).every(parte => alvo.includes(parte));
}

const ORDENS = {
  // Confianca baixa desce na lista: o desvio existe, mas apoiado em pouco.
  leitura: j => -Math.abs((j.highlight || {}).delta || 0) * (j.confidence === "baixa" ? 0.5 : 1),
  data: j => j.utc_date,
  gols: j => -j.expected_total,
  over: j => -j.over_2_5,
  btts: j => -j.btts,
  under: j => -j.under_2_5,
};

// ====================================================================
// Pecas do card
// ====================================================================

function Delta({ delta }) {
  if (delta === null || delta === undefined) return html`<div class="delta"></div>`;
  const pontos = Math.round(delta * 100);
  if (Math.abs(pontos) < 3) return html`<div class="delta zero">=</div>`;
  return html`<div class=${"delta " + (pontos > 0 ? "up" : "down")}>
    ${pontos > 0 ? "+" : ""}${pontos}</div>`;
}

// Barras finas: azul quando e sobre o mandante, laranja sobre o visitante,
// neutra quando e sobre o jogo inteiro.
function Barra({ rotulo, valor, cor, delta }) {
  return html`<div class="linha-barra">
    <label>${rotulo}</label>
    <div class="valor">${pct(valor)}</div>
    <${Delta} delta=${delta} />
    <div class="trilho">
      <div class="preenche"
        style=${`width:${(valor * 100).toFixed(1)}%;background:${cor || "var(--ink-3)"}`}></div>
    </div>
  </div>`;
}

// Quem ganha, como escala divergente: mandante de um lado, visitante do
// outro, empate no cinza do meio.
function FaixaResultado({ j }) {
  return html`<div class="quemganha">
    <div class="faixa">
      <i style=${`width:${j.home_win * 100}%;background:var(--casa)`}></i>
      <i style=${`width:${j.draw * 100}%;background:var(--neutro)`}></i>
      <i style=${`width:${j.away_win * 100}%;background:var(--fora)`}></i>
    </div>
    <div class="faixa-legenda">
      <span class="l-casa"><b>${pct(j.home_win)}</b> ${j.home_short}</span>
      <span>empate <b>${pct(j.draw)}</b></span>
      <span class="l-fora">${j.away_short} <b>${pct(j.away_win)}</b></span>
    </div>
  </div>`;
}

// 36 celulas num tom so, claro para escuro; o placar mais provavel ganha
// contorno.
function MatrizPlacar({ j }) {
  const teto = 5;
  const grade = matrizPlacares(j.lambda_home, j.lambda_away, teto);
  const maior = Math.max(...grade.flat());
  const celulas = [html`<div class="eixo"></div>`];
  for (let f = 0; f <= teto; f++) celulas.push(html`<div class="eixo">${f}</div>`);
  for (let c = 0; c <= teto; c++) {
    celulas.push(html`<div class="eixo">${c}</div>`);
    for (let f = 0; f <= teto; f++) {
      const p = grade[c][f];
      // A raiz da razao: sem ela so a celula do topo aparece.
      const forca = Math.sqrt(p / maior);
      celulas.push(html`<div class=${"celula" + (p === maior ? " top" : "")}
        title=${`${c}-${f}: ${(p * 100).toFixed(1)}%`}
        style=${`background:rgba(74,149,238,${(forca * 0.92).toFixed(3)});`
          + `color:${forca > .55 ? "#fff" : "var(--ink-3)"}`}
        >${p >= 0.04 ? Math.round(p * 100) : ""}</div>`);
    }
  }
  return html`
    <div class="painel-titulo">Placar mais provável
      <i>quanto mais claro, mais provável — passe o mouse para o número</i></div>
    <div class="matriz">${celulas}</div>
    <div class="matriz-eixos">
      <span><b style="color:var(--casa)">↓</b> gols do ${j.home_short}</span>
      <span>gols do ${j.away_short} <b style="color:var(--fora)">→</b></span>
    </div>`;
}

// Quantos gols saem: responde de um olhar se o jogo e travado ou aberto.
function DistribuicaoGols({ j }) {
  const d = distTotal(j.lambda_home, j.lambda_away);
  const maior = Math.max(...d);
  const rotulos = ["0", "1", "2", "3", "4", "5+"];
  return html`
    <div class="painel-titulo">Quantos gols saem
      <i>a chance de cada total, do 0 ao 5 ou mais</i></div>
    <div class="dist">
      ${d.map((p, i) => html`<div class=${"dist-col" + (p === maior ? " pico" : "")}>
        <span>${Math.round(p * 100)}</span>
        <div class="dist-barra" style=${`height:${(p / maior * 100).toFixed(1)}%`}
             title=${`${rotulos[i]} gols: ${(p * 100).toFixed(1)}%`}></div>
      </div>`)}
    </div>
    <div class="dist-eixo">${rotulos.map(r => html`<span>${r}</span>`)}</div>`;
}

function Leitura({ j }) {
  const h = j.highlight;
  if (!h || h.base === null || h.base === undefined) return null;
  const pontos = Math.round(h.delta * 100);
  if (Math.abs(pontos) < 3) {
    return html`<div class="leitura">Nada neste jogo foge do que costuma acontecer
      no campeonato. <b>Pelos números, é uma partida comum.</b></div>`;
  }
  const iv = (j.intervals || {})[h.chave];
  const faixa = iv ? ` (faixa ${Math.round(iv.lo * 100)}–${Math.round(iv.hi * 100)}%)` : "";
  return html`<div class="leitura">
    O que mais chama atenção: <b>${h.market}</b> tem <b>${pct(h.prob)}</b> de
    chance${faixa}. No ${j.league_nome} isso acontece em ${pct(h.base)} dos
    jogos — ${Math.abs(pontos)} pontos ${pontos > 0 ? "acima" : "abaixo"} do normal.
  </div>`;
}

function ResumoDestaque({ j }) {
  const h = j.highlight;
  if (!h || h.delta === null || h.delta === undefined) return null;
  const pontos = Math.round(h.delta * 100);
  if (Math.abs(pontos) < 3) return html`<span>nada foge do normal</span>`;
  return html`<span><b>${h.market}</b> ${pct(h.prob)}${" "}
    <i class=${"delta " + (pontos > 0 ? "up" : "down")}
       style="display:inline;font-style:normal">${pontos > 0 ? "+" : ""}${pontos}</i></span>`;
}

function Extras({ j }) {
  const e = j.extras;
  if (!e) return null;
  const parte = (dados, titulo) => {
    if (!dados) return null;
    const juiz = dados.arbitro && html`<i>com ${dados.arbitro.nome}
      (${dados.arbitro.jogos} jogos): ${dados.arbitro.fator >= 1 ? "+" : ""}${Math.round((dados.arbitro.fator - 1) * 100)}%</i>`;
    return html`<div class="extra">
      <div class="extra-topo"><b>${dados.total.toFixed(1)}</b> ${titulo}${" "}
        <i>${dados.casa.toFixed(1)} do ${j.home_short} · ${dados.fora.toFixed(1)} do ${j.away_short}</i>
        ${" "}${juiz}</div>
      <div class="extra-linhas">
        ${Object.entries(dados.linhas).map(([n, p]) =>
          html`<span><i>+${n.replace(".", ",")}</i> ${pct(p)}</span>`)}
      </div>
    </div>`;
  };
  return html`
    <div class="painel-titulo">Escanteios e cartões
      <i>estimativa mais fraca que a de gols — leia como ordem de grandeza</i></div>
    <div class="extras">
      ${parte(e.escanteios, "escanteios")}
      ${parte(e.cartoes, "cartões amarelos")}
    </div>`;
}

const CLASSE_DA_FORMA = { V: "bom", E: "alerta", D: "ruim" };
const NOME_DA_FORMA = { V: "Vitória", E: "Empate", D: "Derrota" };

function Forma({ jogos }) {
  if (!jogos || !jogos.length) return null;
  return html`<span class="forma">${jogos.map(jogo => {
    const mando = jogo.mando === "casa" ? "em casa" : "fora";
    // Sem a colocacao do adversario, "venceu" nao diz se foi contra o lider.
    const colocacao = jogo.colocacao_adversario ? ` (${jogo.colocacao_adversario}º colocado)` : "";
    const titulo = `${NOME_DA_FORMA[jogo.resultado]} ${jogo.gols_time}-${jogo.gols_adversario}`
      + ` vs ${jogo.adversario}${colocacao} · ${mando}`;
    return html`<i class=${"forma-ponto " + (CLASSE_DA_FORMA[jogo.resultado] || "")}
      title=${titulo}>${jogo.resultado}</i>`;
  })}</span>`;
}

function ResumoDeForma({ sequencia, saldo }) {
  if (!sequencia || saldo === undefined || saldo === null) return null;
  const jogos = sequencia.contagem === 1 ? "jogo" : "jogos";
  const texto = sequencia.tipo === "invicto"
    ? `Invicto há ${sequencia.contagem} ${jogos}`
    : `${sequencia.contagem} ${jogos} sem vencer`;
  return html`<span class="resumo-forma">${texto} · saldo ${saldo > 0 ? "+" : ""}${saldo}</span>`;
}

function Lado({ j, lado }) {
  const casa = lado === "home";
  const colocacao = j[`${lado}_colocacao`];
  return html`<div class=${"lado " + (casa ? "dono" : "visita")}>
    <${Escudo} url=${j[`${lado}_crest`]} />
    <div>
      <div class="nome-time">${j[`${lado}_short`]}</div>
      <span class="mando">
        ${!casa && colocacao ? html`<span class="colocacao">${colocacao}º · </span>` : null}
        ${casa ? "em casa" : "visitante"}
        ${casa && colocacao ? html`<span class="colocacao"> · ${colocacao}º</span>` : null}
      </span>
      <${Forma} jogos=${j[`${lado}_forma`]} />
      <${ResumoDeForma} sequencia=${j[`${lado}_sequencia`]} saldo=${j[`${lado}_saldo_recente`]} />
    </div>
  </div>`;
}

// O corpo do card so e montado quando o card abre: com centenas de jogos,
// montar 36 celulas de matriz para cada um travaria a primeira pintura.
function Corpo({ j }) {
  const d = j.deltas || {};
  return html`<div class="corpo">
    <div class="painel">
      <div class="painel-titulo">Chance de cada coisa acontecer
        <i>o número à direita compara com o normal do campeonato</i></div>
      <div class="barras">
        <${Barra} rotulo="Mais de 0.5 gols" valor=${j.over_0_5} cor="var(--ink-2)" delta=${d.over_0_5} />
        <${Barra} rotulo="Mais de 1.5 gols" valor=${j.over_1_5} cor="var(--ink-2)" delta=${d.over_1_5} />
        <${Barra} rotulo="Mais de 2.5 gols" valor=${j.over_2_5} cor="var(--ink-2)" delta=${d.over_2_5} />
        <${Barra} rotulo="Mais de 3.5 gols" valor=${j.over_3_5} cor="var(--ink-2)" delta=${d.over_3_5} />
        <${Barra} rotulo="Mais de 4.5 gols" valor=${j.over_4_5} cor="var(--ink-2)" delta=${d.over_4_5} />
        <${Barra} rotulo="Ambas equipes marcam" valor=${j.btts} cor="var(--ink-2)" delta=${d.btts} />
        <${Barra} rotulo=${j.home_short + " marca"} valor=${j.home_scores} cor="var(--casa)" delta=${d.home_scores} />
        <${Barra} rotulo=${j.home_short + " não leva gol"} valor=${j.home_clean_sheet} cor="var(--casa-fraca)" />
        <${Barra} rotulo=${j.away_short + " marca"} valor=${j.away_scores} cor="var(--fora)" delta=${d.away_scores} />
        <${Barra} rotulo=${j.away_short + " não leva gol"} valor=${j.away_clean_sheet} cor="var(--fora-fraca)" />
        <${Barra} rotulo="Mais de 0.5 gols no 1º tempo" valor=${j.ht_over_0_5} cor="var(--alerta)" delta=${d.ht_over_0_5} />
        <${Barra} rotulo="Sai gol nos dois tempos" valor=${j.gol_nos_dois_tempos} cor="var(--alerta)" />
      </div>
    </div>

    <div class="painel">
      <${MatrizPlacar} j=${j} />
      <div style="margin-top:var(--esp-4)"><${DistribuicaoGols} j=${j} /></div>
    </div>

    <div class="painel">
      <div class="painel-titulo">Leitura do jogo</div>
      <${Leitura} j=${j} />
      <ul class="porques">${(j.why || []).map(t => html`<li>${t}</li>`)}</ul>
      <${Extras} j=${j} />
      <div class="amostra">
        <b>${j.lambda_home.toFixed(2)}</b> gols do ${j.home_short} e${" "}
        <b>${j.lambda_away.toFixed(2)}</b> do ${j.away_short};${" "}
        ${j.ht_expected.toFixed(2)} no primeiro tempo e ${j.sh_expected.toFixed(2)} no segundo.<br />
        Calculado com ${j.home_games} jogos do ${j.home_short} em casa e ${j.away_games}${" "}
        do ${j.away_short} fora. Jogos antigos contam menos, então valem como${" "}
        ${j.home_games_eff} e ${j.away_games_eff} jogos recentes.
      </div>
    </div>
  </div>`;
}

function Card({ j }) {
  const [aberto, setAberto] = useState(false);
  return html`<details class="card" onToggle=${e => setAberto(e.currentTarget.open)}>
    <summary>
      <div class="card-topo">
        <span class="quando">${quando(j.utc_date)}</span>
        <span class="liga">${j.league_nome}</span>
        <span class="direita">
          <span class=${"selo " + j.tag}>${j.tag_label}</span>
          <span class=${"selo " + j.confidence}>Confiança ${j.confidence}</span>
        </span>
      </div>
      <div class="confronto">
        <${Lado} j=${j} lado="home" />
        <div class="mega-bloco">
          <div class="mega">${j.expected_total.toFixed(2)}</div>
          <span class="mega-rotulo">gols esperados</span>
        </div>
        <${Lado} j=${j} lado="away" />
      </div>
      <${FaixaResultado} j=${j} />
      <div class="destaque">
        <${ResumoDestaque} j=${j} />
        <span class="abrir">ver o jogo inteiro ›</span>
      </div>
    </summary>
    ${aberto ? html`<${Corpo} j=${j} />` : null}
  </details>`;
}

// ====================================================================
// A aba
// ====================================================================

export function TelaJogos() {
  const { dados: jogos, erro } = useDados("jogos");
  const [dia, setDia] = useState(null);
  const [liga, setLiga] = useState("todas");
  const [ordem, setOrdem] = useState("leitura");
  const [busca, setBusca] = useState("");

  const dias = useMemo(() => (jogos ? opcoesDeDia(jogos) : []), [jogos]);
  const ligas = useMemo(() => (jogos ? opcoesDeLiga(jogos) : []), [jogos]);
  const diaAtivo = dia || (dias[0] && dias[0][0]);

  const lista = useMemo(() => {
    if (!jogos) return [];
    const chave = ORDENS[ordem];
    return jogos
      .filter(j => (liga === "todas" || j.league_code === liga)
        && passaNoDia(j, diaAtivo) && casaComBusca(j, busca))
      .sort((a, b) => (chave(a) > chave(b) ? 1 : -1));
  }, [jogos, liga, diaAtivo, busca, ordem]);

  if (!jogos) return html`<${Carregando} erro=${erro} />`;

  return html`<section>
    <div class="controls">
      <div class="chips">
        ${dias.map(([v, r]) => html`<button class=${"chip" + (v === diaAtivo ? " on" : "")}
          onClick=${() => setDia(v)}>${r}</button>`)}
      </div>
      <div class="barra-filtros">
        <input class="busca" type="search" placeholder="Buscar time..."
          value=${busca} onInput=${e => setBusca(e.currentTarget.value)} />
        <select value=${liga} onChange=${e => setLiga(e.currentTarget.value)}>
          ${ligas.map(([v, r]) => html`<option value=${v}>${r}</option>`)}
        </select>
        <select value=${ordem} onChange=${e => setOrdem(e.currentTarget.value)}>
          <option value="leitura">Jogos que mais fogem do normal primeiro</option>
          <option value="data">Por horário do jogo</option>
          <option value="gols">Mais gols esperados primeiro</option>
          <option value="over">Maior chance de sair 3 gols ou mais</option>
          <option value="btts">Maior chance de os dois times marcarem</option>
          <option value="under">Maior chance de sair no máximo 2 gols</option>
        </select>
      </div>
    </div>
    ${lista.length
      ? html`<div class="grid">${lista.map(j => html`<${Card} key=${j.fixture_id} j=${j} />`)}</div>`
      : html`<div class="empty">${jogos.length
          ? "Nenhum jogo nesse dia. Tente outro filtro."
          : "Nenhum jogo marcado para os próximos dias."}</div>`}
  </section>`;
}
