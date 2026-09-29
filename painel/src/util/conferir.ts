// A conferencia provisoria das selecoes dos bilhetes, com o jogo rolando.
//
// A oficial e a do pipeline (modelo/bilhetes.py, pela tabela mercados), de 2
// em 2 horas. Esta usa o mesmo retrato da aba Ao vivo (placar, fase e os
// numeros do FotMob) para dizer, na hora, se cada selecao ja bateu, ja caiu
// ou como esta. As regras sao as mesmas do Python (modelo/gols/conferencia.py,
// modelo/gols/do_placar.py e escanteios_e_cartoes.MERCADOS_DOS_EXTRAS).

import type { JogoAoVivo } from "../api/tipos";

// "bateu" e "caiu" sao definitivos (jogo acabou, ou o que ja aconteceu nao
// desacontece: gol feito, linha de "mais de" passada, linha de "no maximo"
// estourada). "batendo" e "faltando" mudam com o jogo.
export type Estado = "bateu" | "caiu" | "batendo" | "faltando" | "sem_dado";

export interface Avaliacao {
  estado: Estado;
  texto: string;
}

type Placar = [number, number];

// O que so o fim do jogo decide (o placar pode mudar), e o que ja fica
// decidido no meio: "sempre" = uma vez verdadeiro, nao volta; "nunca" = uma
// vez falso, nao volta.
type Monotono = "sempre" | "nunca" | null;

const DE_GOL: Record<string, [(c: number, f: number) => boolean, Monotono]> = {
  over_0_5: [(c, f) => c + f >= 1, "sempre"],
  over_1_5: [(c, f) => c + f >= 2, "sempre"],
  over_2_5: [(c, f) => c + f >= 3, "sempre"],
  over_3_5: [(c, f) => c + f >= 4, "sempre"],
  over_4_5: [(c, f) => c + f >= 5, "sempre"],
  under_1_5: [(c, f) => c + f <= 1, "nunca"],
  under_2_5: [(c, f) => c + f <= 2, "nunca"],
  under_3_5: [(c, f) => c + f <= 3, "nunca"],
  under_4_5: [(c, f) => c + f <= 4, "nunca"],
  btts: [(c, f) => c >= 1 && f >= 1, "sempre"],
  btts_nao: [(c, f) => c === 0 || f === 0, "nunca"],
  home_scores: [c => c >= 1, "sempre"],
  away_scores: [(_c, f) => f >= 1, "sempre"],
  home_clean_sheet: [(_c, f) => f === 0, "nunca"],
  away_clean_sheet: [c => c === 0, "nunca"],
  home_win: [(c, f) => c > f, null],
  draw: [(c, f) => c === f, null],
  away_win: [(c, f) => c < f, null],
  home_or_draw: [(c, f) => c >= f, null],
  no_draw: [(c, f) => c !== f, null],
  draw_or_away: [(c, f) => c <= f, null],
  home_win_by_2: [(c, f) => c - f >= 2, null],
  away_win_by_2: [(c, f) => f - c >= 2, null],
  home_win_by_1: [(c, f) => c - f === 1, null],
  away_win_by_1: [(c, f) => f - c === 1, null],
  home_not_lose_by_2: [(c, f) => f - c <= 1, null],
  away_not_lose_by_2: [(c, f) => c - f <= 1, null],
  decided_by_1: [(c, f) => Math.abs(c - f) === 1, null],
  home_over_1_5: [c => c >= 2, "sempre"],
  away_over_1_5: [(_c, f) => f >= 2, "sempre"],
  home_over_2_5: [c => c >= 3, "sempre"],
  away_over_2_5: [(_c, f) => f >= 3, "sempre"],
  home_under_1_5: [c => c <= 1, "nunca"],
  away_under_1_5: [(_c, f) => f <= 1, "nunca"],
  total_2_or_3: [(c, f) => c + f >= 2 && c + f <= 3, null],
  draw_with_goals: [(c, f) => c === f && c >= 1, null],
};

// Os de cada tempo (modelo/gols/conferencia.py, _com_ht): pelos gols do 1o
// tempo (o placar do intervalo, ou o de agora com o 1o tempo rolando) e os
// do 2o (o de agora menos o do intervalo).
const DE_TEMPO: Record<
  string,
  [(primeiro: number, segundo: number) => boolean, "1t" | "2t" | "os dois"]
> = {
  ht_over_0_5: [p => p >= 1, "1t"],
  ht_over_1_5: [p => p >= 2, "1t"],
  ht_under_0_5: [p => p === 0, "1t"],
  sh_over_0_5: [(_p, s) => s >= 1, "2t"],
  sh_over_1_5: [(_p, s) => s >= 2, "2t"],
  gol_nos_dois_tempos: [(p, s) => p >= 1 && s >= 1, "os dois"],
};

// Os gols do 1o tempo pelos lances do FotMob (o minuto de cada gol), quando
// o placar do intervalo nao veio - o servidor so o registra se estava
// acompanhando o jogo no intervalo (27/09/2026: o Render dormindo deixou um
// "menos de 0.5 no 1o tempo" em "em jogo" com o jogo em 1x2). So vale se os
// lances tem todos os gols do placar: senao a lista pode estar incompleta.
function golsDoPrimeiroTempo(jogo: JogoAoVivo): number | null {
  const gols = (jogo.lances ?? []).filter(l => l.tipo.startsWith("gol"));
  if (gols.length !== jogo.placar[0] + jogo.placar[1]) return null;
  return gols.filter(l => parseInt(l.minuto, 10) <= 45).length;
}

function porTempo(chave: string, jogo: JogoAoVivo): Avaliacao | null {
  const regra = DE_TEMPO[chave];
  if (!regra) return null;
  const [condicao, tempo] = regra;
  const total = jogo.placar[0] + jogo.placar[1];
  const intervalo = jogo.placar_1t
    ? jogo.placar_1t[0] + jogo.placar_1t[1]
    : jogo.fase !== "1t"
      ? golsDoPrimeiroTempo(jogo)
      : null;
  if (intervalo === null) {
    // Sem o placar do intervalo so da para dizer algo com o 1o tempo rolando.
    if (jogo.fase !== "1t") return { estado: "sem_dado", texto: "sem o placar do intervalo" };
    if (tempo !== "1t") return { estado: "faltando", texto: "o 2º tempo nem começou" };
    const agora = condicao(total, 0);
    if (agora && chave !== "ht_under_0_5") return { estado: "bateu", texto: "já bateu" };
    if (!agora && chave === "ht_under_0_5") return { estado: "caiu", texto: "já caiu" };
    return agora
      ? { estado: "batendo", texto: "batendo agora" }
      : { estado: "faltando", texto: "falta gol no 1º tempo" };
  }
  const segundo = total - intervalo;
  const agora = condicao(intervalo, segundo);
  // O 1o tempo ja acabou: o dele esta decidido; o resto, so gol a mais.
  if (tempo === "1t" || acabou(jogo))
    return agora ? { estado: "bateu", texto: "bateu" } : { estado: "caiu", texto: "não bateu" };
  if (tempo === "os dois" && intervalo === 0)
    return { estado: "caiu", texto: "sem gol no 1º tempo" };
  return agora
    ? { estado: "bateu", texto: "já bateu" }
    : { estado: "faltando", texto: "falta gol no 2º tempo" };
}

// Familia da chave -> onde o numero mora no retrato do ao vivo.
const EXTRAS: Record<string, string> = {
  cartoes: "amarelos",
  escanteios: "escanteios",
  chutes_no_gol: "chutes_no_gol",
  chutes: "chutes",
  faltas: "faltas",
  defesas: "defesas",
};
const PADRAO_EXTRA =
  /^(cartoes|escanteios|chutes_no_gol|chutes|faltas|defesas)(?:_(casa|fora))?_(over|under)_(\d+)_5$/;

const RODANDO = new Set(["1t", "intervalo", "2t"]);

function acabou(jogo: JogoAoVivo) {
  return jogo.fase === "fim";
}

// Os amarelos pelos lances, quando ha lances: em algumas ligas a estatistica
// do FotMob vem zerada com cartao na linha do tempo (o pipeline tambem conta
// pelos lances).
export function contagem(jogo: JogoAoVivo, familia: string): Placar | null {
  if (familia === "cartoes" && jogo.lances?.length) {
    const lados = ["casa", "fora"] as const;
    return lados.map(
      l => jogo.lances!.filter(x => x.tipo === "amarelo" && x.lado === l).length,
    ) as Placar;
  }
  const par = jogo.estatisticas?.[EXTRAS[familia] as keyof NonNullable<JogoAoVivo["estatisticas"]>];
  return par ? [Number(par[0]), Number(par[1])] : null;
}

export function umaParte(chave: string, jogo: JogoAoVivo): Avaliacao {
  const fim = acabou(jogo);
  const regra = DE_GOL[chave];
  if (regra) {
    const [condicao, monotono] = regra;
    const agora = condicao(jogo.placar[0], jogo.placar[1]);
    if (fim)
      return agora ? { estado: "bateu", texto: "bateu" } : { estado: "caiu", texto: "não bateu" };
    if (agora && monotono === "sempre") return { estado: "bateu", texto: "já bateu" };
    if (!agora && monotono === "nunca") return { estado: "caiu", texto: "já caiu" };
    return agora
      ? { estado: "batendo", texto: "batendo agora" }
      : { estado: "faltando", texto: "não está batendo agora" };
  }
  const doTempo = porTempo(chave, jogo);
  if (doTempo) return doTempo;
  const m = PADRAO_EXTRA.exec(chave);
  if (!m) return { estado: "sem_dado", texto: "" };
  const [, familia = "", quem, lado, inteiro] = m;
  const linha = Number(inteiro) + 0.5;
  const par = contagem(jogo, familia);
  if (!par) return { estado: "sem_dado", texto: "sem o número ao vivo" };
  const valor = quem === "casa" ? par[0] : quem === "fora" ? par[1] : par[0] + par[1];
  if (lado === "over") {
    if (valor > linha) return { estado: "bateu", texto: fim ? "bateu" : "já bateu" };
    if (fim) return { estado: "caiu", texto: `não bateu (${valor})` };
    return { estado: "faltando", texto: `${valor} até agora, falta ${Math.ceil(linha - valor)}` };
  }
  if (valor > linha)
    return { estado: "caiu", texto: fim ? `não bateu (${valor})` : `já caiu (${valor})` };
  if (fim) return { estado: "bateu", texto: "bateu" };
  return { estado: "batendo", texto: `${valor} até agora, dentro` };
}

/**
 * Como a selecao esta com o jogo `jogo` (do retrato do ao vivo). Composta
 * ("home_win+over_2_5"): cai se uma parte caiu, bate se todas bateram.
 */
export function avaliar(chave: string, jogo: JogoAoVivo): Avaliacao | null {
  if (jogo.fase === "antes" || jogo.fase === "adiado") return null;
  const partes = chave.split("+").map(p => umaParte(p, jogo));
  if (partes.some(p => p.estado === "sem_dado")) {
    // Sem o numero ao vivo, so da para dizer algo se outra parte ja caiu.
    return partes.find(p => p.estado === "caiu") ?? null;
  }
  const caiu = partes.find(p => p.estado === "caiu");
  if (caiu) return partes.length > 1 ? { estado: "caiu", texto: `caiu: ${caiu.texto}` } : caiu;
  if (partes.every(p => p.estado === "bateu")) {
    return { estado: "bateu", texto: acabou(jogo) ? "bateu" : "já bateu" };
  }
  if (partes.length === 1) return partes[0] ?? null;
  const faltam = partes.filter(p => p.estado !== "bateu" && p.estado !== "batendo").length;
  return faltam
    ? { estado: "faltando", texto: `${partes.length - faltam} de ${partes.length} partes batendo` }
    : { estado: "batendo", texto: "todas as partes batendo agora" };
}

export function rolando(jogo: JogoAoVivo) {
  return RODANDO.has(jogo.fase);
}
