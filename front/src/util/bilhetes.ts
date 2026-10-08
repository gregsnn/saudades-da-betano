// O que a tela faz com os bilhetes: escolher, ordenar e contar. O que cada
// bilhete e - o selo (forma e nivel), o resultado, a fase, quando se
// decidiu - vem pronto do servidor (modelo/bilhetes/agora.py): no
// bilhetes.json, o de quando o pipeline rodou; no /api/ao-vivo, o de agora
// dos que ainda aguardam. Ate 29/09/2026 esta conta morava aqui, copiada.

import type { Avaliacao, Bilhete, EstadoDoBilhete, JogoAoVivo, Passo, Selecao } from "../api/tipos";

// id do bilhete -> o estado de agora (AoVivo.bilhetes).
export type EstadosAoVivo = Record<string, EstadoDoBilhete>;

export type Nivel = Bilhete["nivel"];
export type Forma = Bilhete["forma"];
export type FaseDoBilhete = EstadoDoBilhete["fase"];
export type Resultado = EstadoDoBilhete["resultado"];

// As opcoes dos filtros, na ordem da escada.
export const NIVEIS: Nivel[] = ["barbada", "equilibrada", "zebra", "bingo"];
export const FORMAS: Forma[] = ["simples", "múltipla", "ao vivo"];

export function estadoDe(b: Bilhete, aoVivo: EstadosAoVivo): EstadoDoBilhete {
  return aoVivo[b.id] ?? b.estado;
}

// O estado de cada passo: a conferencia oficial da selecao, quando ja veio;
// senao, a provisoria pelo ao vivo; senao, esperando.
// (A provisoria vem pronta do servidor: jogo.conferencia.)
export type EstadoDoPasso = Avaliacao["estado"] | "esperando" | "anulada";

export function estadoDoPasso(s: Selecao, p: Passo, jogo?: JogoAoVivo): EstadoDoPasso {
  if (s.situacao === "anulada") return "anulada";
  if (s.situacao === "bateu") return "bateu";
  // Cancelado ou adiado no ao vivo: antes da conferencia oficial ja nao vale.
  if (jogo?.fase === "adiado") return "anulada";
  const av = jogo?.conferencia[p.chave];
  if (av) return av.estado;
  return s.situacao === "nao_bateu" ? "caiu" : "esperando";
}

// Quanto o bilhete em jogo ja andou, para a linha da lista (07/10/2026: ela
// dizia so "Em jogo", 29 vezes). Os passos que ja bateram de quantos valem;
// com um passo so, a conta ao vivo que vem do servidor ("2 ate agora, falta
// 1"); com um jogo so, o minuto e o placar.
export function andamento(b: Bilhete, jogos: Map<number, JogoAoVivo>) {
  const passos = b.selecoes.flatMap(s => s.passos.map(p => ({ s, p })));
  let feitos = 0;
  let total = 0;
  for (const { s, p } of passos) {
    const e = estadoDoPasso(s, p, jogos.get(s.fixture_id));
    if (e === "anulada") continue;
    total += 1;
    if (e === "bateu") feitos += 1;
  }
  const unico = passos.length === 1 ? passos[0] : undefined;
  const conta = unico
    ? (jogos.get(unico.s.fixture_id)?.conferencia[unico.p.chave]?.texto ?? null)
    : null;
  const jogo = b.selecoes.length === 1 ? jogos.get(b.selecoes[0]!.fixture_id) : undefined;
  const relogio =
    jogo && jogo.fase !== "antes" ? `${jogo.minuto} · ${jogo.placar[0]}x${jogo.placar[1]}` : null;
  return { feitos, total, conta, relogio };
}

// O passo com os nomes dos times ({casa} e {fora}, no que vem do servidor).
export function comNomes(p: Passo, casa: string, fora: string): Passo {
  return { ...p, linha: p.linha.replace("{casa}", casa).replace("{fora}", fora) };
}

const inicios = (b: Bilhete) => b.selecoes.map(s => Date.parse(s.inicio));

// A ordem de cada secao (o mosaico preenche da esquerda para a direita, os
// primeiros ficam na faixa de cima):
//   * rolando: os ao vivo primeiro (decidem em minutos), o montado por
//     ultimo em cima; depois o jogo que comecou por ultimo;
//   * decididos: os que bateram antes dos que cairam e, em cada grupo, o
//     que se decidiu por ultimo primeiro;
//   * esperando: o proximo a comecar primeiro.
export function ordemDaSecao(fase: FaseDoBilhete, aoVivo: EstadosAoVivo) {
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
    const ex = estadoDe(x, aoVivo);
    const ey = estadoDe(y, aoVivo);
    const caiu = (e: EstadoDoBilhete) => (e.resultado === "caiu" ? 1 : 0);
    return (
      caiu(ex) - caiu(ey) ||
      (ey.decidido_em ?? "").localeCompare(ex.decidido_em ?? "") ||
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

export function passaNoFiltro(b: Bilhete, f: Filtro, aoVivo: EstadosAoVivo) {
  if (b.dia !== f.dia) return false;
  if (f.forma === "manual" ? b.origem !== "manual" : f.forma !== "todas" && b.forma !== f.forma) {
    return false;
  }
  if (f.nivel !== "todos" && b.nivel !== f.nivel) return false;
  return f.resultado === "todos" || estadoDe(b, aoVivo).resultado === f.resultado;
}

// O placar do dia: quantos bateram, cairam, estao em jogo e a comecar, e o
// dinheiro da banca dos que ja se decidiram (apostado e voltou, oficial ou
// provisorio). Ate 30/09/2026 eram os pontos (10 por bilhete), e a conta nao
// batia com a aposta de verdade do card.
export function resumoDoDia(lista: Bilhete[], aoVivo: EstadosAoVivo) {
  const contagem: Record<Resultado, number> = {
    bateu: 0,
    caiu: 0,
    anulado: 0,
    rolando: 0,
    esperando: 0,
  };
  let colocado = 0,
    voltou = 0;
  for (const b of lista) {
    const r = estadoDe(b, aoVivo).resultado;
    contagem[r] += 1;
    if (r === "bateu" || r === "caiu") {
      const aposta = b.aposta ?? 0;
      colocado += aposta;
      voltou += r === "bateu" && b.chance ? aposta / b.chance : 0;
    }
  }
  return { ...contagem, total: lista.length, colocado, voltou };
}
