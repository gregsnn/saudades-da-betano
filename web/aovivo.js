// Aba Ao vivo: a chance andando junto com o placar, do que o monitor
// (acompanhar.py) escreve. O servidor entrega em /api/ao-vivo; a tela
// pergunta a cada 30 segundos. Mesma leitura do jogos.html
// (saida/painel_ao_vivo.py).

import { useEffect, useState } from "preact/hooks";
import { html, pct } from "./util.js";

const RODANDO = ["1t", "intervalo", "2t"];
const A_CADA = 30000;

export function temJogoRolando(dados) {
  return !!(dados && dados.jogos && dados.jogos.some(j => RODANDO.includes(j.fase)));
}

// O estado do ao vivo, relido a cada 30 s. Mora na casca (app.js), e nao
// na aba, para o ponto vermelho na aba aparecer mesmo com outra aba aberta.
// undefined: ainda nao leu; null: nenhum monitor rodando hoje.
export function useAoVivo() {
  const [dados, setDados] = useState(undefined);
  useEffect(() => {
    let vivo = true;
    const ler = () => fetch("/api/ao-vivo", { cache: "no-store" })
      .then(r => (r.ok ? r.json() : Promise.reject(r.status)))
      .then(d => vivo && setDados(d && d.atualizado_em ? d : null))
      // 503 e o arquivo pego no meio da escrita: fica com o que tinha.
      .catch(status => vivo && status !== 503 && setDados(null));
    ler();
    const relogio = setInterval(ler, A_CADA);
    return () => { vivo = false; clearInterval(relogio); };
  }, []);
  return dados;
}

function hora(iso) {
  return new Date(iso).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
}

function Diferenca({ antes, agora }) {
  const pontos = Math.round((agora - antes) * 100);
  if (Math.abs(pontos) < 1) return html`<span class="av-igual">=</span>`;
  return html`<span class=${pontos > 0 ? "av-sobe" : "av-desce"}>${pontos > 0 ? "+" : ""}${pontos}</span>`;
}

function Mercados({ jogo, mercados }) {
  const fim = jogo.fase === "fim";
  return html`<table class="av-mercados">
    <tr><th>mercado</th><th>antes</th><th>agora</th></tr>
    ${mercados.map(m => {
      const antes = jogo.antes[m.chave];
      const agora = jogo.agora[m.chave];
      return html`<tr>
        <td>${m.rotulo.replace("{casa}", jogo.casa).replace("{fora}", jogo.fora)}</td>
        <td>${pct(antes)}</td>
        <td class="agora">${fim ? (agora ? "bateu" : "não") : pct(agora)}
          ${fim ? null : html`<${Diferenca} antes=${antes} agora=${agora} />`}</td>
      </tr>`;
    })}
  </table>`;
}

function Eventos({ jogo }) {
  if (!jogo.eventos.length) return null;
  return html`<ul class="av-eventos">
    ${[...jogo.eventos].reverse().map(e => html`<li>
      <span class="quando">${e.minuto || hora(e.quando)}</span>
      <span class=${e.tipo.startsWith("gol") ? "gol" : ""}>${e.texto} · ${e.placar[0]}x${e.placar[1]}</span>
      <span class="numeros">${e.tipo === "fim" ? ""
        : `+2.5 ${pct(e.chances.over_2_5)} · ambas ${pct(e.chances.btts)}`}</span>
    </li>`)}
  </ul>`;
}

function Card({ jogo, mercados }) {
  const rolando = RODANDO.includes(jogo.fase);
  return html`<div class=${"av-card" + (rolando ? " rolando" : "")}>
    <div class="av-topo">
      <span>${jogo.liga}${jogo.placar_1t ? ` · 1º tempo ${jogo.placar_1t[0]}x${jogo.placar_1t[1]}` : ""}</span>
      <span class="av-minuto">${jogo.fase === "antes" ? "começa às " + hora(jogo.inicio) : jogo.minuto}</span>
    </div>
    <div class="av-placar">
      <span class="av-time">${jogo.casa}</span>
      <span class="av-gols">${jogo.placar[0]} – ${jogo.placar[1]}</span>
      <span class="av-time fora">${jogo.fora}</span>
    </div>
    ${rolando ? html`<div class="av-resumo">Ainda devem sair${" "}
      <b>${jogo.agora.gols_restantes.toFixed(1)}</b> gols · próximo gol: ${jogo.casa}${" "}
      <b>${pct(jogo.agora.proximo_gol_casa)}</b>, ${jogo.fora}${" "}
      <b>${pct(jogo.agora.proximo_gol_fora)}</b>, nenhum <b>${pct(jogo.agora.sem_mais_gols)}</b></div>` : null}
    <${Mercados} jogo=${jogo} mercados=${mercados} />
    <${Eventos} jogo=${jogo} />
  </div>`;
}

function Situacao({ dados }) {
  if (dados === undefined) return html`<div class="av-status">Procurando o acompanhamento...</div>`;
  if (dados === null) {
    return html`<div class="av-status">Nenhum acompanhamento encontrado. Rode o${" "}
      <code>acompanhar.bat</code> na pasta do projeto: esta aba começa a se
      atualizar sozinha.</div>`;
  }
  const atualizado = "Atualizado às " + hora(dados.atualizado_em);
  if (dados.encerrado) {
    return html`<div class="av-status">${atualizado}. Os jogos do dia terminaram.</div>`;
  }
  if (dados.proxima_leitura && Date.now() > new Date(dados.proxima_leitura).getTime() + 3 * 60000) {
    return html`<div class="av-status alerta">${atualizado}. A próxima leitura já devia
      ter chegado: o acompanhar.py parece parado.</div>`;
  }
  return html`<div class="av-status">${atualizado}.${dados.proxima_leitura
    ? ` Próxima leitura às ${hora(dados.proxima_leitura)}.` : ""}</div>`;
}

const GRUPOS = [
  ["Rolando agora", j => RODANDO.includes(j.fase)],
  ["Ainda vão começar", j => j.fase === "antes"],
  ["Encerrados", j => j.fase === "fim"],
  ["Adiados", j => j.fase === "adiado"],
];

export function TelaAoVivo({ aoVivo }) {
  const grupos = aoVivo
    ? GRUPOS.map(([titulo, filtro]) => [titulo, aoVivo.jogos.filter(filtro)]).filter(([, l]) => l.length)
    : [];
  return html`<section>
    <div class="aviso">
      <b>A chance andando junto com o placar.</b> Com o <code>acompanhar.bat</code>${" "}
      rodando, esta aba se atualiza sozinha: a cada gol, no intervalo, no
      começo do 2º tempo e no fim. Entre um evento e outro, a chance de agora
      também muda, porque o tempo passa. A coluna <b>antes</b> é a de antes do
      jogo; a <b>agora</b> já conta o placar e o tempo que falta.
      <br /><br />
      O placar chega com até um minuto de atraso, e o modelo só sabe de minuto
      e placar: expulsão, lesão e pressão em campo ficam de fora.
    </div>
    <${Situacao} dados=${aoVivo} />
    ${aoVivo && (grupos.length
      ? grupos.map(([titulo, jogos]) => html`
          <div class="av-grupo">${titulo} · ${jogos.length}</div>
          <div class="av-grade">${jogos.map(j => html`<${Card} key=${j.id} jogo=${j} mercados=${aoVivo.mercados} />`)}</div>`)
      : html`<div class="empty">Nenhum jogo previsto pelo painel para hoje.</div>`)}
  </section>`;
}
