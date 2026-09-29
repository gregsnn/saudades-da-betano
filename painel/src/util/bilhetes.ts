// O que a tela sabe dizer de um bilhete, sem desenhar nada: o selo (forma e
// nivel), em que pe ele esta agora (com o ao vivo por cima da conferencia
// oficial), quando se decidiu e a ordem de cada secao. O card, a aba e o
// resumo do dia usam as mesmas funcoes - o numero do resumo e sempre o que
// os cards mostram.

import type { Bilhete, JogoAoVivo, Selecao } from "../api/tipos";
import { avaliar } from "./conferir";

export type JogosAoVivo = Map<number, JogoAoVivo>;

// A escada dos nomes (modelo/bilhetes.NIVEIS): barbada 60%+, equilibrada
// 40% a 60%, zebra 15% a 40%, bingo abaixo de 15%.
export const NIVEIS = ["barbada", "equilibrada", "zebra", "bingo"] as const;
export type Nivel = (typeof NIVEIS)[number];

export function nivelDe(chance: number | null | undefined): Nivel {
  chance ??= 0;
  if (chance >= 0.6) return "barbada";
  if (chance >= 0.4) return "equilibrada";
  if (chance >= 0.15) return "zebra";
  return "bingo";
}

export const FORMAS = ["simples", "múltipla", "ao vivo"] as const;
export type Forma = (typeof FORMAS)[number];

const FORMA_DO_TIPO: Record<NonNullable<Bilhete["tipo"]>, Forma> = {
  simples: "simples",
  segura: "múltipla",
  arriscada: "múltipla",
  ao_vivo: "ao vivo",
};

export function formaDe(b: Bilhete): Forma {
  return b.tipo ? FORMA_DO_TIPO[b.tipo] : b.selecoes.length > 1 ? "múltipla" : "simples";
}

// Ainda sem conferencia oficial: ja caiu ou ja bateu pelo ao vivo?
export function situacaoProvisoria(b: Bilhete, jogos: JogosAoVivo): "bateu" | "caiu" | null {
  if (b.situacao !== "aguardando") return null;
  const estados = b.selecoes.map(s => {
    if (s.situacao === "anulada" || s.situacao === "bateu") return "bateu";
    if (s.situacao === "nao_bateu") return "caiu";
    const jogo = jogos.get(s.fixture_id);
    return (jogo && avaliar(s.chave, jogo)?.estado) ?? "esperando";
  });
  if (estados.includes("caiu")) return "caiu";
  if (estados.every(e => e === "bateu")) return "bateu";
  return null;
}

// Em que pe o bilhete esta: decidido (oficial, ou provisorio pelo ao vivo),
// rolando (algum jogo ja comecou) ou esperando (nenhum comecou). Sem o jogo
// no ao vivo, vale o horario marcado.
export type FaseDoBilhete = "decidido" | "rolando" | "esperando";

export function faseDoBilhete(b: Bilhete, jogos: JogosAoVivo, agora = Date.now()): FaseDoBilhete {
  if (b.situacao !== "aguardando" || situacaoProvisoria(b, jogos)) return "decidido";
  const comecou = b.selecoes.some(s => {
    const jogo = jogos.get(s.fixture_id);
    return jogo ? jogo.fase !== "antes" : Date.parse(s.inicio) <= agora;
  });
  return comecou ? "rolando" : "esperando";
}

// O resultado de cada bilhete, como a tela conta: bateu e caiu (oficial ou
// provisorio), em jogo e a comecar. Anulado conta como bateu (devolve).
export type Resultado = "bateu" | "caiu" | "rolando" | "esperando";

export function resultadoDe(b: Bilhete, jogos: JogosAoVivo, agora = Date.now()): Resultado {
  if (b.situacao === "bateu" || b.situacao === "anulado") return "bateu";
  if (b.situacao === "nao_bateu") return "caiu";
  const provisorio = situacaoProvisoria(b, jogos);
  if (provisorio) return provisorio;
  return faseDoBilhete(b, jogos, agora) === "rolando" ? "rolando" : "esperando";
}

// Quando o bilhete se decidiu (aproximado pelo horario dos jogos): se caiu,
// o inicio do primeiro jogo que o derrubou; se bateu, o do ultimo jogo.
export function quandoSeDecidiu(b: Bilhete, jogos: JogosAoVivo) {
  const inicios = (lista: Selecao[]) => lista.map(s => Date.parse(s.inicio));
  const caidas = b.selecoes.filter(s => {
    if (s.situacao === "nao_bateu") return true;
    const jogo = jogos.get(s.fixture_id);
    return !!jogo && avaliar(s.chave, jogo)?.estado === "caiu";
  });
  return caidas.length ? Math.min(...inicios(caidas)) : Math.max(...inicios(b.selecoes));
}

const inicios = (b: Bilhete) => b.selecoes.map(s => Date.parse(s.inicio));

// A ordem de cada secao (o mosaico preenche da esquerda para a direita, os
// primeiros ficam na faixa de cima):
//   * rolando: os ao vivo primeiro (decidem em minutos), o montado por
//     ultimo em cima; depois o jogo que comecou por ultimo;
//   * decididos: os que bateram antes dos que cairam e, em cada grupo, o
//     que se decidiu por ultimo primeiro;
//   * esperando: o proximo a comecar primeiro.
export function ordemDaSecao(fase: FaseDoBilhete, jogos: JogosAoVivo) {
  return (x: Bilhete, y: Bilhete) => {
    if (fase === "esperando") return Math.min(...inicios(x)) - Math.min(...inicios(y));
    if (fase === "rolando") {
      const vivo = (b: Bilhete) => (b.tipo === "ao_vivo" ? 0 : 1);
      return (
        vivo(x) - vivo(y) ||
        (vivo(x) === 0 ? y.criado_em.localeCompare(x.criado_em) : 0) ||
        Math.max(...inicios(y)) - Math.max(...inicios(x))
      );
    }
    const caiu = (b: Bilhete) => (resultadoDe(b, jogos) === "caiu" ? 1 : 0);
    return (
      caiu(x) - caiu(y) ||
      quandoSeDecidiu(y, jogos) - quandoSeDecidiu(x, jogos) ||
      y.criado_em.localeCompare(x.criado_em)
    );
  };
}

// Os filtros da aba: dia, forma (ou "a mao"), nivel e resultado.
export type Filtro = {
  dia: string;
  forma: Forma | "manual" | "todas";
  nivel: Nivel | "todos";
  resultado: Resultado | "todos";
};

export function passaNoFiltro(b: Bilhete, f: Filtro, jogos: JogosAoVivo) {
  if (b.dia !== f.dia) return false;
  if (
    f.forma === "manual" ? b.origem !== "manual" : f.forma !== "todas" && formaDe(b) !== f.forma
  ) {
    return false;
  }
  if (f.nivel !== "todos" && nivelDe(b.chance) !== f.nivel) return false;
  return f.resultado === "todos" || resultadoDe(b, jogos) === f.resultado;
}

// O placar do dia: quantos bateram, cairam, estao em jogo e a comecar, e os
// pontos dos que ja se decidiram (colocado e voltou, oficial ou provisorio).
export function resumoDoDia(lista: Bilhete[], jogos: JogosAoVivo) {
  const contagem: Record<Resultado, number> = { bateu: 0, caiu: 0, rolando: 0, esperando: 0 };
  let colocado = 0,
    voltou = 0;
  for (const b of lista) {
    const r = resultadoDe(b, jogos);
    contagem[r] += 1;
    if (r === "bateu" || r === "caiu") {
      colocado += b.valor;
      voltou += r === "bateu" && b.chance ? b.valor / b.chance : 0;
    }
  }
  return { ...contagem, total: lista.length, colocado, voltou };
}
