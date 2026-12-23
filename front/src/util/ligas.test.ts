import { describe, expect, it } from "vitest";
import { agrupar, nomeCurto, regiao, slug } from "./ligas";

describe("ligas no menu", () => {
  it("cada campeonato na sua regiao", () => {
    expect(regiao("Campeonato Brasileiro Série A")).toBe("Brasil");
    expect(regiao("Copa do Brasil")).toBe("Brasil");
    expect(regiao("Copa Libertadores")).toBe("América do Sul");
    expect(regiao("UEFA Champions League")).toBe("Copas europeias");
    // A Championship inglesa tem "champions" no nome e e liga, nao copa.
    expect(regiao("Championship")).toBe("Europa");
    expect(regiao("Serie A")).toBe("Europa");
    expect(regiao("Liga das Nações UEFA A")).toBe("Seleções");
    expect(regiao("Seleções (todas as competições)")).toBe("Seleções");
    expect(regiao("FIFA World Cup")).toBe("Seleções");
    // Fora das copas (30/09/2026).
    expect(regiao("MLS")).toBe("América do Norte");
    expect(regiao("Campeonato Mexicano")).toBe("América do Norte");
    expect(regiao("Brasileirão Série C")).toBe("Brasil");
    // As ligas dos times das copas (27/09/2026).
    for (const liga of ["Campeonato Peruano", "Campeonato Boliviano", "Campeonato Venezuelano"]) {
      expect(regiao(liga)).toBe("América do Sul");
    }
    for (const liga of [
      "Campeonato Dinamarquês",
      "Campeonato Tcheco",
      "Campeonato Norueguês",
      "Campeonato Austríaco",
      "Campeonato Suíço",
      "Campeonato Polonês",
      "Campeonato Croata",
      "Campeonato Ucraniano",
      "Campeonato Sérvio",
      "Campeonato Israelense",
      "Campeonato Georgiano",
      "Campeonato Cazaque",
      "Campeonato Bósnio",
      "Segunda Divisão Portuguesa",
    ]) {
      expect(regiao(liga)).toBe("Europa");
    }
  });

  it("as divisoes de baixo da Inglaterra, Escocia e Espanha ficam em Europa (12/10/2026)", () => {
    for (const liga of [
      "Terceira Divisão Inglesa",
      "Quarta Divisão Inglesa",
      "Quinta Divisão Inglesa",
      "Segunda Divisão Escocesa",
      "Terceira Divisão Escocesa",
      "Quarta Divisão Escocesa",
      "Segunda Divisão Espanhola",
    ]) {
      expect(regiao(liga)).toBe("Europa");
    }
  });

  it("as ligas da Asia, da Africa e da Oceania (08/10/2026)", () => {
    for (const liga of [
      "AFC Champions League Elite",
      "Campeonato Saudita",
      "Campeonato Sul-Coreano",
    ]) {
      expect(regiao(liga)).toBe("Ásia e Golfo");
    }
    for (const liga of ["CAF Champions League", "Campeonato Egípcio", "Campeonato Sul-Africano"]) {
      expect(regiao(liga)).toBe("África");
    }
    expect(regiao("Campeonato Australiano")).toBe("Oceania");
    expect(regiao("OFC Pro League")).toBe("Oceania");
    for (const liga of ["Campeonato Indiano", "Campeonato Indonésio", "Campeonato Kuwaitiano"]) {
      expect(regiao(liga)).toBe("Ásia e Golfo");
    }
    for (const liga of ["Campeonato Ganês", "Campeonato Nigeriano", "Campeonato Tanzaniano"]) {
      expect(regiao(liga)).toBe("África");
    }
    expect(regiao("CONCACAF Champions Cup")).toBe("América do Norte");
    expect(regiao("Campeonato Canadense")).toBe("América do Norte");
    expect(regiao("UEFA Champions League")).toBe("Copas europeias");
  });

  it("as copas nacionais da Europa e a Copa América (23/12/2026)", () => {
    for (const liga of [
      "Copa da Inglaterra",
      "Copa do Rei",
      "Copa da Turquia",
      "Taça de Portugal",
      "Taça da Liga",
    ]) {
      expect(regiao(liga)).toBe("Europa");
    }
    expect(regiao("Copa América")).toBe("Seleções");
    expect(regiao("Eliminatórias Europeias da Copa")).toBe("Seleções");
    expect(regiao("Copa do Brasil")).toBe("Brasil");
  });

  it("nome curto e endereco", () => {
    expect(nomeCurto("FIFA World Cup")).toBe("Copa do Mundo");
    expect(nomeCurto("Bundesliga", "Bundesliga")).toBe("Bundesliga");
    expect(slug("Campeonato Brasileiro Série A")).toBe("campeonato-brasileiro-serie-a");
    expect(slug("Seleções (todas as competições)")).toBe("selecoes-todas-as-competicoes");
  });

  it("agrupa na ordem das regioes", () => {
    const grupos = agrupar([
      { liga: "Premier League", curto: "Premier League", n: 10 },
      { liga: "Brasileirão Série B", curto: "Série B", n: 5 },
    ]);
    expect(grupos.map(g => g.regiao)).toEqual(["Brasil", "Europa"]);
  });
});
