"""
A aba das rodadas que ja aconteceram.

O painel dos proximos jogos diz qual a chance. Esta aba diz de onde essa
chance vem: quanto de gol tem saido em cada campeonato nas duas ultimas
rodadas, e como isso se compara com a media da temporada.

E o contexto que falta na hora de montar um bilhete. Um "mais de 2,5 gols"
num campeonato que vem saindo 3,3 por rodada nao e a mesma aposta que num
que vem saindo 2,2 - e sem ver as duas coisas lado a lado, as duas parecem
iguais.

Como nas outras abas, o CSS e o JS moram em strings cruas. Barra invertida
dentro de string normal ja produziu bug de caractere invisivel neste projeto
mais de uma vez - um bullet que virou quadradinho na tela.
"""

# O CSS desta aba mora junto com o da aba de entradas, em painel_entradas,
# porque as duas sao injetadas no mesmo bloco de estilo e compartilham os
# mesmos tokens. Manter aqui uma copia so criaria dois lugares para mexer.
CSS = ""


SECAO = r"""
<div class="aviso">
  <b>Isto é contexto, não é aposta.</b>
  Cada campeonato aqui mostra as <b>duas últimas rodadas</b> e quanto saiu de
  gol nelas, ao lado da média da própria temporada. A comparação é sempre do
  campeonato com ele mesmo: a Bundesliga sempre teve mais gol que a Serie A,
  e saber disso não ajuda em nada. O que ajuda é saber que a Serie A saiu
  3,9 gols por jogo numa rodada em que a média dela é 2,5.
  <br><br>
  Um aviso sobre o tamanho da amostra: uma rodada tem por volta de dez jogos.
  Dez jogos não viram tendência &mdash; eles mostram o que aconteceu, e é só
  isso que esta aba promete. Se uma rodada saiu muito acima da média, o mais
  provável é que a seguinte volte para perto dela, não que o campeonato tenha
  mudado.
</div>

<div class="controls">
  <div class="barra-filtros">
  <input class="busca" id="r-busca" type="search"
         placeholder="Buscar campeonato ou time...">
  <select id="r-ordem">
    <option value="recente">Campeonato que jogou mais recentemente</option>
    <option value="gols">Rodada com mais gols primeiro</option>
    <option value="fuga">Rodada que mais fugiu da média primeiro</option>
  </select>
  </div>
</div>

<div id="r-lista"></div>
<div class="empty" id="r-vazio" hidden>Nenhum campeonato encontrado.</div>
"""

SCRIPT = r"""
const RESULTADOS = __RESULTADOS__;

function rPct(v) { return Math.round(v * 100) + "%"; }

function rData(iso) {
  const [a, m, d] = iso.split("-");
  return d + "/" + m;
}

// A diferenca para a media da temporada, com direcao. Menos de 0,2 gol nao
// merece cor: e a oscilacao normal de dez jogos.
function contraAMedia(diferenca) {
  if (diferenca === null || diferenca === undefined) return "";
  if (Math.abs(diferenca) < 0.2) {
    return `<span class="contra igual">na média da temporada</span>`;
  }
  const classe = diferenca > 0 ? "acima" : "abaixo";
  const palavra = diferenca > 0 ? "acima" : "abaixo";
  return `<span class="contra ${classe}">`
    + `${diferenca > 0 ? "+" : ""}${diferenca.toFixed(2)} ${palavra} da média</span>`;
}

function blocoNumeros(rodada, temporada) {
  const r = rodada.resumo;
  const cmp = (valor, base) => {
    if (base === null || base === undefined) return "";
    const d = valor - base;
    if (Math.abs(d) < 0.05) return `<span class="contra igual">igual à temporada</span>`;
    const classe = d > 0 ? "acima" : "abaixo";
    return `<span class="contra ${classe}">`
      + `${d > 0 ? "+" : ""}${Math.round(d * 100)} pontos</span>`;
  };
  return `<div class="numeros">
    <div class="numero">
      <b>${r.gols_por_jogo.toFixed(2)}</b>
      <span>gols por jogo &middot; ${r.gols} no total</span>
      ${contraAMedia(rodada.diferenca_de_gols)}
    </div>
    <div class="numero">
      <b>${rPct(r.over_2_5)}</b>
      <span>dos jogos com 3 gols ou mais</span>
      ${cmp(r.over_2_5, temporada && temporada.over_2_5)}
    </div>
    <div class="numero">
      <b>${rPct(r.btts)}</b>
      <span>com os dois times marcando</span>
      ${cmp(r.btts, temporada && temporada.btts)}
    </div>
    <div class="numero">
      <b>${rPct(r.casa_venceu)}</b>
      <span>vitórias do mandante</span>
      ${cmp(r.casa_venceu, temporada && temporada.casa_venceu)}
    </div>
  </div>`;
}

function linhaPlacar(j) {
  // O que dissemos antes do jogo, quando havia previsao. Aparece ao lado do
  // placar de proposito: e onde da para conferir o modelo.
  const previmos = j.previmos
    ? `<span class="placar-previmos">previmos ${j.previmos.gols_esperados.toFixed(1)}</span>`
    : "";
  const destaque = j.total >= 4 ? " muitos-gols" : "";
  return `<div class="placar">
    <span class="placar-times">${j.casa} <i style="color:var(--dim);font-style:normal">x</i> ${j.fora}</span>
    <span class="placar-gols${destaque}">${j.gols_casa}&ndash;${j.gols_fora}</span>
    ${previmos}
  </div>`;
}

function blocoRodada(rodada, temporada, posicao) {
  // Sem o numero da rodada, "Última" e "Anterior" e a unica ordenacao
  // honesta que sobra - e repetir "Última" nas duas seria mentira.
  const semNumero = posicao === 0
    ? "Última rodada (agrupada por data)"
    : "Rodada anterior (agrupada por data)";
  const nome = rodada.numero_exato ? `Rodada ${rodada.numero}` : semNumero;
  const datas = rodada.de === rodada.ate
    ? rData(rodada.de)
    : `${rData(rodada.de)} a ${rData(rodada.ate)}`;
  return `<div class="rodada">
    <div class="rodada-topo">
      <span class="rodada-nome">${nome}</span>
      <span class="rodada-datas">${datas} &middot; ${rodada.resumo.jogos} jogos</span>
    </div>
    ${blocoNumeros(rodada, temporada)}
    <div class="placares">${rodada.jogos.map(linhaPlacar).join("")}</div>
  </div>`;
}

function blocoCampeonato(c) {
  const t = c.temporada;
  const media = t
    ? `<span class="campeonato-media">na temporada:
         <b>${t.gols_por_jogo.toFixed(2)}</b> gols por jogo &middot;
         3 gols ou mais em <b>${rPct(t.over_2_5)}</b> &middot;
         os dois marcam em <b>${rPct(t.btts)}</b> &middot;
         ${t.jogos} jogos</span>`
    : "";
  return `<details class="campeonato" open>
    <summary>
      <span class="campeonato-nome">${c.liga}</span>
      ${media}
    </summary>
    ${c.rodadas.map((r, i) => blocoRodada(r, t, i)).join("")}
  </details>`;
}

function renderResultados() {
  const termo = (document.getElementById("r-busca").value || "")
    .trim().toLowerCase();
  const ordem = document.getElementById("r-ordem").value;

  let lista = RESULTADOS.campeonatos.filter(c => {
    if (!termo) return true;
    if (c.liga.toLowerCase().includes(termo)) return true;
    return c.rodadas.some(r => r.jogos.some(
      j => (j.casa + " " + j.fora).toLowerCase().includes(termo)
    ));
  });

  const primeiraRodada = c => c.rodadas[0] || { resumo: {}, diferenca_de_gols: 0 };
  const chaves = {
    recente: c => c.ultimo_jogo,
    gols: c => -(primeiraRodada(c).resumo.gols_por_jogo || 0),
    fuga: c => -Math.abs(primeiraRodada(c).diferenca_de_gols || 0),
  };
  lista = [...lista].sort((a, b) =>
    chaves[ordem](a) > chaves[ordem](b) ? 1 : -1);
  if (ordem === "recente") lista.reverse();

  document.getElementById("r-lista").innerHTML =
    lista.map(blocoCampeonato).join("");
  document.getElementById("r-vazio").hidden = lista.length > 0;
}

document.getElementById("r-busca")
  .addEventListener("input", renderResultados);
document.getElementById("r-ordem")
  .addEventListener("change", renderResultados);
renderResultados();
"""

NOTA = r"""
  <h2>Por que só duas rodadas</h2>
  <p>
    Porque a terceira já é outro momento do campeonato. Entre uma rodada e
    outra mudam lesão, suspensão, técnico e calendário &mdash; e uma média de
    dez rodadas atrás descreve um campeonato que não existe mais. Duas
    rodadas mostram o que está acontecendo agora; mais que isso vira
    história.
  </p>
  <p>
    O número da rodada vem da própria fonte nos campeonatos que a publicam.
    Nas catorze divisões que só a segunda fonte cobre não existe esse número,
    e ali a rodada é <b>inferida pela data</b>: jogos próximos no calendário,
    até completar uma rodada inteira de times. Quando é assim, a tela avisa.
  </p>
  <p>
    Onde aparece <b>previmos</b> ao lado do placar, aquele jogo tinha
    previsão nossa antes de acontecer. É a única parte deste painel em que dá
    para ver o modelo errando com nome e placar &mdash; e é de propósito que
    ela fique ao lado do resultado, e não escondida numa tabela de acerto.
  </p>
"""
