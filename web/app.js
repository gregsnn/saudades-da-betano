// A casca da tela nova: o cabecalho, as abas e qual aba esta aberta.
//
// Cada aba e um modulo proprio (jogos.js...) que busca so os dados dela em
// /api/<aba>. O painel de sempre continua em /legado enquanto os dois
// convivem.

import { render } from "preact";
import { useEffect, useState } from "preact/hooks";
import { html, useDados } from "./util.js";
import { TelaJogos } from "./jogos.js";
import { TelaDestaques } from "./destaques.js";
import { TelaRevisao } from "./revisao.js";
import { TelaResultados } from "./resultados.js";
import { TelaDesempenho } from "./desempenho.js";
import { TelaAoVivo, useAoVivo, temJogoRolando } from "./aovivo.js";

const ABAS = [
  { id: "jogos", nome: "Jogos", tela: TelaJogos },
  { id: "destaques", nome: "Destaques", tela: TelaDestaques },
  { id: "ao-vivo", nome: "Ao vivo", tela: TelaAoVivo },
  { id: "resultados", nome: "Já aconteceram", tela: TelaResultados },
  { id: "revisao", nome: "Revisão", tela: TelaRevisao },
  { id: "desempenho", nome: "Desempenho", tela: TelaDesempenho },
];

// A aba aberta fica no endereco (#revisao): recarregar a pagina ou mandar
// o link abre na mesma aba.
function abaDoEndereco() {
  const id = location.hash.slice(1);
  return ABAS.some(a => a.id === id) ? id : "jogos";
}

function Subtitulo() {
  const { dados: meta } = useDados("meta");
  if (!meta) return html`<div class="sub"> </div>`;
  const quando = new Date(meta.atualizado_em).toLocaleString("pt-BR", {
    day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit",
  });
  const fora = meta.ignorados
    ? ` ${meta.ignorados} ${meta.ignorados === 1 ? "jogo ficou" : "jogos ficaram"} de fora`
      + " por falta de histórico do campeonato."
    : "";
  return html`<div class="sub">
    ${meta.jogos} jogos nos próximos dias, em ${meta.ligas} campeonatos.
    Atualizado em ${quando}.${fora}
  </div>`;
}

function App() {
  const [atual, setAtual] = useState(abaDoEndereco);
  useEffect(() => {
    const aoMudar = () => setAtual(abaDoEndereco());
    addEventListener("hashchange", aoMudar);
    return () => removeEventListener("hashchange", aoMudar);
  }, []);
  const aba = ABAS.find(a => a.id === atual);
  const Tela = aba.tela;
  // O ao vivo e lido aqui, e nao na aba: o ponto vermelho na aba avisa que
  // tem jogo rolando mesmo com outra aba aberta.
  const aoVivo = useAoVivo();
  const rolando = temJogoRolando(aoVivo);

  return html`
    <header>
      <h1>Chance de gol nos próximos jogos<span class="ponto">.</span></h1>
      <${Subtitulo} />
      <nav class="nav">
        ${ABAS.map(a => html`<button class=${a.id === atual ? "atual" : ""}
          onClick=${() => { location.hash = a.id; }}>${a.nome}${a.id === "ao-vivo" && rolando
            ? html`<span class="vivo-ponto"></span>` : null}</button>`)}
      </nav>
    </header>
    <${Tela} aoVivo=${aoVivo} />
    <footer class="rodape-novo">
      Tela nova do painel. O painel de antes continua em <a href="/legado">/legado</a>.
    </footer>`;
}

render(html`<${App} />`, document.getElementById("app"));
