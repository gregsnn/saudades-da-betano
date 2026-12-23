// Os campeonatos no menu: o nome curto de cada um e a regiao em que ele
// entra na arvore. A chave e o nome completo que o pipeline usa em todos os
// arquivos ("Campeonato Brasileiro Série A"), que bate entre Jogos, Ja
// aconteceram, Revisao e Ao vivo.

import { normalizar } from "./numeros";

export const REGIOES = [
  "Brasil",
  "América do Sul",
  "América do Norte",
  "Copas europeias",
  "Europa",
  "Ásia e Golfo",
  "África",
  "Oceania",
  "Seleções",
  "Outros",
] as const;
export type Regiao = (typeof REGIOES)[number];

// Nomes curtos que a fonte nao da pronto (os de jogos.json vem do proprio
// pipeline, em league_curto; estes cobrem os campeonatos que so aparecem
// em Ja aconteceram e Revisao).
const CURTOS: Record<string, string> = {
  "Campeonato Brasileiro Série A": "Brasileirão Série A",
  "Brasileirão Série B": "Brasileirão Série B",
  "FIFA World Cup": "Copa do Mundo",
  "European Championship": "Eurocopa",
  "UEFA Champions League": "Champions League",
  "Primera Division": "La Liga",
  "Copa Libertadores": "Libertadores",
};

export function nomeCurto(liga: string, curtoDaFonte?: string) {
  return CURTOS[liga] ?? curtoDaFonte ?? liga;
}

const REGRAS: [RegExp, Regiao][] = [
  [/selec|nacoes|eliminatorias|amistosos|copa america|world cup|european championship/, "Seleções"],
  [
    /\bafc champions|saudit|catarian|emirados|iranian|uzbeque|iraquian|chines|japones|sul-coreano|tailandes|vietnamit|malaio|indonesi|indian|singapur|kuwait/,
    "Ásia e Golfo",
  ],
  [
    /\bcaf champions|egipci|marroquin|argelin|tunisian|sul-african|tanzanian|nigerian|ganes/,
    "África",
  ],
  [/australian|ofc pro/, "Oceania"],
  // "champions league", e nao "champions": a Championship inglesa e liga.
  [/champions league|europa league|conference/, "Copas europeias"],
  [/brasil/, "Brasil"],
  [
    /argentin|urugua|colombi|chilen|paragua|equatorian|peruan|bolivian|venezuelan|libertadores|sul-americana/,
    "América do Sul",
  ],
  [
    /\bmls\b|mexican|concacaf champions|canadens|costarriquenh|guatemalte|hondurenh|panamenh/,
    "América do Norte",
  ],
  [
    /premier|championship|divisao|primera|serie a|bundesliga|ligue|eredivisie|primeira|belga|escoces|grego|turco|dinamarques|tcheco|norueg|austriac|suico|polones|croata|ucranian|servio|romeno|hungaro|israel|sueco|eslovac|esloven|cipriot|bulgar|azerbaij|armeni|finland|georgian|cazaque|letao|lituan|albanes|bosnio|copa da|copa do rei|taca d/,
    "Europa",
  ],
];

export function regiao(liga: string): Regiao {
  const nome = normalizar(liga);
  return REGRAS.find(([padrao]) => padrao.test(nome))?.[1] ?? "Outros";
}

// "Campeonato Brasileiro Série A" -> "campeonato-brasileiro-serie-a": o que
// vai no endereco (#jogos/campeonato-brasileiro-serie-a).
export function slug(liga: string) {
  return normalizar(liga)
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
}

export interface ItemDoMenu {
  liga: string;
  curto: string;
  n: number;
  aoVivo?: boolean;
}

// Os campeonatos de uma aba, agrupados por regiao na ordem de REGIOES e,
// dentro de cada uma, por nome.
export function agrupar(itens: ItemDoMenu[]) {
  const grupos = new Map<Regiao, ItemDoMenu[]>();
  for (const item of itens) {
    const r = regiao(item.liga);
    grupos.set(r, [...(grupos.get(r) ?? []), item]);
  }
  return REGIOES.filter(r => grupos.has(r)).map(r => ({
    regiao: r,
    itens: grupos.get(r)!.sort((a, b) => a.curto.localeCompare(b.curto)),
  }));
}
