import { expect, test } from "vitest";
import type { Bilhete } from "../api/tipos";
import {
  type Filtro,
  formaDe,
  nivelDe,
  ordemDaSecao,
  passaNoFiltro,
  resultadoDe,
  resumoDoDia,
} from "./bilhetes";

const sem = new Map();
function bilhete(parcial: Partial<Bilhete>): Bilhete {
  return {
    nome: "B",
    dia: "2026-09-28",
    criado_em: "2026-09-28T09:00:00Z",
    valor: 10,
    chance: 0.5,
    situacao: "aguardando",
    tipo: "simples",
    origem: "automatico",
    selecoes: [
      {
        fixture_id: 1,
        chave: "over_2_5",
        prob: 0.5,
        situacao: "aguardando",
        inicio: "2099-01-01T12:00:00Z",
      },
    ],
    ...parcial,
  } as Bilhete;
}

test("nivel pela escada e forma pelo tipo", () => {
  expect([0.7, 0.5, 0.2, 0.1, null].map(nivelDe)).toEqual([
    "barbada",
    "equilibrada",
    "zebra",
    "bingo",
    "bingo",
  ]);
  expect(formaDe(bilhete({ tipo: "arriscada" }))).toBe("múltipla");
  expect(formaDe(bilhete({ tipo: "ao_vivo" }))).toBe("ao vivo");
});

test("resultado: oficial, anulado conta como bateu, e a comecar", () => {
  expect(resultadoDe(bilhete({ situacao: "bateu" }), sem)).toBe("bateu");
  expect(resultadoDe(bilhete({ situacao: "anulado" }), sem)).toBe("bateu");
  expect(resultadoDe(bilhete({ situacao: "nao_bateu" }), sem)).toBe("caiu");
  expect(resultadoDe(bilhete({}), sem)).toBe("esperando");
});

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

test("filtros por dia, forma, nivel e resultado, e o placar do dia", () => {
  const lista = [
    bilhete({ situacao: "bateu", chance: 0.7 }),
    bilhete({ situacao: "nao_bateu", tipo: "arriscada", chance: 0.1 }),
    bilhete({ tipo: "ao_vivo", chance: 0.3 }),
    bilhete({ dia: "2026-09-27", situacao: "bateu" }),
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
    colocado: 20,
  });
  expect(doDia.voltou).toBeCloseTo(10 / 0.7);
});
