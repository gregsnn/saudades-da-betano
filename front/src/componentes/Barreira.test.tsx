import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, expect, test, vi } from "vitest";
import { Barreira } from "./Barreira";

vi.mock("../api/telemetria", () => ({ avisarErro: vi.fn() }));
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

let quebrar = true;
function Card() {
  if (quebrar) throw new Error("dado inesperado");
  return <p>card inteiro</p>;
}

test("um card que quebra vira aviso, o vizinho segue, e tentar de novo desenha", async () => {
  vi.spyOn(console, "error").mockImplementation(() => {});
  const { avisarErro } = await import("../api/telemetria");
  render(
    <>
      <Barreira tamanho="card" onde="card de teste">
        <Card />
      </Barreira>
      <p>vizinho</p>
    </>,
  );
  expect(screen.getByRole("alert").textContent).toContain("Não deu para mostrar este item");
  expect(screen.getByText("vizinho")).toBeTruthy();
  expect(avisarErro).toHaveBeenCalledWith("card de teste", expect.any(Error));

  quebrar = false;
  fireEvent.click(screen.getByText("Tentar de novo"));
  expect(screen.getByText("card inteiro")).toBeTruthy();
});

test("trocar o recomeco (outra aba) tenta desenhar de novo sozinho", () => {
  vi.spyOn(console, "error").mockImplementation(() => {});
  quebrar = true;
  function Casca() {
    const [aba, setAba] = useState("a");
    return (
      <>
        <button
          type="button"
          onClick={() => {
            quebrar = false;
            setAba("b");
          }}
        >
          trocar
        </button>
        <Barreira onde="aba" recomeco={aba}>
          <Card />
        </Barreira>
      </>
    );
  }
  render(<Casca />);
  expect(screen.getByRole("alert")).toBeTruthy();
  fireEvent.click(screen.getByText("trocar"));
  expect(screen.getByText("card inteiro")).toBeTruthy();
});
