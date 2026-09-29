import { describe, expect, it } from "vitest";
import { passos } from "./passos";

describe("passos do bilhete", () => {
  it("parte a chave composta em linha e mercado, com os times", () => {
    const p = passos(
      "under_4_5+draw_or_away+escanteios_under_10_5+cartoes_under_6_5",
      "Atlético",
      "Real Madrid",
    );
    expect(p.map(x => [x.linha, x.mercado])).toEqual([
      ["Menos de 4.5", "Total de gols"],
      ["Real Madrid ou empate", "Chance dupla"],
      ["Menos de 10.5", "Escanteios"],
      ["Menos de 6.5", "Cartões amarelos"],
    ]);
  });

  it("linha de um time leva o nome e a contagem ao vivo sabe de quem e", () => {
    const [p] = passos("escanteios_casa_over_4_5", "Criciúma", "Avaí");
    expect(p?.linha).toBe("Criciúma: mais de 4.5");
    expect([p?.familia, p?.quem]).toEqual(["escanteios", "casa"]);
    // "Mais de 4.5" bate no 5o escanteio; "menos de 6.5" cai no 7o cartao.
    expect([p?.alvo, p?.mais]).toEqual([5, true]);
    const [menos] = passos("cartoes_under_6_5", "A", "B");
    expect([menos?.alvo, menos?.mais]).toEqual([7, false]);
  });

  it("defesas sao de um goleiro; o total antigo diz que e dos dois", () => {
    const [time] = passos("defesas_casa_over_2_5", "Criciúma", "Avaí");
    expect([time?.linha, time?.mercado]).toEqual([
      "Goleiro do Criciúma: mais de 2.5",
      "Defesas do goleiro",
    ]);
    const [total] = passos("defesas_over_7_5", "Criciúma", "Avaí");
    expect([total?.linha, total?.mercado]).toEqual(["Mais de 7.5", "Defesas dos dois goleiros"]);
  });
});
