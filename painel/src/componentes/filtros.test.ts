import { describe, expect, it } from "vitest";
import type { Jogo } from "../api/tipos";
import { casaComBusca, opcoesDeDia, opcoesDeLiga, passaNoDia } from "./filtros";

const hoje = new Date(2026, 8, 26, 12, 0);
const em = (dias: number) => new Date(2026, 8, 26 + dias, 20, 0).toISOString();

function jogo(parcial: Partial<Jogo>): Jogo {
  return { home: "", away: "", home_short: "", away_short: "", league_code: "X",
    league_curto: "X", utc_date: em(0), ...parcial } as Jogo;
}

describe("filtros", () => {
  it("os recortes de dia", () => {
    expect(passaNoDia({ utc_date: em(2) }, "3", hoje)).toBe(true);
    expect(passaNoDia({ utc_date: em(3) }, "3", hoje)).toBe(false);
    expect(passaNoDia({ utc_date: em(1) }, "1", hoje)).toBe(true);
    expect(passaNoDia({ utc_date: em(20) }, "todos", hoje)).toBe(true);
  });

  it("em parada de selecao, os recortes curtos somem e sobra o que tem jogo", () => {
    const opcoes = opcoesDeDia([{ utc_date: em(10) }], hoje).map(([v]) => v);
    expect(opcoes).toEqual(["todos"]);
  });

  it("campeonatos em ordem de nome, com a contagem", () => {
    const lista = [jogo({ league_code: "B", league_curto: "Bundesliga" }),
      jogo({ league_code: "A", league_curto: "Argentino" }),
      jogo({ league_code: "A", league_curto: "Argentino" })];
    expect(opcoesDeLiga(lista)).toEqual([
      ["todas", "Todos os campeonatos (3)"], ["A", "Argentino (2)"], ["B", "Bundesliga (1)"],
    ]);
  });

  it("busca por pedacos do nome, sem acento", () => {
    const j = jogo({ home: "São Paulo FC", home_short: "São Paulo", away: "Grêmio", away_short: "Grêmio" });
    expect(casaComBusca(j, "sao gremio")).toBe(true);
    expect(casaComBusca(j, "flamengo")).toBe(false);
  });
});
