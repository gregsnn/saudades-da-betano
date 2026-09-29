// O contrato em zod (src/api/contrato.zod.ts), do mesmo JSON Schema que gera
// os tipos (contrato.schema.json, de saida/contrato no Python). Os tipos
// conferem o codigo; o zod confere, com a tela rodando, o que o servidor
// mandou de verdade (api/consultas.ts).
//
// Cobre o que o pydantic usa: objeto, lista (e par de tamanho fixo),
// dicionario, texto, numero, inteiro, sim/nao, nulo, enum e $ref.
// Sai no zod/mini: o mesmo zod, mas o bundler leva so o que e usado (a
// tela tem orcamento de peso). Rode com `npm run contrato` (junto do
// TypeScript).

import { readFileSync, writeFileSync } from "node:fs";

const esquema = JSON.parse(readFileSync("src/api/contrato.schema.json", "utf-8"));
const defs = esquema.$defs;

const nomeDoRef = ref => ref.replace("#/$defs/", "");

function zod(no) {
  if (no.$ref) return nomeDoRef(no.$ref);
  if (no.anyOf) {
    const opcoes = no.anyOf.filter(o => o.type !== "null").map(zod);
    const nulo = no.anyOf.some(o => o.type === "null");
    const base = opcoes.length === 1 ? opcoes[0] : `z.union([${opcoes.join(", ")}])`;
    return nulo ? `z.nullable(${base})` : base;
  }
  if (no.enum) {
    const valores = no.enum.map(v => JSON.stringify(v));
    return valores.length === 1 ? `z.literal(${valores[0]})` : `z.enum([${valores.join(", ")}])`;
  }
  switch (no.type) {
    case "string":
      return "z.string()";
    case "integer":
      return "z.int()";
    case "number":
      return "z.number()";
    case "boolean":
      return "z.boolean()";
    case "null":
      return "z.null()";
    case "array": {
      const item = no.items ? zod(no.items) : "z.unknown()";
      if (no.minItems !== undefined && no.minItems === no.maxItems) {
        return `z.tuple([${Array(no.minItems).fill(item).join(", ")}])`;
      }
      return `z.array(${item})`;
    }
    case "object":
      if (no.properties) return objeto(no);
      if (no.additionalProperties && typeof no.additionalProperties === "object") {
        return `z.record(z.string(), ${zod(no.additionalProperties)})`;
      }
      return "z.record(z.string(), z.unknown())";
    default:
      return "z.unknown()";
  }
}

function objeto(no) {
  const obrigatorios = new Set(no.required ?? []);
  const campos = Object.entries(no.properties).map(([nome, campo]) => {
    const z = zod(campo);
    return `  ${JSON.stringify(nome)}: ${obrigatorios.has(nome) ? z : `z.optional(${z})`},`;
  });
  return `z.object({\n${campos.join("\n")}\n})`;
}

// Cada modelo depois dos que ele usa.
const usados = nome => {
  const refs = new Set();
  const anda = n => {
    if (Array.isArray(n)) n.forEach(anda);
    else if (n && typeof n === "object") {
      if (n.$ref) refs.add(nomeDoRef(n.$ref));
      Object.values(n).forEach(anda);
    }
  };
  anda(defs[nome]);
  refs.delete(nome);
  return refs;
};
const ordem = [];
const visto = new Set();
const visitar = (nome, caminho = new Set()) => {
  if (visto.has(nome)) return;
  if (caminho.has(nome)) throw new Error(`o contrato tem um ciclo em ${nome}`);
  caminho.add(nome);
  for (const outro of usados(nome)) visitar(outro, caminho);
  caminho.delete(nome);
  visto.add(nome);
  ordem.push(nome);
};
for (const nome of Object.keys(defs).sort()) visitar(nome);

const saida = [
  "/* Gerado de saida/contrato.py (ferramentas/contrato.py + npm run contrato). Nao edite. */",
  "",
  'import { z } from "zod/mini";',
  "",
  ...ordem.map(nome => `export const ${nome} = ${zod(defs[nome])};\n`),
];
writeFileSync("src/api/contrato.zod.ts", saida.join("\n"));
console.log(`contrato.zod.ts: ${ordem.length} modelos`);
