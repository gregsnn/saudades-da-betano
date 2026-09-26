import { describe, expect, it } from "vitest";
import { diaMes, diasAte, distTotal, matrizPlacares, normalizar, pct, sinal } from "./numeros";

describe("numeros", () => {
  it("formata chance e sinal", () => {
    expect(pct(0.857)).toBe("86%");
    expect(sinal(5)).toBe("+5");
    expect(sinal(-3)).toBe("-3");
    expect(diaMes("2026-09-26")).toBe("26/09");
  });

  it("busca sem acento e sem caixa", () => {
    expect(normalizar("São Paulo")).toBe("sao paulo");
  });

  it("conta os dias pelo calendario de quem le, nao por 24 horas", () => {
    const hoje = new Date(2026, 8, 26, 23, 0);
    expect(diasAte(new Date(2026, 8, 27, 1, 0).toISOString(), hoje)).toBe(1);
    expect(diasAte(new Date(2026, 8, 26, 8, 0).toISOString(), hoje)).toBe(0);
  });

  it("a matriz de placares e a distribuicao de gols somam 1", () => {
    const grade = matrizPlacares(1.6, 1.1, 5);
    expect(grade.flat().reduce((a, b) => a + b, 0)).toBeCloseTo(1, 10);
    // A conta para em 14 gols: a cauda que sobra e da ordem de 1e-7.
    expect(distTotal(1.6, 1.1).reduce((a, b) => a + b, 0)).toBeCloseTo(1, 5);
    // 0x0 com lambdas 1,6 e 1,1: e^-2,7, antes de normalizar os 36 placares.
    expect(grade[0]![0]!).toBeCloseTo(Math.exp(-2.7), 2);
  });
});
