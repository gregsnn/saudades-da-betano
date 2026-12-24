// A tela compilada (dist/) com dados de amostra (e2e/amostras/), sem o Python:
// e o que o Playwright e o Lighthouse abrem na CI. As amostras sao um
// recorte das respostas de verdade (6 jogos, 3 campeonatos, 2 dias de
// bilhetes); os jogos vao sempre para amanha, para caberem no filtro
// padrao ("proximos 3 dias") qualquer que seja o dia do teste.
//
//   node scripts/servidor-de-amostra.mjs [porta]   (padrao 4173)
//
// Com DADOS=<pasta do ramo dados> (a que traz dados/*.json), serve os dados de
// producao de verdade - centenas de jogos, nomes longos, tabelas compridas -,
// que e onde o layout quebra (scripts/fotos.mjs usa isto). O que a pasta nao
// tem (o ao vivo) cai na amostra.

import { existsSync, readFileSync } from "node:fs";
import { createServer } from "node:http";
import { extname, join, normalize } from "node:path";
import { gzipSync } from "node:zlib";

const PORTA = Number(process.argv[2] ?? 4173);
const DIST = "dist";
const AMOSTRAS = "e2e/amostras";
const DADOS_REAIS = process.env.DADOS ? join(process.env.DADOS, "dados") : null;
const DADOS = DADOS_REAIS ?? AMOSTRAS;
const TIPOS = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript",
  ".css": "text/css",
  ".json": "application/json",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".webmanifest": "application/manifest+json",
};

const PIXEL = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=",
  "base64",
);

const amanha = () => new Date(Date.now() + 26 * 3600 * 1000).toISOString();

let todos = null;

function amostra(pedido) {
  let caminho = pedido;
  if (DADOS_REAIS && (caminho === "jogos" || caminho.startsWith("jogos/"))) {
    todos ??= JSON.parse(readFileSync(join(DADOS_REAIS, "jogos.json"), "utf-8"));
    if (caminho === "jogos") return todos;
    return todos.find(j => String(j.fixture_id) === caminho.slice(6)) ?? null;
  }
  // Montar o bilhete: os mesmos palpites em todo jogo (a conta e do Python).
  if (caminho.startsWith("palpites/")) caminho = "palpites";
  let arquivo = join(DADOS, `${caminho}.json`);
  if (DADOS_REAIS && !existsSync(arquivo)) arquivo = join(AMOSTRAS, `${caminho}.json`);
  if (!existsSync(arquivo)) return null;
  const dados = JSON.parse(readFileSync(arquivo, "utf-8"));
  if (DADOS_REAIS) return dados;
  if (caminho === "jogos") return dados.map(j => ({ ...j, utc_date: amanha() }));
  if (caminho.startsWith("jogos/")) return { ...dados, utc_date: amanha() };
  return dados;
}

// Como o servidor de producao (GZipMiddleware, back/servidor/app.py): o que
// passa de 1 KB vai comprimido, se o navegador aceita. Ate 30/09/2026 aqui ia
// sem compressao, e o Lighthouse media o JavaScript com o triplo do tamanho
// que o celular baixa de verdade.
function enviar(pedido, resposta, tipo, corpo) {
  const cabecalhos = { "Content-Type": tipo, Vary: "Accept-Encoding" };
  const aceita = (pedido.headers["accept-encoding"] ?? "").includes("gzip");
  if (aceita && corpo.length > 1024) {
    resposta.writeHead(200, { ...cabecalhos, "Content-Encoding": "gzip" });
    resposta.end(gzipSync(corpo, { level: 6 }));
    return;
  }
  resposta.writeHead(200, cabecalhos).end(corpo);
}

createServer((pedido, resposta) => {
  const url = new URL(pedido.url, "http://amostra");
  // O escudo pelo servidor (a foto do bilhete): aqui, um PNG de 1 pixel.
  if (url.pathname === "/api/escudo") {
    resposta.writeHead(200, { "Content-Type": "image/png" }).end(PIXEL);
    return;
  }
  if (url.pathname.startsWith("/api/")) {
    if (url.pathname === "/api/bilhetes/previa") {
      const dia = amanha().slice(0, 10);
      enviar(
        pedido,
        resposta,
        "application/json",
        Buffer.from(JSON.stringify({ dia, chance: 0.4, cotacao: 2.5, falta: null })),
      );
      return;
    }
    if (pedido.method === "POST") {
      resposta.writeHead(204).end(); // a telemetria
      return;
    }
    const dados = amostra(url.pathname.slice(5));
    if (!dados) {
      resposta
        .writeHead(404, { "Content-Type": "application/json" })
        .end(JSON.stringify({ detail: `sem ${url.pathname}` }));
      return;
    }
    enviar(pedido, resposta, "application/json", Buffer.from(JSON.stringify(dados)));
    return;
  }
  const pedidoNoDist = normalize(join(DIST, url.pathname));
  const arquivo =
    pedidoNoDist.startsWith(normalize(DIST)) && existsSync(pedidoNoDist) && extname(pedidoNoDist)
      ? pedidoNoDist
      : join(DIST, "index.html");
  enviar(
    pedido,
    resposta,
    TIPOS[extname(arquivo)] ?? "application/octet-stream",
    readFileSync(arquivo),
  );
}).listen(PORTA, "127.0.0.1", () => {
  console.log(`amostra em http://127.0.0.1:${PORTA}`);
});
