// Aba Desempenho: quanto o modelo acerta, medido contra o que aconteceu.
// Mesmas tabelas do jogos.html (saida/painel_html.py, _tabela_*), menos as
// de lucro das entradas - apostar nao e o uso do projeto. O acerto dos
// destaques esta na aba Destaques.

import { html, pct, Carregando, useDados } from "./util.js";

function sinal(v) { return (v > 0 ? "+" : "") + (v * 100).toFixed(1).replace(".", ",") + "%"; }

function Tabela({ cabecalho, linhas }) {
  return html`<div class="tabela-rolavel"><table>
    <tr>${cabecalho.map(c => html`<th>${c}</th>`)}</tr>
    ${linhas.map(l => html`<tr>${l.map(c => html`<td>${c}</td>`)}</tr>`)}
  </table></div>`;
}

function Acerto({ metricas }) {
  if (!metricas || !metricas.length) {
    return html`<h2>O quanto estas contas acertam</h2><p>Nenhum jogo previsto
      terminou ainda. Assim que a primeira rodada passar, esta tabela começa a
      comparar o que foi previsto com o que aconteceu.</p>`;
  }
  return html`
    <h2>O quanto estas contas acertam</h2>
    <p>As duas primeiras colunas medem o tamanho do erro — quanto menor, melhor
      — e a segunda castiga com força quem crava um número alto e erra. A
      coluna que importa é a última: ela compara estas contas com o chute
      preguiçoso de sempre responder a taxa histórica do mercado (a de todos os
      jogos encerrados que o painel conhece). <b>0% quer dizer que o modelo não
      acrescenta nada</b>; negativo quer dizer que atrapalha.</p>
    <${Tabela}
      cabecalho=${["O que foi previsto", "Jogos", "Erro médio", "Erro com castigo", "Ganho sobre o chute"]}
      linhas=${metricas.map(m => [m.mercado, m.jogos, m.brier.toFixed(3), m.log_loss.toFixed(3), sinal(m.ganho)])} />`;
}

function Calibracao({ calibracao }) {
  if (!calibracao || !calibracao.length) {
    return html`<h2>Quando o modelo diz 70%, acontece 70% das vezes?</h2><p>Ainda
      não há jogo previsto que tenha terminado.</p>`;
  }
  return html`
    <h2>Quando o modelo diz 70%, acontece 70% das vezes?</h2>
    <p>Cada linha junta os jogos em que a previsão de <b>saírem 3 gols ou
      mais</b> caiu naquela faixa. Se as duas últimas colunas forem parecidas,
      o número é confiável; se forem distantes, ele está torto para mais ou
      para menos.</p>
    <${Tabela} cabecalho=${["Faixa de chance", "Jogos", "Previsto", "Aconteceu"]}
      linhas=${calibracao.map(c => [c.faixa, c.jogos, pct(c.previsto), pct(c.observado)])} />`;
}

function TodosOsMercados({ acerto }) {
  if (!acerto) return null;
  if (!acerto.conferidos) {
    return html`<h2>Todos os mercados, em todas as faixas</h2>
      <p>Cada mercado de cada previsão fica guardado, com qualquer chance, e é
      conferido depois do jogo. ${acerto.pendentes} esperando o apito final.</p>`;
  }
  const cabecalho = ["", "conferidos", "previsto", "aconteceu", ""];
  const linha = (rotulo, m) => [rotulo, m.jogos, pct(m.previsto), pct(m.aconteceu), m.veredito];
  return html`
    <h2>Todos os mercados, em todas as faixas</h2>
    <p>Cada mercado de cada previsão, com qualquer chance, conferido depois do
      jogo. ${acerto.conferidos} conferidos, ${acerto.pendentes} esperando.
      "Dentro do esperado" é a diferença que o sorteio explica (menos de dois
      desvios); com menos de 30 conferidos, nenhum veredito.</p>
    <h3>Por faixa de chance</h3>
    <${Tabela} cabecalho=${cabecalho} linhas=${acerto.faixas.map(f => linha(f.faixa, f))} />
    <h3>Por mercado</h3>
    <${Tabela} cabecalho=${cabecalho}
      linhas=${acerto.mercados.map(m => linha(m.rotulo || m.chave, m))} />`;
}

function Recalibracao({ r }) {
  if (!r || !r.medicao || !r.medicao.length) return null;
  const ajuste = r.ajuste || {};
  const numero = (v, f) => (v === null || v === undefined ? "–" : f(v));
  return html`
    <h2>Calibração, remedida sozinha</h2>
    <p>Quando o modelo diz 70%, acontece 70%? A inclinação responde: 1,00 é
      calibrado, abaixo disso o modelo está confiante demais, acima, tímido
      demais. Com 500 previsões conferidas ou mais e evidência forte, o ajuste
      do mercado é feito sozinho (o 1X2 só é avisado, nunca ajustado).</p>
    <p>${r.novo
      ? html`<b>Ajuste novo hoje</b> em ${r.novo.mercados.join(", ")}: vale a partir da próxima atualização.`
      : ajuste.quando ? `Último ajuste automático em ${ajuste.quando}.`
      : "Nenhum ajuste automático até agora: os valores são os do backtest."}</p>
    <${Tabela} cabecalho=${["mercado", "jogos", "previsto", "aconteceu", "inclinação", ""]}
      linhas=${r.medicao.map(m => [m.mercado, m.jogos, numero(m.previsto, pct),
        numero(m.aconteceu, pct), numero(m.inclinacao, v => v.toFixed(2)), m.veredito])} />`;
}

// Como a conta e feita: o texto do rodape do jogos.html (NOTA).
function DeOndeVem() {
  return html`
    <h2>De onde vêm esses números</h2>
    <p>A conta parte do que os dois times já fizeram: quantos gols o mandante
      costuma marcar jogando em casa, quantos o visitante costuma levar jogando
      fora, e assim por diante. Cruzando as duas coisas sai quantos gols cada
      lado deve fazer neste jogo. A partir daí, dá para calcular a chance de
      cada placar possível — e de tudo o mais: o total de gols, os dois times
      marcarem, quem ganha, o primeiro tempo.</p>
    <p>Jogos antigos contam, mas contam menos: um jogo de um ano atrás vale
      metade de um de hoje. E time com pouco histórico tem os números puxados
      para a média do campeonato, porque com quatro ou cinco jogos a diferença
      entre um time e outro ainda é quase sorteio. É isso que a etiqueta de
      confiança em cada jogo está dizendo.</p>
    <p>Seleções são diferentes: elas quase não se cruzam entre confederações,
      então a força delas vem do ranking Elo (eloratings.net), não dos gols.</p>
    <h2>E o árbitro?</h2>
    <p>Nos <b>gols</b>, ele não entra: descontada a liga, a variação de gols
      entre árbitros é <b>menor</b> que a de um sorteio aleatório.</p>
    <p>Nos <b>cartões</b>, entra. Quando a fonte já publicou quem apita, os
      cartões esperados são corrigidos pelo histórico do árbitro, encolhido como
      se ele tivesse mais 40 jogos na média. Medido em 5.813 jogos: melhora
      pequena (+0,5% nas linhas de cartões), mas acima do que o sorteio
      explica.</p>
    <p>Tudo aqui descreve o que já aconteceu em campo. Não entra escalação,
      lesão, suspensão, importância do jogo nem troca de técnico.</p>`;
}

export function TelaDesempenho() {
  const { dados, erro } = useDados("desempenho");
  if (!dados) return html`<${Carregando} erro=${erro} />`;
  return html`<section>
    <div class="aviso">
      <b>O modelo pode ser bom e o painel, ruim — ou o contrário.</b> Aqui é
      onde as duas coisas são medidas separadamente, contra o que de fato
      aconteceu. Nenhum número aqui é opinião: cada linha é conferida sozinha,
      a cada rodada, contra o placar real.
    </div>
    <div class="painel-desempenho">
      <${Acerto} metricas=${dados.metricas} />
      <${Calibracao} calibracao=${dados.calibracao} />
      <${TodosOsMercados} acerto=${dados.mercados} />
      <${Recalibracao} r=${dados.recalibracao} />
      <${DeOndeVem} />
    </div>
  </section>`;
}
