// Arquivo com mais de ~500 linhas vira pacote (CLAUDE.md). Sai com codigo 1 se
// algum arquivo de src/ passar do limite. Os gerados (contrato) ficam de fora.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const LIMITE = 500;
const GERADOS = new Set(["contrato.ts", "contrato.zod.ts"]);

// Ja era grande em 08/10/2026: pode encolher, nao crescer.
const GRANDES_DE_HOJE = { "src/componentes/jogo/Jogo.module.css": 609 };

function arquivos(pasta) {
  return readdirSync(pasta, { withFileTypes: true }).flatMap(e => {
    const caminho = join(pasta, e.name);
    if (e.isDirectory()) return arquivos(caminho);
    return /\.(ts|tsx|css)$/.test(e.name) && !GERADOS.has(e.name) ? [caminho] : [];
  });
}

const grandes = arquivos("src")
  .map(a => [a, readFileSync(a, "utf8").split("\n").length])
  .filter(([a, n]) => n > (GRANDES_DE_HOJE[a.replaceAll("\\", "/")] ?? LIMITE));

for (const [arquivo, n] of grandes) {
  console.log(`${arquivo}: ${n} linhas (limite ${LIMITE}; vire pacote)`);
}
process.exit(grandes.length ? 1 : 0);
