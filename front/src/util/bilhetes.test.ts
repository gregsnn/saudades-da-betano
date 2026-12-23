import { expect, test } from "vitest";
import type { Avaliacao, Bilhete, EstadoDoBilhete, JogoAoVivo } from "../api/tipos";
import {
  andamento,
  diaDeAbertura,
  diaEmBrasilia,
  type Filtro,
  ordemDaSecao,
  passaNoFiltro,
  resumoDoDia,
  rotuloDoDia,
} from "./bilhetes";

// O selo, o resultado e a fase vem prontos do servidor (tests/test_bilhete_
// agora.py confere a conta); aqui, o que a tela faz com eles.
const sem = {};
const RESULTADO_DA_SITUACAO: Record<Bilhete["situacao"], EstadoDoBilhete["resultado"]> = {
  bateu: "bateu",
  anulado: "bateu",
  nao_bateu: "caiu",
  aguardando: "esperando",
};

function bilhete(parcial: Partial<Bilhete>): Bilhete {
  const situacao = parcial.situacao ?? "aguardando";
  const inicio = parcial.selecoes?.[0]?.inicio ?? "2099-01-01T12:00:00Z";
  return {
    id: parcial.nome ?? "B",
    nome: "B",
    dia: "2026-09-28",
    criado_em: "2026-09-28T09:00:00Z",
    valor: 10,
    // A aposta de verdade na banca (0,1% de 1.000): e ela que o placar do dia soma.
    aposta: 1,
    chance: 0.5,
    situacao,
    tipo: "simples",
    origem: "automatico",
    forma: "simples",
    nivel: "equilibrada",
    estado: {
      resultado: RESULTADO_DA_SITUACAO[situacao],
      fase: situacao === "aguardando" ? "esperando" : "decidido",
      decidido_em: situacao === "aguardando" ? null : inicio,
      // A banca vem pronta do servidor: aposta 1 no que bateu ou caiu, e o que voltou.
      colocado: situacao === "bateu" || situacao === "nao_bateu" ? 1 : 0,
      voltou: situacao === "bateu" ? 1 / (parcial.chance ?? 0.5) : 0,
    },
    selecoes: [
      { fixture_id: 1, chave: "over_2_5", prob: 0.5, situacao: "aguardando", inicio, passos: [] },
    ],
    ...parcial,
  } as Bilhete;
}

test("nos encerrados, os que bateram vem antes dos que cairam", () => {
  const caiuTarde = bilhete({
    nome: "caiu",
    situacao: "nao_bateu",
    selecoes: [{ ...bilhete({}).selecoes[0]!, inicio: "2026-09-28T22:00:00Z" }],
  });
  const bateuCedo = bilhete({
    nome: "bateu",
    situacao: "bateu",
    selecoes: [{ ...bilhete({}).selecoes[0]!, inicio: "2026-09-28T10:00:00Z" }],
  });
  const ordem = [caiuTarde, bateuCedo].sort(ordemDaSecao("decidido", sem)).map(b => b.nome);
  expect(ordem).toEqual(["bateu", "caiu"]);
});

test("o estado de agora do ao vivo vale por cima do de quando o pipeline rodou", () => {
  const b = bilhete({});
  const agora = {
    B: { resultado: "caiu", fase: "decidido", provisorio: "caiu", colocado: 1, voltou: 0 } as const,
  };
  expect(resumoDoDia([b], agora)).toMatchObject({ caiu: 1, esperando: 0, colocado: 1 });
});

test("filtros por dia, forma, nivel e resultado, e o placar do dia", () => {
  const lista = [
    bilhete({ nome: "1", situacao: "bateu", chance: 0.7, nivel: "barbada" }),
    bilhete({ nome: "2", situacao: "nao_bateu", forma: "múltipla", nivel: "bingo", chance: 0.1 }),
    bilhete({ nome: "3", tipo: "ao_vivo", forma: "ao vivo", nivel: "zebra", chance: 0.3 }),
    bilhete({ nome: "4", dia: "2026-09-27", situacao: "bateu" }),
  ];
  const tudo: Filtro = { dia: "2026-09-28", forma: "todas", nivel: "todos", resultado: "todos" };
  const quantos = (f: Partial<Filtro>) =>
    lista.filter(b => passaNoFiltro(b, { ...tudo, ...f }, sem)).length;
  expect(quantos({})).toBe(3);
  expect(quantos({ forma: "múltipla" })).toBe(1);
  expect(quantos({ nivel: "barbada" })).toBe(1);
  expect(quantos({ resultado: "caiu" })).toBe(1);
  expect(quantos({ forma: "manual" })).toBe(0);

  const doDia = resumoDoDia(lista.slice(0, 3), sem);
  expect(doDia).toMatchObject({
    bateu: 1,
    caiu: 1,
    esperando: 1,
    rolando: 0,
    total: 3,
    colocado: 2,
  });
  expect(doDia.voltou).toBeCloseTo(1 / 0.7);
});

// A linha da lista em jogo (07/10/2026): quanto o bilhete ja andou.
const passo = (chave: string) => ({ chave, linha: chave, mercado: "Total de gols" });
const aoVivo = (fixture_id: number, conferencia: Record<string, Avaliacao>) =>
  ({
    fixture_id,
    fase: "2t",
    rolando: true,
    minuto: "67'",
    placar: [1, 0],
    conferencia,
  }) as unknown as JogoAoVivo;

test("andamento: passos que ja bateram de quantos valem; anulada nao conta", () => {
  const base = bilhete({}).selecoes[0]!;
  const b = bilhete({
    selecoes: [
      { ...base, fixture_id: 1, situacao: "bateu", passos: [passo("a")] },
      { ...base, fixture_id: 2, passos: [passo("b")] },
      { ...base, fixture_id: 3, situacao: "anulada", passos: [passo("c")] },
    ],
  });
  const jogos = new Map([[2, aoVivo(2, { b: { estado: "bateu", texto: "1 até agora, dentro" } })]]);
  expect(andamento(b, jogos)).toMatchObject({ feitos: 2, total: 2, conta: null, relogio: null });
});

test("andamento: com um passo so, a conta ao vivo do servidor e o relogio do jogo", () => {
  const base = bilhete({}).selecoes[0]!;
  const b = bilhete({ selecoes: [{ ...base, fixture_id: 7, passos: [passo("over_2_5")] }] });
  const jogos = new Map([
    [7, aoVivo(7, { over_2_5: { estado: "faltando", texto: "1 até agora, falta 2" } })],
  ]);
  expect(andamento(b, jogos)).toEqual({
    feitos: 0,
    total: 1,
    conta: "1 até agora, falta 2",
    relogio: "67' · 1x0",
  });
});

test("os bilhetes saem na vespera: a aba abre nos de hoje e, sem eles, nos de amanha", () => {
  const hoje = "2026-12-24";
  expect(diaDeAbertura(["2026-12-25", "2026-12-24", "2026-12-23"], hoje)).toBe("2026-12-24");
  expect(diaDeAbertura(["2026-12-25", "2026-12-23"], hoje)).toBe("2026-12-25");
  expect(diaDeAbertura(["2026-12-23", "2026-12-22"], hoje)).toBe("2026-12-23");
  expect(diaDeAbertura([], hoje)).toBe("");
});

test("hoje e amanha sao os de Brasilia", () => {
  const agora = new Date("2026-12-24T01:30:00Z"); // 22h30 do dia 23
  expect(diaEmBrasilia(0, agora)).toBe("2026-12-23");
  expect(rotuloDoDia("2026-12-23", agora)).toBe("Hoje, 23/12/2026");
  expect(rotuloDoDia("2026-12-24", agora)).toBe("Amanhã, 24/12/2026");
  expect(rotuloDoDia("2026-12-20", agora)).toBe("20/12/2026");
});
