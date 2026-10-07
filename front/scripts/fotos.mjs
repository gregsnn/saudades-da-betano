// As fotos do painel, para olhar antes de subir qualquer mudanca de tela:
// o app com os dados de producao, cada aba, em quatro larguras (celular,
// notebook, monitor, ultrawide), com o card de jogo fechado e aberto - e uma
// conferencia automatica do que e facil de errar (rolagem lateral, texto
// cortado, cards se sobrepondo, vazio grande no meio da pagina).
//
//   npm run build
//   node scripts/fotos.mjs <pasta do ramo dados> <pasta de saida> [abas] [larguras]
//   TEMA=claro node scripts/fotos.mjs ...   (padrao: escuro; as fotos ganham -claro)
//
// A pasta do ramo dados vem de:
//   git fetch origin dados && git archive origin/dados historico.db dados | tar -x -C <pasta>
//
// A conferencia automatica ajuda, mas nao substitui OLHAR cada imagem: o que
// ela nao acha (alinhamento, hierarquia, "esta feio") so o olho acha.

import { spawn } from "node:child_process";
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "@playwright/test";

const [pasta, saida, abasArg, largurasArg] = process.argv.slice(2);
if (!pasta || !saida) {
  console.error(
    "uso: node scripts/fotos.mjs <pasta do ramo dados> <pasta de saida> [abas] [larguras]",
  );
  process.exit(2);
}
const ABAS = (abasArg ?? "jogos,ao-vivo,resultados,revisao,desempenho,bilhetes").split(",");
const LARGURAS = (largurasArg ?? "390,1440,1920,2560").split(",").map(Number);
const PORTA = 4181;
const CLARO = process.env.TEMA === "claro";
const SUFIXO = CLARO ? "-claro" : "";
mkdirSync(saida, { recursive: true });

// Os escudos vem de fora (sem internet na foto): um circulo no lugar, do
// tamanho que o escudo de verdade teria.
const ESCUDO = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40"><circle cx="20" cy="20" r="18" fill="#3a4a7a"/><circle cx="20" cy="20" r="9" fill="#9bb0e8"/></svg>`;

const servidor = spawn(process.execPath, ["scripts/servidor-de-amostra.mjs", String(PORTA)], {
  env: { ...process.env, DADOS: pasta },
  stdio: "ignore",
});
await new Promise(r => setTimeout(r, 1500));

// Roda dentro da pagina: o que costuma sair quebrado.
function conferir() {
  const achados = [];
  const raiz = document.documentElement;
  if (raiz.scrollWidth > raiz.clientWidth + 1) {
    achados.push(`rolagem lateral na pagina (${raiz.scrollWidth} > ${raiz.clientWidth})`);
  }
  // Texto cortado: caixa com overflow escondido cujo conteudo e maior que ela.
  for (const e of document.querySelectorAll("main *")) {
    const c = getComputedStyle(e);
    if (
      e.clientWidth &&
      e.scrollWidth > e.clientWidth + 1 &&
      c.overflowX === "hidden" &&
      e.textContent?.trim()
    ) {
      achados.push(
        `texto cortado em <${e.tagName.toLowerCase()} class="${String(e.className).slice(0, 40)}"> "${e.textContent.trim().slice(0, 30)}"`,
      );
    }
  }
  // Cards que se sobrepoem (os do mosaico e os da lista).
  // So o que aparece: o que mora dentro de um <details> fechado tem geometria
  // falsa e daria alarme falso.
  const aparece = e => {
    for (let pai = e.parentElement; pai; pai = pai.parentElement) {
      if (pai.tagName === "DETAILS" && !pai.open) return false;
    }
    return true;
  };
  const cards = [...document.querySelectorAll("main details, main [data-mosaico]")]
    .filter(aparece)
    .map(e => e.getBoundingClientRect());
  let sobrepostos = 0;
  for (let i = 0; i < cards.length && i < 80; i++)
    for (let j = i + 1; j < cards.length && j < 80; j++) {
      const a = cards[i],
        b = cards[j];
      const x = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const y = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (
        x > 4 &&
        y > 4 &&
        !(a.left <= b.left && a.right >= b.right && a.top <= b.top && a.bottom >= b.bottom) &&
        !(b.left <= a.left && b.right >= a.right && b.top <= a.top && b.bottom >= a.bottom)
      )
        sobrepostos++;
    }
  if (sobrepostos) achados.push(`${sobrepostos} par(es) de cards se sobrepondo`);
  // Colunas do mosaico com alturas muito diferentes = vazio embaixo de uma delas.
  const colunas = [...document.querySelectorAll("[class*=mosaico]")].filter(
    e => !String(e.className).includes("oluna") && e.children.length > 1,
  );
  for (const m of colunas) {
    const alturas = [...m.children].map(c => c.getBoundingClientRect().height).filter(h => h > 0);
    if (alturas.length > 1 && Math.max(...alturas) - Math.min(...alturas) > 900) {
      achados.push(
        `colunas do mosaico desiguais (${Math.round(Math.min(...alturas))} a ${Math.round(Math.max(...alturas))} px)`,
      );
    }
  }
  return achados;
}

// A pagina inteira, ate ALTURA_MAXIMA (uma pagina de 10 mil px nao cabe numa
// imagem que da para olhar): o que esta mais embaixo tambem quebra.
const ALTURA_MAXIMA = 3200;
async function foto(pagina, arquivo) {
  const altura = await pagina.evaluate(() => document.documentElement.scrollHeight);
  const { width } = pagina.viewportSize();
  await pagina.screenshot({
    path: arquivo,
    fullPage: true,
    clip: { x: 0, y: 0, width, height: Math.min(altura, ALTURA_MAXIMA) },
  });
}

const navegador = await chromium.launch();
let total = 0;
try {
  for (const largura of LARGURAS) {
    const altura = largura <= 500 ? 844 : Math.round((largura * 9) / 16);
    const pagina = await navegador.newPage({ viewport: { width: largura, height: altura } });
    await pagina.route(/^https?:\/\/(?!127\.0\.0\.1)/, r =>
      r.request().resourceType() === "image"
        ? r.fulfill({ status: 200, contentType: "image/svg+xml", body: ESCUDO })
        : r.abort(),
    );
    await pagina.emulateMedia({ colorScheme: CLARO ? "light" : "dark" });
    const erros = [];
    pagina.on("pageerror", e => erros.push(e.message));
    for (const aba of ABAS) {
      await pagina.goto(`http://127.0.0.1:${PORTA}/#${aba}`);
      await pagina.reload();
      await pagina.waitForTimeout(2500);
      const achados = await pagina.evaluate(conferir);
      await foto(pagina, join(saida, `${aba}-${largura}${SUFIXO}.png`));
      // Jogos: um jogo escolhido (o painel) tambem.
      if (aba === "jogos") {
        await pagina.locator("main button[aria-pressed]").nth(2).click();
        await pagina.waitForTimeout(1500);
        achados.push(...(await pagina.evaluate(conferir)));
        await foto(pagina, join(saida, `${aba}-aberto-${largura}${SUFIXO}.png`));
      }
      total += achados.length;
      console.log(`${aba} ${largura}px: ${achados.length ? "" : "sem achados"}`);
      for (const a of new Set(achados)) console.log(`   - ${a}`);
    }
    if (erros.length)
      console.log(`   erros na pagina (${largura}px): ${erros.slice(0, 3).join(" | ")}`);
    await pagina.close();
  }
} finally {
  await navegador.close();
  servidor.kill();
}
console.log(`\n${total} achado(s). Fotos em ${saida} - agora OLHE cada uma.`);
