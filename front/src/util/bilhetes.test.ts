import { expect, test } from "vitest";
import type { Bilhete, EstadoDoBilhete } from "../api/tipos";
import { type Filtro, ordemDaSecao, passaNoFiltro, resumoDoDia } from "./bilhetes";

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
  const agora = { B: { resultado: "caiu", fase: "decidido", provisorio: "caiu" } as const };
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
