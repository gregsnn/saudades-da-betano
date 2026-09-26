"""
A aba Ao vivo: os jogos do dia, com a chance de cada mercado andando junto
com o placar.

O painel e um arquivo so e e escrito uma vez por dia, pelo atualizar.py. O
ao vivo muda a cada minuto e e escrito por outro programa, o acompanhar.py.
Por isso esta aba nao traz os dados dentro dela: ela carrega o `ao_vivo.js`
que mora ao lado do jogos.html, e recarrega a cada 30 segundos.

Por que .js e nao .json: pagina aberta direto do disco (file://) nao pode
ler um .json com fetch, o navegador bloqueia. Um <script src> ela pode - e
e so isso que o ao_vivo.js e, uma linha `window.AO_VIVO = {...}`.

Como nas outras abas, CSS e JS moram em strings cruas.
"""

CSS = r"""
  /* ==================================================================
     ABA AO VIVO
     ================================================================== */
  .nav .vivo-ponto {
    display: inline-block;
    width: 7px; height: 7px;
    border-radius: 50%;
    background: var(--ruim);
    margin-left: 6px;
    vertical-align: middle;
    animation: pulsar 1.6s ease-in-out infinite;
  }
  @keyframes pulsar { 50% { opacity: .25; } }

  .av-status {
    font-size: var(--t-p);
    color: var(--ink-2);
    margin: 0 0 var(--esp-4);
  }
  .av-status.alerta { color: var(--alerta); }
  .av-grupo {
    font-size: var(--t-p);
    font-weight: 800;
    letter-spacing: .06em;
    text-transform: uppercase;
    color: var(--ink-3);
    margin: var(--esp-5) 0 var(--esp-3);
  }
  .av-grade {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 380px), 1fr));
    gap: var(--esp-4);
  }
  .av-card {
    background: var(--sup-1);
    border: 1px solid var(--linha);
    border-radius: var(--r-g);
    padding: var(--esp-4);
  }
  .av-card.rolando { border-color: var(--linha-forte); }
  .av-topo {
    display: flex;
    justify-content: space-between;
    gap: var(--esp-2);
    font-size: var(--t-pp);
    color: var(--ink-3);
  }
  .av-minuto { font-weight: 800; color: var(--ink-2); white-space: nowrap; }
  .av-card.rolando .av-minuto { color: var(--ruim); }
  .av-placar {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: var(--esp-3);
    margin: var(--esp-3) 0 var(--esp-2);
  }
  .av-time { font-weight: 800; font-size: var(--t-m); color: var(--ink); }
  .av-time.fora { text-align: right; }
  .av-gols {
    font-size: var(--t-g);
    font-weight: 900;
    color: var(--ink);
    font-variant-numeric: tabular-nums;
  }
  .av-resumo {
    font-size: var(--t-p);
    color: var(--ink-2);
    margin-bottom: var(--esp-3);
  }
  .av-resumo b { color: var(--ink); }

  /* O painel da a toda tabela uma largura minima (a das tabelas de
     desempenho). Num card estreito ela vazaria para fora. */
  .av-mercados {
    width: 100%;
    min-width: 0;
    border-collapse: collapse;
    font-size: var(--t-p);
  }
  .av-mercados th {
    text-align: right;
    font-weight: 700;
    color: var(--ink-3);
    font-size: var(--t-pp);
    padding: 0 0 var(--esp-1);
  }
  .av-mercados th:first-child, .av-mercados td:first-child { text-align: left; }
  .av-mercados td {
    text-align: right;
    padding: 5px 0;
    border-top: 1px solid var(--linha);
    color: var(--ink-2);
    font-variant-numeric: tabular-nums;
  }
  .av-mercados td.agora { color: var(--ink); font-weight: 800; white-space: nowrap; }
  .av-mercados td.agora span {
    font-weight: 700;
    font-size: var(--t-pp);
    margin-left: 4px;
  }
  .av-sobe { color: var(--bom); }
  .av-desce { color: var(--ruim); }
  .av-igual { color: var(--ink-3); }

  .av-eventos {
    margin: var(--esp-3) 0 0;
    padding: 0;
    list-style: none;
    font-size: var(--t-pp);
    color: var(--ink-2);
  }
  .av-eventos li {
    display: flex;
    gap: var(--esp-2);
    padding: 4px 0;
    border-top: 1px dashed var(--linha);
  }
  .av-eventos .quando { min-width: 64px; color: var(--ink-3); font-weight: 700; }
  .av-eventos .gol { color: var(--ink); font-weight: 800; }
  .av-eventos .numeros { margin-left: auto; color: var(--ink-3); white-space: nowrap; }
"""

SECAO = r"""
<div class="aviso">
  <b>A chance andando junto com o placar.</b>
  Com o <code>acompanhar.py</code> rodando, esta aba se atualiza sozinha:
  a cada gol, no intervalo, no começo do 2º tempo e no fim. Entre um evento
  e outro, a chance de agora também muda, porque o tempo passa. A coluna
  <b>antes</b> é a de antes do jogo; a <b>agora</b> já conta o placar e o
  tempo que falta.
  <br><br>
  O placar chega com até um minuto de atraso (uma leitura por minuto), e o
  modelo só sabe de minuto e placar: expulsão, lesão e pressão em campo
  ficam de fora.
</div>
<div class="av-status" id="av-status">Procurando o acompanhamento...</div>
<div id="av-lista"></div>
"""

SCRIPT = r"""
function avPct(v) { return Math.round(v * 100) + "%"; }

function avHora(iso) {
  return new Date(iso).toLocaleTimeString("pt-BR",
    { hour: "2-digit", minute: "2-digit" });
}

function avDiferenca(antes, agora) {
  const pontos = Math.round((agora - antes) * 100);
  if (Math.abs(pontos) < 1) return `<span class="av-igual">=</span>`;
  const classe = pontos > 0 ? "av-sobe" : "av-desce";
  return `<span class="${classe}">${pontos > 0 ? "+" : ""}${pontos}</span>`;
}

function avMercados(jogo, mercados) {
  const fim = jogo.fase === "fim";
  const linhas = mercados.map(m => {
    const rotulo = m.rotulo.replace("{casa}", jogo.casa).replace("{fora}", jogo.fora);
    const antes = jogo.antes[m.chave];
    const agora = jogo.agora[m.chave];
    const valorAgora = fim ? (agora ? "bateu" : "não") : avPct(agora);
    return `<tr>
      <td>${rotulo}</td>
      <td>${avPct(antes)}</td>
      <td class="agora">${valorAgora}${fim ? "" : avDiferenca(antes, agora)}</td>
    </tr>`;
  }).join("");
  return `<table class="av-mercados">
    <tr><th>mercado</th><th>antes</th><th>agora</th></tr>
    ${linhas}
  </table>`;
}

function avEventos(jogo) {
  if (!jogo.eventos.length) return "";
  const itens = [...jogo.eventos].reverse().map(e => {
    const gol = e.tipo.startsWith("gol") ? "gol" : "";
    const numeros = e.tipo === "fim" ? "" :
      `+2.5 ${avPct(e.chances.over_2_5)} · ambas ${avPct(e.chances.btts)}`;
    return `<li>
      <span class="quando">${e.minuto || avHora(e.quando)}</span>
      <span class="${gol}">${e.texto} &middot; ${e.placar[0]}x${e.placar[1]}</span>
      <span class="numeros">${numeros}</span>
    </li>`;
  }).join("");
  return `<ul class="av-eventos">${itens}</ul>`;
}

function avCard(jogo, mercados) {
  const rolando = ["1t", "intervalo", "2t"].includes(jogo.fase);
  const quando = jogo.fase === "antes"
    ? "começa às " + avHora(jogo.inicio) : jogo.minuto;
  const primeiro = jogo.placar_1t
    ? ` &middot; 1º tempo ${jogo.placar_1t[0]}x${jogo.placar_1t[1]}` : "";
  const resumo = rolando
    ? `<div class="av-resumo">Ainda devem sair
       <b>${jogo.agora.gols_restantes.toFixed(1)}</b> gols
       &middot; próximo gol: ${jogo.casa} <b>${avPct(jogo.agora.proximo_gol_casa)}</b>,
       ${jogo.fora} <b>${avPct(jogo.agora.proximo_gol_fora)}</b>,
       nenhum <b>${avPct(jogo.agora.sem_mais_gols)}</b></div>`
    : "";
  return `<div class="av-card ${rolando ? "rolando" : ""}">
    <div class="av-topo">
      <span>${jogo.liga}${primeiro}</span>
      <span class="av-minuto">${quando}</span>
    </div>
    <div class="av-placar">
      <span class="av-time">${jogo.casa}</span>
      <span class="av-gols">${jogo.placar[0]} &ndash; ${jogo.placar[1]}</span>
      <span class="av-time fora">${jogo.fora}</span>
    </div>
    ${resumo}
    ${avMercados(jogo, mercados)}
    ${avEventos(jogo)}
  </div>`;
}

function renderAoVivo(dados) {
  const status = document.getElementById("av-status");
  const lista = document.getElementById("av-lista");
  const botao = document.querySelector('.nav button[data-tela="ao-vivo"]');

  if (!dados) {
    status.className = "av-status";
    status.innerHTML = "Nenhum acompanhamento encontrado. Rode o "
      + "<code>acompanhar.py</code> (ou <code>acompanhar.bat</code>) na pasta "
      + "do projeto: esta aba começa a se atualizar sozinha.";
    lista.innerHTML = "";
    botao.querySelector(".vivo-ponto")?.remove();
    return;
  }

  const agora = Date.now();
  const atualizado = "Atualizado às " + avHora(dados.atualizado_em);
  if (dados.encerrado) {
    status.className = "av-status";
    status.textContent = atualizado + ". Os jogos do dia terminaram.";
  } else if (dados.proxima_leitura
             && agora > new Date(dados.proxima_leitura).getTime() + 3 * 60000) {
    status.className = "av-status alerta";
    status.textContent = atualizado + ". A próxima leitura já devia ter chegado: "
      + "o acompanhar.py parece parado.";
  } else {
    const proxima = dados.proxima_leitura
      ? " Próxima leitura às " + avHora(dados.proxima_leitura) + "." : "";
    status.className = "av-status";
    status.textContent = atualizado + "." + proxima;
  }

  const grupos = [
    ["Rolando agora", j => ["1t", "intervalo", "2t"].includes(j.fase)],
    ["Ainda vão começar", j => j.fase === "antes"],
    ["Encerrados", j => j.fase === "fim"],
    ["Adiados", j => j.fase === "adiado"],
  ];
  lista.innerHTML = grupos.map(([titulo, filtro]) => {
    const jogos = dados.jogos.filter(filtro);
    if (!jogos.length) return "";
    return `<div class="av-grupo">${titulo} &middot; ${jogos.length}</div>
      <div class="av-grade">
        ${jogos.map(j => avCard(j, dados.mercados)).join("")}
      </div>`;
  }).join("") || `<div class="empty">Nenhum jogo previsto pelo painel para hoje.</div>`;

  const rolando = dados.jogos.some(j => ["1t", "intervalo", "2t"].includes(j.fase));
  const ponto = botao.querySelector(".vivo-ponto");
  if (rolando && !ponto) {
    botao.insertAdjacentHTML("beforeend", '<span class="vivo-ponto"></span>');
  }
  if (!rolando && ponto) ponto.remove();
}

// Recarrega o ao_vivo.js trocando a tag inteira: o ?t= evita que o
// navegador reaproveite a versao que ja tinha.
function carregarAoVivo() {
  document.getElementById("script-ao-vivo")?.remove();
  window.AO_VIVO = undefined;
  const tag = document.createElement("script");
  tag.id = "script-ao-vivo";
  tag.src = "ao_vivo.js?t=" + Date.now();
  tag.onload = () => renderAoVivo(window.AO_VIVO || null);
  tag.onerror = () => renderAoVivo(null);
  document.body.appendChild(tag);
}
carregarAoVivo();
setInterval(carregarAoVivo, 30000);
"""

NOTA = r"""
  <h2>A aba Ao vivo</h2>
  <p>
    Com a bola rolando, a chance de cada mercado sai dos mesmos gols
    esperados de antes do jogo, cortados pelo tempo que falta e somados ao
    placar de agora. O tempo é contado em fatia de gols, não em minutos:
    44,5% dos gols saem no primeiro tempo. E o total é puxado para a média
    da liga, como na calibração de antes do jogo. As duas coisas foram
    medidas em 5.492 jogos com placar de intervalo.
  </p>
"""
