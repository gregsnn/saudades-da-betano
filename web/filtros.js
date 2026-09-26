// Os filtros que Jogos e Destaques dividem: dia, campeonato e busca por
// time. As regras sao as mesmas nas duas abas, entao moram num lugar so.

import { html, diasAte, normalizar } from "./util.js";

export function passaNoDia(j, filtro) {
  const d = diasAte(j.utc_date);
  if (filtro === "todos") return true;
  if (filtro === "3") return d <= 2;
  if (filtro === "7") return d <= 6;
  return d === Number(filtro);
}

// Os dias que realmente tem jogo viram filtro. Em parada de selecao as
// ligas ficam semanas sem jogar: os recortes curtos so aparecem quando ha
// jogo neles, e o padrao cai para o primeiro que tiver.
export function opcoesDeDia(lista) {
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
export function opcoesDeLiga(lista) {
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

export function casaComBusca(jogo, termo) {
  if (!termo) return true;
  const alvo = normalizar(`${jogo.home_short} ${jogo.away_short} ${jogo.home} ${jogo.away}`);
  return normalizar(termo).split(/\s+/).every(parte => alvo.includes(parte));
}

export function ChipsDia({ opcoes, atual, aoTrocar }) {
  return html`<div class="chips">
    ${opcoes.map(([v, r]) => html`<button class=${"chip" + (v === atual ? " on" : "")}
      onClick=${() => aoTrocar(v)}>${r}</button>`)}
  </div>`;
}

export function Busca({ valor, aoTrocar }) {
  return html`<input class="busca" type="search" placeholder="Buscar time..."
    value=${valor} onInput=${e => aoTrocar(e.currentTarget.value)} />`;
}

// Uma lista de escolha: [[valor, rotulo], ...].
export function Escolha({ valor, opcoes, aoTrocar }) {
  return html`<select value=${valor} onChange=${e => aoTrocar(e.currentTarget.value)}>
    ${opcoes.map(([v, r]) => html`<option value=${v}>${r}</option>`)}
  </select>`;
}
