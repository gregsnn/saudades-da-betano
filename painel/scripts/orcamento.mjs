// O orcamento de peso da tela: depois do `npm run build`, confere o tamanho
// comprimido (o que a pessoa baixa) do JavaScript e do CSS. Passou do
// limite, o GitHub acusa no envio - antes de chegar ao Render e ao celular
// de alguem. Subir o limite pode, mas de proposito, aqui, com o motivo.
//
// 28/09/2026: JS 105 KB, CSS 9 KB (comprimidos).

import { readdirSync, readFileSync } from "node:fs";
import { gzipSync } from "node:zlib";

const LIMITES_KB = { ".js": 130, ".css": 14 };
const PASTA = new URL("../dist/assets/", import.meta.url);

let estourou = false;
const total = { ".js": 0, ".css": 0 };
for (const nome of readdirSync(PASTA)) {
  const tipo = Object.keys(LIMITES_KB).find(t => nome.endsWith(t));
  if (!tipo) continue;
  total[tipo] += gzipSync(readFileSync(new URL(nome, PASTA))).length;
}
for (const [tipo, limite] of Object.entries(LIMITES_KB)) {
  const kb = total[tipo] / 1024;
  const ok = kb <= limite;
  estourou ||= !ok;
  console.log(
    `${ok ? "ok" : "ESTOUROU"}  ${tipo.slice(1).toUpperCase()}: ${kb.toFixed(1)} KB de ${limite} KB`,
  );
}
if (estourou) {
  console.error("\nA tela passou do orçamento de peso (painel/scripts/orcamento.mjs).");
  process.exit(1);
}
