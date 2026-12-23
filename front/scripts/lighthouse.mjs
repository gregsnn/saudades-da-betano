// O Lighthouse na tela compilada, com os dados de amostra (npm run
// lighthouse): desempenho, acessibilidade e boas praticas de cada pagina,
// com um piso para cada nota. Abaixo do piso, sai com erro - na CI, o
// envio fica vermelho. Celular (o padrao do Lighthouse: tela pequena, CPU
// e rede mais lentas), que e o caso dificil.
//
// O Chromium e o do Playwright (npx playwright install chromium); o
// Lighthouse se liga nele pela porta de depuracao.

import { spawn } from "node:child_process";
import { chromium } from "@playwright/test";
import lighthouse from "lighthouse";

const PORTA = 4174;
const PAGINAS = ["/#jogos", "/#bilhetes", "/#ao-vivo"];
// O piso de cada nota (0 a 100). Ate 30/09/2026 o desempenho media 79 a 87,
// mas porque o servidor de amostra mandava tudo sem compressao (o de
// producao comprime): corrigido, 98 a 100, com as abas baixadas sob demanda e
// a casca no index.html. O piso de 90 deixa folga para a maquina da CI e pega
// a queda de verdade; os outros dois nao tem por que cair.
const PISO = { performance: 90, accessibility: 100, "best-practices": 100 };
// Cada pagina medida RODADAS vezes, valendo a mediana (05/10/2026): uma
// medida so oscila varios pontos na maquina da CI - a aba Bilhetes deu 87
// la e 95 a 98 aqui, mesmo com a CPU 8x mais lenta. A mediana tira o azar
// de uma rodada e continua pegando a piora de verdade.
const RODADAS = 3;
// As metricas que fazem a nota de desempenho, para dizer qual caiu.
const METRICAS = {
  "first-contentful-paint": "primeiro desenho",
  "largest-contentful-paint": "principal na tela",
  "total-blocking-time": "tela travada",
  "cumulative-layout-shift": "tela pulando",
  "speed-index": "velocidade",
};

const DEPURACAO = 9223;

const servidor = spawn(process.execPath, ["scripts/servidor-de-amostra.mjs", String(PORTA)], {
  stdio: "ignore",
});
await new Promise(r => setTimeout(r, 800));
const opcoes = { args: [`--remote-debugging-port=${DEPURACAO}`] };
// Sem o navegador do Playwright (o PC do dono), serve o Chrome instalado.
const navegador = await chromium
  .launch(opcoes)
  .catch(() => chromium.launch({ ...opcoes, channel: "chrome" }));

let reprovou = false;
try {
  for (const pagina of PAGINAS) {
    const rodadas = [];
    for (let i = 0; i < RODADAS; i++) {
      const { lhr } = await lighthouse(`http://127.0.0.1:${PORTA}${pagina}`, {
        port: DEPURACAO,
        onlyCategories: Object.keys(PISO),
        // As rotas sao por # (#jogos, #bilhetes): o Lighthouse le cada link do
        // menu como "pular para o conteudo" sem alvo. Nao se aplica.
        skipAudits: ["skip-link"],
        logLevel: "error",
      });
      rodadas.push(lhr);
    }
    // A rodada mediana pelo desempenho: as notas e as metricas sao dela.
    rodadas.sort((x, y) => x.categories.performance.score - y.categories.performance.score);
    const lhr = rodadas[Math.floor(rodadas.length / 2)];
    const resultado = { lhr };
    const notas = Object.fromEntries(
      Object.entries(resultado.lhr.categories).map(([k, c]) => [k, Math.round(c.score * 100)]),
    );
    const abaixo = Object.entries(PISO).filter(([k, piso]) => notas[k] < piso);
    reprovou ||= abaixo.length > 0;
    console.log(
      `${abaixo.length ? "ABAIXO" : "ok    "}  ${pagina.padEnd(12)} ` +
        Object.entries(notas)
          .map(([k, v]) => `${k} ${v}`)
          .join(" · "),
    );
    for (const [k] of abaixo) {
      if (k === "performance") {
        const de = Object.entries(METRICAS)
          .map(([id, nome]) => `${nome} ${resultado.lhr.audits[id].displayValue}`)
          .join(" · ");
        console.log(`         performance (mediana de ${RODADAS}): ${de}`);
        continue;
      }
      const falhas = Object.values(resultado.lhr.audits)
        .filter(a => a.score !== null && a.score < 0.9 && a.scoreDisplayMode === "binary")
        .slice(0, 5)
        .map(a => a.title);
      console.log(`         ${k}: ${falhas.join("; ")}`);
    }
  }
} finally {
  await navegador.close();
  servidor.kill();
}
if (reprovou) {
  console.log("\nAlguma nota ficou abaixo do piso (painel/scripts/lighthouse.mjs).");
  process.exit(1);
}
