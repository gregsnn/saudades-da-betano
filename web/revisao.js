// Aba Revisao: previsto x aconteceu, por liga e rodada, com a variacao
// natural na conta (modelo/revisao.py). Mesma leitura do jogos.html
// (saida/painel_revisao.py).

import { html, pct, Carregando, useDados } from "./util.js";

function data(iso) { const [, m, d] = iso.split("-"); return d + "/" + m; }

const CLASSE_DO_VEREDITO = {
  "dentro do esperado": "dentro",
  "fora do esperado": "fora",
  "erro sistemático": "sistematico",
};

function Veredito({ v }) {
  return html`<span class=${"rv-veredito " + (CLASSE_DO_VEREDITO[v] || "")}>${v}</span>`;
}

function Gols({ g }) {
  if (!g) return null;
  return html`<div class="rv-linha">Gols por jogo: previsto${" "}
    <b>${g.por_jogo_esperado.toFixed(2)}</b>, saiu <b>${g.por_jogo_saiu.toFixed(2)}</b>
    <${Veredito} v=${g.veredito} /></div>`;
}

function Surpresa({ s }) {
  if (!s) return null;
  const texto = s.real > s.esperada
    ? "os resultados surpreenderam mais do que o modelo esperava"
    : "os resultados surpreenderam menos do que o modelo esperava";
  return html`<div class="rv-linha">Quem venceu: ${texto} <${Veredito} v=${s.veredito} /></div>`;
}

function Mercados({ mercados }) {
  if (!mercados || !mercados.length) return null;
  return html`<table class="rv-tabela">
    <tr><th>mercado</th><th>previsto</th><th>aconteceu</th><th></th></tr>
    ${mercados.map(m => html`<tr>
      <td>${m.mercado}</td>
      <td>${pct(m.previsto)}</td>
      <td>${pct(m.aconteceu)}</td>
      <td><${Veredito} v=${m.veredito} /></td>
    </tr>`)}
  </table>`;
}

function Jogo({ j }) {
  return html`<div class="rv-jogo">
    <span>${data(j.data)} · ${j.casa} <b>${j.gols_casa}–${j.gols_fora}</b> ${j.fora}
      ${j.gols_esperados !== null ? ` · previstos ${j.gols_esperados.toFixed(1)} gols` : ""}</span>
    <span>
      ${j.chance_do_resultado !== null ? `o resultado tinha ${pct(j.chance_do_resultado)} ` : ""}
      ${j.rotulo ? html`<span class=${"rv-rotulo" + (j.rotulo === "zebra" ? "" : " favorito")}>
        ${j.rotulo}</span>` : null}
    </span>
  </div>`;
}

function Rodada({ r, i }) {
  const datas = r.de === r.ate ? data(r.de) : `${data(r.de)} a ${data(r.ate)}`;
  return html`
    <div class="rv-titulo">
      ${i === 0 ? "Última rodada" : "Rodada anterior"} · ${datas} · ${r.resumo.jogos} jogos</div>
    <${Gols} g=${r.resumo.gols} />
    <${Surpresa} s=${r.resumo.surpresa_1x2} />
    <${Mercados} mercados=${r.resumo.mercados} />
    <div class="rv-titulo">Do mais surpreendente ao mais esperado</div>
    ${r.jogos.map(j => html`<${Jogo} j=${j} />`)}`;
}

function Liga({ l }) {
  const a = l.acumulado;
  // Liga com erro sistematico abre sozinha: e o que precisa ser visto.
  const alerta = [a.gols, a.surpresa_1x2, ...a.mercados]
    .filter(x => x && x.veredito === "erro sistemático").length;
  const n = l.competicoes && l.competicoes.length;
  return html`<details class="rv-liga" open=${alerta > 0}>
    <summary>
      <span class="rv-nome">${l.liga}</span>
      ${n ? html`<span class="rv-sub">soma de ${n} ${n === 1 ? "competição" : "competições"}</span>` : null}
      ${alerta ? html`<${Veredito} v="erro sistemático" />`
        : html`<span class="rv-sub">${a.jogos} jogos conferidos</span>`}
    </summary>
    <div class="rv-corpo">
      <div class="rv-titulo">Tudo que já foi conferido nesta liga · ${a.jogos} jogos</div>
      <${Gols} g=${a.gols} />
      <${Surpresa} s=${a.surpresa_1x2} />
      <${Mercados} mercados=${a.mercados} />
      ${l.rodadas.map((r, i) => html`<${Rodada} r=${r} i=${i} />`)}
    </div>
  </details>`;
}

export function TelaRevisao() {
  const { dados, erro } = useDados("revisao");
  if (!dados) return html`<${Carregando} erro=${erro} />`;
  return html`<section>
    <div class="aviso">
      <b>O modelo errou, ou só deu azar?</b> Chance não é certeza: 60% de
      vitória quer dizer que em 4 de cada 10 jogos assim o favorito <b>não</b>
      vence. Por isso cada número aqui é comparado com o que o próprio modelo
      esperava, <b>contando a variação natural</b>.
      <br /><br />
      <${Veredito} v="dentro do esperado" /> a rodada ficou na faixa normal de sorteio.${" "}
      <${Veredito} v="fora do esperado" /> passou de dois desvios: vale olhar, mas uma
      rodada assim em cada vinte é puro acaso.${" "}
      <${Veredito} v="erro sistemático" /> o mesmo desvio se repete em 30 jogos ou mais
      da liga: aí é o modelo, não o sorteio.
    </div>
    ${dados.ligas.length
      ? dados.ligas.map(l => html`<${Liga} key=${l.liga} l=${l} />`)
      : html`<div class="empty">Ainda não há jogos conferidos. A revisão aparece
          depois da primeira rodada com previsão registrada.</div>`}
  </section>`;
}
