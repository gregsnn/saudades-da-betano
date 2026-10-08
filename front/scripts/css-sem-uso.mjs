// Classe de CSS module que nenhum componente usa (o knip so ve TS). Para cada
// .module.css de src/, lista as classes que nao aparecem em nenhum .ts/.tsx
// como `algo.classe` ou `algo["classe"]`. Sai com codigo 1 se sobrar alguma.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

function arquivos(pasta, fim) {
  return readdirSync(pasta, { withFileTypes: true }).flatMap(e => {
    const caminho = join(pasta, e.name);
    if (e.isDirectory()) return arquivos(caminho, fim);
    return e.name.endsWith(fim) ? [caminho] : [];
  });
}

const codigo = arquivos("src", ".tsx")
  .concat(arquivos("src", ".ts"))
  .map(a => readFileSync(a, "utf8"))
  .join("\n");

function usada(nome) {
  const ponto = new RegExp(`\\.${nome}\\b`);
  const colchete = new RegExp(`\\[["'\`]${nome}["'\`]\\]`);
  // Classe escolhida na hora (`css[estado]`): vale o nome como texto no codigo.
  const texto = new RegExp(`["'\`]${nome}["'\`]`);
  return ponto.test(codigo) || colchete.test(codigo) || texto.test(codigo);
}

let sobras = 0;
for (const css of arquivos("src", ".module.css")) {
  // Sem comentario e sem o que vai dentro de url(...) (um SVG embutido tem pontos).
  const texto = readFileSync(css, "utf8")
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/url\((["'])[\s\S]*?\1\)/g, "");
  const classes = new Set([...texto.matchAll(/\.([a-zA-Z_][\w-]*)/g)].map(m => m[1]));
  for (const classe of classes) {
    // O vite.config.ts usa localsConvention "dashesOnly": `bt-jogo` vira `btJogo`.
    const camel = classe.replace(/-(\w)/g, (_, c) => c.toUpperCase());
    if (!usada(classe) && !usada(camel)) {
      console.log(`${css}: .${classe}`);
      sobras += 1;
    }
  }
}
if (sobras) console.log(`\n${sobras} classe(s) de CSS sem uso.`);
process.exit(sobras ? 1 : 0);
