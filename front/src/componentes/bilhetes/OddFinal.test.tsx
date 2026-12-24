import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { ContraAOddFinal, OddFinalDoBilhete } from "./OddFinal";

test("o bilhete diz as duas chances, para onde a odd andou e o que faltou", () => {
  const o = { prometida: 0.21, chance: 0.24, com_odd: 2, total: 3, sentido: "a favor" as const };
  const { container, rerender } = render(<OddFinalDoBilhete o={o} />);
  expect(container.textContent).toBe(
    "Chance pela odd final: 24%. O bilhete saiu com 21%. A odd andou a favor do bilhete. " +
      "Só 2 de 3 palpites têm odd final.",
  );
  rerender(<OddFinalDoBilhete o={{ ...o, com_odd: 3 }} />);
  expect(container.textContent).not.toContain("Só");
  rerender(<OddFinalDoBilhete o={null} />);
  expect(container.textContent).toBe("");
});

test("no total, espera os jogos e mostra a media com o sinal", () => {
  const o = {
    palpites: 5,
    jogos: 4,
    minimo: 30,
    a_favor: 1,
    contra: 3,
    media: -0.012,
    veredito: "aprendendo" as const,
  };
  const { rerender } = render(<ContraAOddFinal o={o} />);
  expect(screen.getByText("aprendendo (4 de 30 jogos)")).toBeTruthy();
  expect(screen.getByText("−1,2")).toBeTruthy();
  rerender(<ContraAOddFinal o={{ ...o, palpites: 0, jogos: 0, media: null }} />);
  expect(screen.getByText("–")).toBeTruthy();
});
