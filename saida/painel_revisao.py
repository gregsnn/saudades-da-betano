"""
A aba Revisão: depois da rodada, o modelo errou ou só deu azar?

Os números vêm prontos de modelo.revisao. Aqui é só a tela: por liga, o
acumulado de todos os jogos conferidos (onde erro sistemático aparece) e as
últimas rodadas, cada uma com o que se esperava, o que saiu e o jogo que
mais surpreendeu.

Como nas outras abas, CSS e JS moram em strings cruas.
"""

CSS = r"""
  /* ==================================================================
     ABA REVISAO
     ================================================================== */
  .rv-veredito {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: var(--t-pp);
    font-weight: 800;
    white-space: nowrap;
    border: 1px solid var(--linha);
    color: var(--ink-3);
  }
  .rv-veredito.dentro { color: var(--bom); border-color: rgba(52,211,153,.3); }
  .rv-veredito.fora { color: var(--alerta); border-color: rgba(251,191,36,.35); }
  .rv-veredito.sistematico { color: var(--ruim); border-color: rgba(251,113,133,.4); }

  .rv-liga {
    background: var(--sup-1);
    border: 1px solid var(--linha);
    border-radius: var(--r-g);
    margin-bottom: var(--esp-4);
    overflow: hidden;
  }
  .rv-liga > summary {
    list-style: none;
    cursor: pointer;
    padding: var(--esp-3) var(--esp-4);
    display: flex;
    flex-wrap: wrap;
    gap: var(--esp-2) var(--esp-4);
    align-items: center;
    background: linear-gradient(180deg, var(--sup-2), var(--sup-1));
  }
  .rv-liga > summary::-webkit-details-marker { display: none; }
  .rv-nome { font-weight: 800; font-size: var(--t-m); color: var(--ink); }
  .rv-sub { font-size: var(--t-p); color: var(--ink-2); }
  .rv-corpo { padding: var(--esp-3) var(--esp-4) var(--esp-4); }
  .rv-titulo {
    font-size: var(--t-pp);
    font-weight: 800;
    letter-spacing: .06em;
    text-transform: uppercase;
    color: var(--ink-3);
    margin: var(--esp-4) 0 var(--esp-2);
  }
  .rv-linha {
    font-size: var(--t-p);
    color: var(--ink-2);
    margin: var(--esp-1) 0;
    display: flex;
    flex-wrap: wrap;
    gap: var(--esp-2);
    align-items: center;
  }
  .rv-linha b { color: var(--ink); }
  .rv-tabela {
    width: 100%;
    min-width: 0;
    border-collapse: collapse;
    font-size: var(--t-p);
    margin-top: var(--esp-2);
  }
  .rv-tabela th {
    text-align: right;
    color: var(--ink-3);
    font-size: var(--t-pp);
    font-weight: 700;
    padding-bottom: var(--esp-1);
  }
  .rv-tabela td {
    text-align: right;
    padding: 5px 0 5px var(--esp-2);
    border-top: 1px solid var(--linha);
    color: var(--ink-2);
    font-variant-numeric: tabular-nums;
  }
  .rv-tabela th:first-child, .rv-tabela td:first-child {
    text-align: left;
    padding-left: 0;
  }
  .rv-jogo {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: var(--esp-2);
    padding: 6px 0;
    border-top: 1px dashed var(--linha);
    font-size: var(--t-p);
    color: var(--ink-2);
  }
  .rv-jogo b { color: var(--ink); }
  .rv-jogo .rv-rotulo {
    font-size: var(--t-pp);
    font-weight: 800;
    color: var(--alerta);
  }
  .rv-jogo .rv-rotulo.favorito { color: var(--ink-3); }
"""

SECAO = r"""
<div class="aviso">
  <b>O modelo errou, ou só deu azar?</b>
  Chance não é certeza: 60% de vitória quer dizer que em 4 de cada 10 jogos
  assim o favorito <b>não</b> vence. Por isso cada número aqui é comparado com
  o que o próprio modelo esperava, <b>contando a variação natural</b>.
  <br><br>
  <span class="rv-veredito dentro">dentro do esperado</span> a rodada ficou na
  faixa normal de sorteio.
  <span class="rv-veredito fora">fora do esperado</span> passou de dois
  desvios: vale olhar, mas uma rodada assim em cada vinte é puro acaso.
  <span class="rv-veredito sistematico">erro sistemático</span> o mesmo desvio
  se repete em 30 jogos ou mais da liga: aí é o modelo, não o sorteio.
</div>
<div id="rv-lista"></div>
<div class="empty" id="rv-vazio" hidden>
  Ainda não há jogos conferidos. A revisão aparece depois da primeira rodada
  com previsão registrada.
</div>
"""

SCRIPT = r"""
const REVISAO = __REVISAO__;

function rvPct(v) { return Math.round(v * 100) + "%"; }
function rvData(iso) { const [a, m, d] = iso.split("-"); return d + "/" + m; }

function rvVeredito(v) {
  const classe = {
    "dentro do esperado": "dentro",
    "fora do esperado": "fora",
    "erro sistemático": "sistematico",
  }[v] || "";
  return `<span class="rv-veredito ${classe}">${v}</span>`;
}

function rvGols(g) {
  if (!g) return "";
  return `<div class="rv-linha">Gols por jogo: previsto
    <b>${g.por_jogo_esperado.toFixed(2)}</b>, saiu <b>${g.por_jogo_saiu.toFixed(2)}</b>
    ${rvVeredito(g.veredito)}</div>`;
}

function rvSurpresa(s) {
  if (!s) return "";
  const texto = s.real > s.esperada
    ? "os resultados surpreenderam mais do que o modelo esperava"
    : "os resultados surpreenderam menos do que o modelo esperava";
  return `<div class="rv-linha">Quem venceu: ${texto} ${rvVeredito(s.veredito)}</div>`;
}

function rvMercados(mercados) {
  if (!mercados.length) return "";
  const linhas = mercados.map(m => `<tr>
    <td>${m.mercado}</td>
    <td>${rvPct(m.previsto)}</td>
    <td>${rvPct(m.aconteceu)}</td>
    <td>${rvVeredito(m.veredito)}</td>
  </tr>`).join("");
  return `<table class="rv-tabela">
    <tr><th>mercado</th><th>previsto</th><th>aconteceu</th><th></th></tr>
    ${linhas}
  </table>`;
}

function rvJogo(j) {
  const esperado = j.gols_esperados !== null
    ? ` &middot; previstos ${j.gols_esperados.toFixed(1)} gols` : "";
  const chance = j.chance_do_resultado !== null
    ? `o resultado tinha ${rvPct(j.chance_do_resultado)}` : "";
  const rotulo = j.rotulo
    ? `<span class="rv-rotulo ${j.rotulo === "zebra" ? "" : "favorito"}">`
      + `${j.rotulo}</span>`
    : "";
  return `<div class="rv-jogo">
    <span>${rvData(j.data)} &middot; ${j.casa}
      <b>${j.gols_casa}&ndash;${j.gols_fora}</b>
      ${j.fora}${esperado}</span>
    <span>${chance} ${rotulo}</span>
  </div>`;
}

function rvRodada(r, i) {
  const nome = i === 0 ? "Última rodada" : "Rodada anterior";
  const datas = r.de === r.ate ? rvData(r.de) : `${rvData(r.de)} a ${rvData(r.ate)}`;
  return `<div class="rv-titulo">
      ${nome} &middot; ${datas} &middot; ${r.resumo.jogos} jogos</div>
    ${rvGols(r.resumo.gols)}
    ${rvSurpresa(r.resumo.surpresa_1x2)}
    ${rvMercados(r.resumo.mercados)}
    <div class="rv-titulo">Do mais surpreendente ao mais esperado</div>
    ${r.jogos.map(rvJogo).join("")}`;
}

function rvLiga(l) {
  const a = l.acumulado;
  const alerta = [a.gols, a.surpresa_1x2, ...a.mercados]
    .filter(x => x && x.veredito === "erro sistemático").length;
  const resumo = alerta
    ? rvVeredito("erro sistemático")
    : `<span class="rv-sub">${a.jogos} jogos conferidos</span>`;
  const soma = l.competicoes
    ? `<span class="rv-sub">soma de ${l.competicoes.length}
         ${l.competicoes.length === 1 ? "competição" : "competições"}</span>`
    : "";
  return `<details class="rv-liga" ${alerta ? "open" : ""}>
    <summary><span class="rv-nome">${l.liga}</span>${soma}${resumo}</summary>
    <div class="rv-corpo">
      <div class="rv-titulo">
        Tudo que já foi conferido nesta liga &middot; ${a.jogos} jogos</div>
      ${rvGols(a.gols)}
      ${rvSurpresa(a.surpresa_1x2)}
      ${rvMercados(a.mercados)}
      ${l.rodadas.map(rvRodada).join("")}
    </div>
  </details>`;
}

function renderRevisao() {
  document.getElementById("rv-lista").innerHTML = REVISAO.ligas.map(rvLiga).join("");
  document.getElementById("rv-vazio").hidden = REVISAO.ligas.length > 0;
}
renderRevisao();
"""

NOTA = r"""
  <h2>A aba Revisão</h2>
  <p>
    Cada número da revisão vem com a variação que o próprio modelo esperava.
    Gols seguem Poisson (o desvio é a raiz dos gols esperados); cada mercado
    é uma soma de chances, com a variação de uma soma de moedas viciadas; e o
    1X2 compara a surpresa de cada resultado com a surpresa que o modelo
    esperava ter. Passar de dois desvios numa rodada é sinal para olhar. Erro
    do modelo, só quando o desvio se repete em 30 jogos ou mais da mesma liga.
  </p>
"""
