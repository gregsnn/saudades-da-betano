// O orcamento de peso da tela: depois do `npm run build`, confere o tamanho
// comprimido (o que a pessoa baixa) do JavaScript e do CSS. Passou do
// limite, acusa antes de subir. Subir o limite pode, mas de proposito, aqui, com o motivo.
//
// Duas contas desde 30/09/2026, quando cada aba passou a ser baixada so
// quando e aberta (App.tsx): a ENTRADA (o index-*.js e o index-*.css, o que
// a primeira visita baixa antes de qualquer aba) e o TOTAL (todos os
// arquivos, cada um comprimido por si - pedaco pequeno comprime pior, entao
// o total sobe um pouco sem nada ter sido acrescentado).
//
// 28/09/2026: JS 105 KB, CSS 9 KB (comprimidos, um arquivo so).
// 30/09/2026: entrada JS 105 KB e CSS 8 KB; total JS 124 KB e CSS 14 KB.

import { readdirSync, readFileSync } from "node:fs";
import { gzipSync } from "node:zlib";

const LIMITES_KB = {
  entrada: { ".js": 115, ".css": 10 },
  // CSS 18 KB desde 09/10/2026: o card do bilhete novo (CartaoDoBilhete.module.css).
  // CSS 19 KB desde 11/10/2026: Jogo.module.css (608 linhas) virou dois arquivos
  // (Jogo + CardAberto), e cada um comprime por si: 17,8 -> 18,4 KB medidos.
  // Juntar regras repetidas nao adianta (medido em 11/10/2026): mesmo que todo corpo
  // repetido sumisse, o gzip total cairia 28 bytes, porque ele ja comprime a repeticao.
  // JS 142 KB desde 23/12/2026: a cotacao da casa (+1,0) e as correcoes da avaliacao
  // do Impeccable (+1,5: Voltar do celular, foco, setas, o que fica guardado).
  // JS 144 KB e CSS 20 KB no mesmo dia: a tela de montar o proprio bilhete
  // (+2,5 e +0,6; so baixa com a aba Bilhetes).
  total: { ".js": 144, ".css": 20 },
};
const PASTA = new URL("../dist/assets/", import.meta.url);

const somas = { entrada: { ".js": 0, ".css": 0 }, total: { ".js": 0, ".css": 0 } };
for (const nome of readdirSync(PASTA)) {
  const tipo = [".js", ".css"].find(t => nome.endsWith(t));
  if (!tipo) continue;
  const kb = gzipSync(readFileSync(new URL(nome, PASTA))).length / 1024;
  somas.total[tipo] += kb;
  if (nome.startsWith("index-")) somas.entrada[tipo] += kb;
}

let estourou = false;
for (const [conta, limites] of Object.entries(LIMITES_KB)) {
  for (const [tipo, limite] of Object.entries(limites)) {
    const kb = somas[conta][tipo];
    const ok = kb <= limite;
    estourou ||= !ok;
    console.log(
      `${ok ? "ok" : "ESTOUROU"}  ${conta} ${tipo.slice(1).toUpperCase()}: ${kb.toFixed(1)} KB de ${limite} KB`,
    );
  }
}
if (estourou) {
  console.error("\nA tela passou do orçamento de peso (front/scripts/orcamento.mjs).");
  process.exit(1);
}
