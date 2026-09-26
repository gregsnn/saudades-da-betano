// Aba Destaques: o que cada jogo tem de mais provavel, agrupado por jogo.
//
// Era a aba Entradas (saida/painel_entradas.py), da epoca das apostas.
// Sai tudo que era preco - odd minima, "casa paga", lucro -, porque apostar
// nao e o uso do projeto desde 25/09/2026. Fica o que e leitura de jogo: a
// chance, o normal do campeonato, quanto este jogo foge dele, e a faixa de
// incerteza. E entra no topo o que so da para saber depois: quanto os
// destaques ja conferidos bateram, faixa por faixa.

import { useMemo, useState } from "preact/hooks";
import { html, pct, quando, Carregando, useDados } from "./util.js";
import {
  passaNoDia, opcoesDeDia, opcoesDeLiga, casaComBusca, ChipsDia, Busca, Escolha,
} from "./filtros.js";

// O rotulo concorda com a palavra: "historico forte", nao "historico alta".
const FORCA = { alta: "forte", media: "médio", baixa: "fraco" };

// A ordem das familias na tela, a mesma do filtro.
const FAMILIAS = [
  "Resultado Final", "Chance Dupla", "Total de Gols", "Quem marca",
  "Total de Gols - 1º Tempo", "Total de Gols - 2º Tempo", "Combinadas",
];

const OPCOES_DE_DESVIO = [
  ["0.08", "Só o que é bem mais provável aqui (8+ pontos)"],
  ["0.15", "Muito mais provável aqui (15+ pontos)"],
  ["0.04", "Um pouco mais provável (4+ pontos)"],
  ["0", "Tudo que não é abaixo do normal"],
  ["-1", "Tudo, inclusive o que é menos provável aqui"],
];
const OPCOES_DE_ORDEM = [
  ["data", "Ordenar por horário do jogo"],
  ["destaque", "Jogos mais fora do normal primeiro"],
  ["quantidade", "Jogos com mais destaques primeiro"],
];
const OPCOES_DE_FAMILIA = [
  ["todas", "Todos os tipos de mercado"],
  ...FAMILIAS.map(f => [f, f === "Quem marca" ? "Quem marca e quem não leva gol"
    : f === "Combinadas" ? "Duas coisas ao mesmo tempo" : f]),
];
const OPCOES_DE_MINIMO = [
  ["0.70", "O que tem 70% de chance ou mais"],
  ["0.80", "Só o que tem 80% ou mais"],
  ["0.90", "Só o que tem 90% ou mais"],
];
const OPCOES_DE_CONFIANCA = [
  ["todas", "Com ou sem histórico suficiente"],
  ["alta", "Só jogos com bastante histórico"],
  ["nao-baixa", "Esconder os de histórico fraco"],
];

// Quanto os destaques ja conferidos bateram, por faixa de chance: e a
// resposta honesta para "da para confiar num 85%?".
function AcertoPorFaixa({ acerto }) {
  const faixas = (acerto && acerto.faixas) || [];
  if (!faixas.length) {
    return html`<div class="aviso">Nenhum destaque foi conferido ainda: a
      conta de quanto eles bateram começa depois da primeira rodada.</div>`;
  }
  return html`<div class="aviso">
    <b>Quanto os destaques já conferidos bateram.</b> Se o modelo está bem
    calibrado, cada faixa bate perto do que prometeu — nem muito acima, nem
    muito abaixo.
    <div class="numeros">
      ${faixas.map(f => {
        const diferenca = Math.round((f.bateu - f.previsto) * 100);
        const classe = Math.abs(diferenca) < 3 ? "igual" : diferenca > 0 ? "acima" : "abaixo";
        return html`<div class="numero">
          <span>${f.faixa} · ${f.entradas} conferidos</span>
          <b>${pct(f.bateu)}</b>
          <span class=${"contra " + classe}>prometido ${pct(f.previsto)}</span>
        </div>`;
      })}
    </div>
    Com poucos conferidos numa faixa, a diferença ainda é mais sorte que sinal.
  </div>`;
}

// Tudo que nao e a chance, numa frase: o normal do campeonato, quanto este
// jogo foge dele e a faixa de incerteza.
function LinhaSecundaria({ e }) {
  const pontos = Math.round((e.delta || 0) * 100);
  const partes = [];
  if (e.base !== null && e.base !== undefined) partes.push(`normal do campeonato ${pct(e.base)}`);
  if (Math.abs(pontos) >= 3) {
    partes.push(html`<span class=${pontos > 0 ? "up" : "down"}>
      ${pontos > 0 ? "+" : ""}${pontos} pontos</span>`);
  }
  if (e.lo !== null && e.lo !== undefined) {
    partes.push(`faixa ${Math.round(e.lo * 100)}–${Math.round(e.hi * 100)}%`);
  }
  return html`<span class="linha-secundaria">
    ${partes.map((p, i) => html`${i ? " · " : ""}${p}`)}
  </span>`;
}

function Grupos({ lista }) {
  const porFamilia = new Map();
  lista.forEach(e => {
    if (!porFamilia.has(e.familia)) porFamilia.set(e.familia, []);
    porFamilia.get(e.familia).push(e);
  });
  const nomes = [...porFamilia.keys()].sort((a, b) => FAMILIAS.indexOf(a) - FAMILIAS.indexOf(b));
  return nomes.map(nome => html`<div class="familia-grupo">
    <div class="familia-titulo">${nome}</div>
    ${porFamilia.get(nome).map(e => html`<div class="linha-mercado">
      <div class="linha-texto">
        <span class="linha-nome">${e.mercado}</span>
        <${LinhaSecundaria} e=${e} />
      </div>
      <div class=${"linha-chance " + (e.prob >= 0.85 ? "p-alta" : "p-media")}>${pct(e.prob)}</div>
    </div>`)}
  </div>`);
}

function Bloco({ j, lista }) {
  const melhor = lista.reduce((a, b) => (Math.abs(b.delta || 0) > Math.abs(a.delta || 0) ? b : a));
  const pontos = Math.round((melhor.delta || 0) * 100);
  return html`<details class="bloco" open>
    <summary>
      <div class="bloco-topo">
        <span class="bloco-quando">${quando(j.utc_date)}</span>
        <span class="bloco-liga">${j.league_nome}</span>
        <span class="bloco-jogo">${j.home_short} x ${j.away_short}</span>
        <span class="bloco-xg"><b>${j.expected_total.toFixed(2)}</b> gols esperados</span>
        <span class="bloco-resumo">
          <b>${lista.length}</b> ${lista.length === 1 ? "destaque" : "destaques"} ·${" "}
          ${Math.abs(pontos) >= 3
            ? html`mais fora do normal: <span class="destaque">${melhor.mercado}${" "}
                (${pontos > 0 ? "+" : ""}${pontos} pontos)</span>`
            : html`<span>nada foge do normal do campeonato</span>`}
          ${" "}· <span class=${"pill " + j.confidence}>histórico ${FORCA[j.confidence]}</span>
        </span>
      </div>
    </summary>
    <div class="mercados"><${Grupos} lista=${lista} /></div>
  </details>`;
}

export function TelaDestaques() {
  const { dados: jogos, erro: erroJogos } = useDados("jogos");
  const { dados, erro } = useDados("destaques");
  const [dia, setDia] = useState(null);
  const [liga, setLiga] = useState("todas");
  const [busca, setBusca] = useState("");
  const [desvio, setDesvio] = useState("0.08");
  const [ordem, setOrdem] = useState("data");
  const [familia, setFamilia] = useState("todas");
  const [minimo, setMinimo] = useState("0.70");
  const [confianca, setConfianca] = useState("todas");

  // Cada destaque traz so o id do jogo; horario, campeonato e confianca
  // vem do jogo, sem repetir os mesmos campos em milhares de linhas.
  const porId = useMemo(
    () => Object.fromEntries((jogos || []).map(j => [j.fixture_id, j])), [jogos]
  );
  const dias = useMemo(() => (jogos ? opcoesDeDia(jogos) : []), [jogos]);
  const ligas = useMemo(() => (jogos ? opcoesDeLiga(jogos) : []), [jogos]);
  const diaAtivo = dia || (dias[0] && dias[0][0]);

  const blocos = useMemo(() => {
    if (!jogos || !dados) return [];
    const corte = parseFloat(desvio);
    const chanceMinima = parseFloat(minimo);
    const lista = dados.destaques.filter(e => {
      const j = porId[e.fixture_id];
      if (!j) return false;
      // Desvio negativo e "menos provavel aqui do que num jogo qualquer do
      // campeonato": no historico, esses entregaram 2,5 pontos abaixo do
      // que prometiam. Por isso a lista abre so com o que e mais provavel.
      if (corte >= 0 && (e.delta || 0) < corte) return false;
      return e.prob >= chanceMinima
        && passaNoDia(j, diaAtivo)
        && (liga === "todas" || j.league_code === liga)
        && (familia === "todas" || e.familia === familia)
        && (confianca === "todas"
          || (confianca === "alta" && j.confidence === "alta")
          || (confianca === "nao-baixa" && j.confidence !== "baixa"))
        && casaComBusca(j, busca);
    });
    const porJogo = new Map();
    lista.forEach(e => {
      if (!porJogo.has(e.fixture_id)) porJogo.set(e.fixture_id, []);
      porJogo.get(e.fixture_id).push(e);
    });
    porJogo.forEach(l => l.sort((a, b) => b.prob - a.prob));
    const maiorDesvio = l => Math.max(...l.map(e => Math.abs(e.delta || 0)));
    const chave = {
      data: l => porId[l[0].fixture_id].utc_date,
      destaque: l => -maiorDesvio(l),
      quantidade: l => -l.length,
    }[ordem];
    return [...porJogo.values()].sort((a, b) => (chave(a) > chave(b) ? 1 : chave(a) < chave(b) ? -1 : 0));
  }, [jogos, dados, porId, desvio, minimo, diaAtivo, liga, familia, confianca, busca, ordem]);

  if (!jogos || !dados) return html`<${Carregando} erro=${erroJogos || erro} />`;
  const semDestaque = jogos.filter(j => passaNoDia(j, diaAtivo)).length - blocos.length;

  return html`<section>
    <${AcertoPorFaixa} acerto=${dados.acerto} />
    <div class="controls">
      <${ChipsDia} opcoes=${dias} atual=${diaAtivo} aoTrocar=${setDia} />
      <div class="barra-filtros">
        <${Busca} valor=${busca} aoTrocar=${setBusca} />
        <${Escolha} valor=${liga} opcoes=${ligas} aoTrocar=${setLiga} />
        <${Escolha} valor=${desvio} opcoes=${OPCOES_DE_DESVIO} aoTrocar=${setDesvio} />
        <${Escolha} valor=${ordem} opcoes=${OPCOES_DE_ORDEM} aoTrocar=${setOrdem} />
        <details class="mais-filtros">
          <summary>Mais filtros</summary>
          <div class="selects">
            <${Escolha} valor=${familia} opcoes=${OPCOES_DE_FAMILIA} aoTrocar=${setFamilia} />
            <${Escolha} valor=${minimo} opcoes=${OPCOES_DE_MINIMO} aoTrocar=${setMinimo} />
            <${Escolha} valor=${confianca} opcoes=${OPCOES_DE_CONFIANCA} aoTrocar=${setConfianca} />
          </div>
        </details>
      </div>
    </div>
    ${blocos.length
      ? html`<div class="wrap">${blocos.map(l => html`<${Bloco} key=${l[0].fixture_id}
          j=${porId[l[0].fixture_id]} lista=${l} />`)}</div>`
      : html`<div class="empty">Nada encontrado com esses filtros. Tente baixar a
          chance mínima ou aceitar desvios menores.</div>`}
    ${semDestaque > 0 ? html`<div class="sem-entrada">Outros ${semDestaque}${" "}
      ${semDestaque === 1 ? "jogo não tem" : "jogos não têm"} nada que passe desses filtros.</div>` : null}
  </section>`;
}
