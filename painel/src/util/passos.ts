// Cada condicao de uma selecao como um passo do bilhete, do jeito que um
// site de apostas mostra: a linha em destaque ("Menos de 4.5") e o mercado
// embaixo ("Total de gols"). Sai da chave (modelo/gols e
// escanteios_e_cartoes.MERCADOS_DOS_EXTRAS), com os nomes dos times.

export interface Passo {
  chave: string;
  linha: string;
  mercado: string;
  // Para mostrar a contagem ao vivo ao lado: a familia do numero e de quem.
  familia?: string;
  quem?: "total" | "casa" | "fora";
  // O numero que decide a linha: "Mais de 5.5" bate no 6o; "Menos de 3.5"
  // cai no 4o. `mais` diz o sentido.
  alvo?: number;
  mais?: boolean;
}

const GOLS: Record<string, [string, string]> = {
  over_0_5: ["Mais de 0.5", "Total de gols"],
  over_1_5: ["Mais de 1.5", "Total de gols"],
  over_2_5: ["Mais de 2.5", "Total de gols"],
  over_3_5: ["Mais de 3.5", "Total de gols"],
  over_4_5: ["Mais de 4.5", "Total de gols"],
  under_1_5: ["Menos de 1.5", "Total de gols"],
  under_2_5: ["Menos de 2.5", "Total de gols"],
  under_3_5: ["Menos de 3.5", "Total de gols"],
  under_4_5: ["Menos de 4.5", "Total de gols"],
  total_2_or_3: ["2 ou 3 gols", "Total de gols"],
  btts: ["Sim", "Ambas marcam"],
  btts_nao: ["Não", "Ambas marcam"],
  home_win: ["{casa}", "Resultado final"],
  draw: ["Empate", "Resultado final"],
  away_win: ["{fora}", "Resultado final"],
  draw_with_goals: ["Empate com gols", "Resultado final"],
  home_or_draw: ["{casa} ou empate", "Chance dupla"],
  draw_or_away: ["{fora} ou empate", "Chance dupla"],
  no_draw: ["{casa} ou {fora}", "Chance dupla"],
  home_win_by_2: ["{casa} por 2 ou mais", "Margem de vitória"],
  away_win_by_2: ["{fora} por 2 ou mais", "Margem de vitória"],
  home_win_by_1: ["{casa} por 1 gol", "Margem de vitória"],
  away_win_by_1: ["{fora} por 1 gol", "Margem de vitória"],
  decided_by_1: ["Qualquer time por 1 gol", "Margem de vitória"],
  home_not_lose_by_2: ["{casa} +1.5", "Handicap"],
  away_not_lose_by_2: ["{fora} +1.5", "Handicap"],
  home_scores: ["{casa} marca", "Gols do time"],
  away_scores: ["{fora} marca", "Gols do time"],
  home_clean_sheet: ["{fora} não marca", "Gols do time"],
  away_clean_sheet: ["{casa} não marca", "Gols do time"],
  home_over_1_5: ["{casa}: mais de 1.5", "Gols do time"],
  away_over_1_5: ["{fora}: mais de 1.5", "Gols do time"],
  home_over_2_5: ["{casa}: mais de 2.5", "Gols do time"],
  away_over_2_5: ["{fora}: mais de 2.5", "Gols do time"],
  home_under_1_5: ["{casa}: menos de 1.5", "Gols do time"],
  away_under_1_5: ["{fora}: menos de 1.5", "Gols do time"],
  ht_over_0_5: ["Mais de 0.5", "Gols no 1º tempo"],
  ht_over_1_5: ["Mais de 1.5", "Gols no 1º tempo"],
  ht_under_0_5: ["Menos de 0.5", "Gols no 1º tempo"],
  sh_over_0_5: ["Mais de 0.5", "Gols no 2º tempo"],
  sh_over_1_5: ["Mais de 1.5", "Gols no 2º tempo"],
  gol_nos_dois_tempos: ["Sim", "Gol nos dois tempos"],
};

const FAMILIAS: Record<string, string> = {
  cartoes: "Cartões amarelos",
  escanteios: "Escanteios",
  chutes_no_gol: "Chutes no gol",
  chutes: "Chutes",
  faltas: "Faltas",
  defesas: "Defesas do goleiro",
};
const PADRAO =
  /^(cartoes|escanteios|chutes_no_gol|chutes|faltas|defesas)(?:_(casa|fora))?_(over|under)_(\d+)_5$/;

export function passo(chave: string, casa: string, fora: string): Passo {
  const nomes = (t: string) => t.replace("{casa}", casa).replace("{fora}", fora);
  const gol = GOLS[chave];
  if (gol) return { chave, linha: nomes(gol[0]), mercado: gol[1] };
  const m = PADRAO.exec(chave);
  if (m) {
    const [, familia = "", lado, sentido, inteiro] = m;
    const quem = (lado as "casa" | "fora" | undefined) ?? "total";
    const linha = `${sentido === "over" ? "Mais de" : "Menos de"} ${inteiro}.5`;
    const time = quem === "casa" ? casa : quem === "fora" ? fora : null;
    // Defesas sao de um goleiro: "Goleiro do Criciuma: mais de 2.5". O total
    // dos dois (so em bilhetes antigos) diz que e dos dois.
    if (familia === "defesas") {
      return {
        chave,
        linha: time ? `Goleiro do ${time}: ${linha.toLowerCase()}` : linha,
        mercado: time ? "Defesas do goleiro" : "Defesas dos dois goleiros",
        familia,
        quem,
        alvo: Number(inteiro) + 1,
        mais: sentido === "over",
      };
    }
    return {
      chave,
      linha: time ? `${time}: ${linha.toLowerCase()}` : linha,
      mercado: FAMILIAS[familia] ?? familia,
      familia,
      quem,
      alvo: Number(inteiro) + 1,
      mais: sentido === "over",
    };
  }
  return { chave, linha: chave, mercado: "" };
}

/** Os passos de uma selecao (a chave composta "a+b" vira um passo por parte). */
export function passos(chave: string, casa: string, fora: string): Passo[] {
  return chave.split("+").map(c => passo(c, casa, fora));
}
