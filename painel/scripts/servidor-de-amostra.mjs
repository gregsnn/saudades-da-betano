// A tela compilada (dist/) com dados de amostra (e2e/amostras/), sem o Python:
// e o que o Playwright e o Lighthouse abrem na CI. As amostras sao um
// recorte das respostas de verdade (6 jogos, 3 campeonatos, 2 dias de
// bilhetes); os jogos vao sempre para amanha, para caberem no filtro
// padrao ("proximos 3 dias") qualquer que seja o dia do teste.
//
//   node scripts/servidor-de-amostra.mjs [porta]   (padrao 4173)

import { existsSync, readFileSync } from "node:fs";
import { createServer } from "node:http";
import { extname, join, normalize } from "node:path";

const PORTA = Number(process.argv[2] ?? 4173);
const DIST = "dist";
const DADOS = "e2e/amostras";
const TIPOS = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript",
  ".css": "text/css",
  ".json": "application/json",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".webmanifest": "application/manifest+json",
};

const amanha = () => new Date(Date.now() + 26 * 3600 * 1000).toISOString();

function amostra(caminho) {
  const arquivo = join(DADOS, `${caminho}.json`);
  if (!existsSync(arquivo)) return null;
  const dados = JSON.parse(readFileSync(arquivo, "utf-8"));
  if (caminho === "jogos") return dados.map(j => ({ ...j, utc_date: amanha() }));
  if (caminho.startsWith("jogos/")) return { ...dados, utc_date: amanha() };
  return dados;
}

createServer((pedido, resposta) => {
  const url = new URL(pedido.url, "http://amostra");
  if (url.pathname.startsWith("/api/")) {
    if (pedido.method === "POST") {
      resposta.writeHead(204).end(); // a telemetria
      return;
    }
    const dados = amostra(url.pathname.slice(5));
    resposta
      .writeHead(dados ? 200 : 404, { "Content-Type": "application/json" })
      .end(JSON.stringify(dados ?? { detail: `sem ${url.pathname}` }));
    return;
  }
  const pedidoNoDist = normalize(join(DIST, url.pathname));
  const arquivo =
    pedidoNoDist.startsWith(normalize(DIST)) && existsSync(pedidoNoDist) && extname(pedidoNoDist)
      ? pedidoNoDist
      : join(DIST, "index.html");
  resposta
    .writeHead(200, { "Content-Type": TIPOS[extname(arquivo)] ?? "application/octet-stream" })
    .end(readFileSync(arquivo));
}).listen(PORTA, "127.0.0.1", () => {
  console.log(`amostra em http://127.0.0.1:${PORTA}`);
});
