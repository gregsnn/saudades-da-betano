import { describe, expect, it } from "vitest";
import type { JogoAoVivo } from "../api/tipos";
import { avaliar } from "./conferir";

function jogo(placar: [number, number], fase: JogoAoVivo["fase"] = "2t",
  extra: Partial<JogoAoVivo> = {}): JogoAoVivo {
  return {
    id: 1, liga: "L", casa: "A", fora: "B", inicio: "2026-09-27T18:00:00Z",
    fase, minuto: "60'", placar, antes: {}, agora: {}, eventos: [], ...extra,
  };
}

describe("conferencia provisoria", () => {
  it("gol feito nao desacontece: mais de 1.5 ja bateu no meio do jogo", () => {
    expect(avaliar("over_1_5", jogo([1, 1]))?.estado).toBe("bateu");
    expect(avaliar("over_2_5", jogo([1, 1]))?.estado).toBe("faltando");
  });

  it("linha de menos estourada ja caiu; resultado so no fim", () => {
    expect(avaliar("under_2_5", jogo([2, 1]))?.estado).toBe("caiu");
    expect(avaliar("home_win", jogo([1, 0]))?.estado).toBe("batendo");
    expect(avaliar("home_win", jogo([1, 0], "fim"))?.estado).toBe("bateu");
  });

  it("cartoes pelos lances, escanteios pela estatistica", () => {
    const lance = { tipo: "amarelo" as const, lado: "casa" as const, minuto: "10'", jogador: "", placar: [0, 0] as [number, number] };
    const j = jogo([0, 0], "2t", {
      lances: [lance, lance, { ...lance, lado: "fora" }],
      estatisticas: { amarelos: [0, 0], escanteios: [6, 3] },
    });
    expect(avaliar("cartoes_over_2_5", j)?.estado).toBe("bateu");
    expect(avaliar("escanteios_casa_over_5_5", j)?.estado).toBe("bateu");
    expect(avaliar("escanteios_over_9_5", j)?.texto).toBe("9 até agora, falta 1");
  });

  it("composta cai quando uma parte cai e bate quando todas batem", () => {
    const j = jogo([2, 0], "2t", { estatisticas: { escanteios: [7, 2] } });
    // A margem ainda pode mudar; os escanteios ja bateram.
    expect(avaliar("home_win_by_2+escanteios_casa_over_4_5", j)?.estado).toBe("batendo");
    expect(avaliar("over_2_5+escanteios_casa_over_4_5", j)?.estado).toBe("faltando");
    expect(avaliar("btts_nao+escanteios_casa_over_4_5", j)?.estado).toBe("batendo");
    expect(avaliar("under_1_5+escanteios_casa_over_4_5", j)?.estado).toBe("caiu");
    const fim = { ...j, fase: "fim" as const };
    expect(avaliar("home_win_by_2+escanteios_casa_over_4_5", fim)?.estado).toBe("bateu");
  });

  it("antes do jogo nao diz nada; sem o numero ao vivo tambem nao", () => {
    expect(avaliar("over_2_5", jogo([0, 0], "antes"))).toBeNull();
    expect(avaliar("faltas_over_22_5", jogo([0, 0]))).toBeNull();
  });
});
