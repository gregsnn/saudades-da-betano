// Aba Ja aconteceram: as duas ultimas rodadas de cada campeonato, quanto
// saiu de gol, contra a media da propria temporada. Mesma leitura do
// jogos.html (saida/painel_resultados.py).

import { useMemo, useState } from "preact/hooks";
import { html, pct, Carregando, useDados } from "./util.js";
import { Escolha } from "./filtros.js";

function data(iso) { const [, m, d] = iso.split("-"); return d + "/" + m; }

const OPCOES_DE_ORDEM = [
  ["recente", "Campeonato que jogou mais recentemente"],
  ["gols", "Rodada com mais gols primeiro"],
  ["fuga", "Rodada que mais fugiu da média primeiro"],
];

// A diferenca para a media da temporada. Menos de 0,2 gol nao merece cor:
// e a oscilacao normal de dez jogos.
function ContraAMedia({ diferenca }) {
  if (diferenca === null || diferenca === undefined) return null;
  if (Math.abs(diferenca) < 0.2) return html`<span class="contra igual">na média da temporada</span>`;
  const acima = diferenca > 0;
  return html`<span class=${"contra " + (acima ? "acima" : "abaixo")}>
    ${acima ? "+" : ""}${diferenca.toFixed(2)} ${acima ? "acima" : "abaixo"} da média</span>`;
}

function ContraATemporada({ valor, base }) {
  if (base === null || base === undefined) return null;
  const d = valor - base;
  if (Math.abs(d) < 0.05) return html`<span class="contra igual">igual à temporada</span>`;
  return html`<span class=${"contra " + (d > 0 ? "acima" : "abaixo")}>
    ${d > 0 ? "+" : ""}${Math.round(d * 100)} pontos</span>`;
}

function Numeros({ rodada, temporada }) {
  const r = rodada.resumo;
  const t = temporada || {};
  return html`<div class="numeros">
    <div class="numero">
      <b>${r.gols_por_jogo.toFixed(2)}</b>
      <span>gols por jogo · ${r.gols} no total</span>
      <${ContraAMedia} diferenca=${rodada.diferenca_de_gols} />
    </div>
    <div class="numero">
      <b>${pct(r.over_2_5)}</b>
      <span>dos jogos com 3 gols ou mais</span>
      <${ContraATemporada} valor=${r.over_2_5} base=${t.over_2_5} />
    </div>
    <div class="numero">
      <b>${pct(r.btts)}</b>
      <span>com os dois times marcando</span>
      <${ContraATemporada} valor=${r.btts} base=${t.btts} />
    </div>
    <div class="numero">
      <b>${pct(r.casa_venceu)}</b>
      <span>vitórias do mandante</span>
      <${ContraATemporada} valor=${r.casa_venceu} base=${t.casa_venceu} />
    </div>
  </div>`;
}

// O que dissemos antes do jogo, quando havia previsao, ao lado do placar:
// e onde da para ver o modelo errando com nome e placar.
function Placar({ j }) {
  return html`<div class="placar">
    <span class="placar-times">${j.casa} <i style="color:var(--dim);font-style:normal">x</i> ${j.fora}</span>
    <span class=${"placar-gols" + (j.total >= 4 ? " muitos-gols" : "")}>${j.gols_casa}–${j.gols_fora}</span>
    ${j.previmos
      ? html`<span class="placar-previmos">previmos ${j.previmos.gols_esperados.toFixed(1)}</span>`
      : null}
  </div>`;
}

function Rodada({ rodada, temporada, posicao }) {
  // Sem o numero da rodada, "Ultima" e "Anterior" e a unica ordenacao
  // honesta que sobra.
  const nome = rodada.numero_exato
    ? `Rodada ${rodada.numero}`
    : posicao === 0 ? "Última rodada (agrupada por data)" : "Rodada anterior (agrupada por data)";
  const datas = rodada.de === rodada.ate ? data(rodada.de) : `${data(rodada.de)} a ${data(rodada.ate)}`;
  return html`<div class="rodada">
    <div class="rodada-topo">
      <span class="rodada-nome">${nome}</span>
      <span class="rodada-datas">${datas} · ${rodada.resumo.jogos} jogos</span>
    </div>
    <${Numeros} rodada=${rodada} temporada=${temporada} />
    <div class="placares">${rodada.jogos.map(j => html`<${Placar} j=${j} />`)}</div>
  </div>`;
}

function Campeonato({ c }) {
  const t = c.temporada;
  return html`<details class="campeonato" open>
    <summary>
      <span class="campeonato-nome">${c.liga}</span>
      ${t ? html`<span class="campeonato-media">na temporada:${" "}
        <b>${t.gols_por_jogo.toFixed(2)}</b> gols por jogo ·${" "}
        3 gols ou mais em <b>${pct(t.over_2_5)}</b> ·${" "}
        os dois marcam em <b>${pct(t.btts)}</b> · ${t.jogos} jogos</span>` : null}
    </summary>
    ${c.rodadas.map((r, i) => html`<${Rodada} rodada=${r} temporada=${t} posicao=${i} />`)}
  </details>`;
}

export function TelaResultados() {
  const { dados, erro } = useDados("resultados");
  const [busca, setBusca] = useState("");
  const [ordem, setOrdem] = useState("recente");

  const lista = useMemo(() => {
    if (!dados) return [];
    const termo = busca.trim().toLowerCase();
    const filtrados = dados.campeonatos.filter(c => !termo
      || c.liga.toLowerCase().includes(termo)
      || c.rodadas.some(r => r.jogos.some(j => (j.casa + " " + j.fora).toLowerCase().includes(termo))));
    const primeira = c => c.rodadas[0] || { resumo: {}, diferenca_de_gols: 0 };
    const chave = {
      recente: c => c.ultimo_jogo,
      gols: c => -(primeira(c).resumo.gols_por_jogo || 0),
      fuga: c => -Math.abs(primeira(c).diferenca_de_gols || 0),
    }[ordem];
    const ordenados = [...filtrados].sort((a, b) => (chave(a) > chave(b) ? 1 : -1));
    return ordem === "recente" ? ordenados.reverse() : ordenados;
  }, [dados, busca, ordem]);

  if (!dados) return html`<${Carregando} erro=${erro} />`;

  return html`<section>
    <div class="aviso">
      <b>Isto é contexto.</b> Cada campeonato aqui mostra as <b>duas últimas
      rodadas</b> e quanto saiu de gol nelas, ao lado da média da própria
      temporada. A comparação é sempre do campeonato com ele mesmo: a
      Bundesliga sempre teve mais gol que a Serie A, e saber disso não ajuda
      em nada. O que ajuda é saber que a Serie A saiu 3,9 gols por jogo numa
      rodada em que a média dela é 2,5.
      <br /><br />
      Dez jogos não viram tendência: eles mostram o que aconteceu. Se uma
      rodada saiu muito acima da média, o mais provável é que a seguinte volte
      para perto dela, não que o campeonato tenha mudado.
    </div>
    <div class="controls">
      <div class="barra-filtros">
        <input class="busca" type="search" placeholder="Buscar campeonato ou time..."
          value=${busca} onInput=${e => setBusca(e.currentTarget.value)} />
        <${Escolha} valor=${ordem} opcoes=${OPCOES_DE_ORDEM} aoTrocar=${setOrdem} />
      </div>
    </div>
    ${lista.length
      ? lista.map(c => html`<${Campeonato} key=${c.liga} c=${c} />`)
      : html`<div class="empty">Nenhum campeonato encontrado.</div>`}
  </section>`;
}
