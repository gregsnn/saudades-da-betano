import { act, render, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { useAosPoucos } from "./AosPoucos";

// O jsdom nao tem IntersectionObserver: este finge que o fim da lista esta
// sempre a vista, e guarda quem observa para o teste avisar quando quiser.
let avisos: (() => void)[] = [];
beforeEach(() => {
  avisos = [];
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(private aviso: (e: { isIntersecting: boolean }[]) => void) {}
      observe() {
        avisos.push(() => this.aviso([{ isIntersecting: true }]));
      }
      disconnect() {}
    },
  );
});
afterEach(() => vi.unstubAllGlobals());

const cem = Array.from({ length: 100 }, (_, i) => i);

test("desenha um lote e volta ao comeco so quando o filtro muda", () => {
  const { result, rerender } = renderHook(({ lista, filtro }) => useAosPoucos(lista, filtro, 30), {
    initialProps: { lista: cem, filtro: "a" },
  });
  expect(result.current.visiveis).toHaveLength(30);
  expect(result.current.fimDaLista).not.toBeNull();

  // A mesma lista refeita (a leitura do ao vivo) nao volta ao comeco.
  rerender({ lista: [...cem], filtro: "a" });
  expect(result.current.visiveis).toHaveLength(30);

  rerender({ lista: cem.slice(0, 10), filtro: "b" });
  expect(result.current.visiveis).toHaveLength(10);
  expect(result.current.fimDaLista).toBeNull();
});

function Lista({ itens }: { itens: number[] }) {
  const { visiveis, fimDaLista } = useAosPoucos(itens, "a", 30);
  return (
    <ul>
      {visiveis.map(i => (
        <li key={i}>{i}</li>
      ))}
      {fimDaLista}
    </ul>
  );
}

test("o fim da lista a vista traz o lote seguinte, ate acabar", () => {
  const { container } = render(<Lista itens={cem} />);
  expect(container.querySelectorAll("li")).toHaveLength(30);
  act(() => avisos.at(-1)!());
  expect(container.querySelectorAll("li")).toHaveLength(60);
  act(() => avisos.at(-1)!());
  act(() => avisos.at(-1)!());
  expect(container.querySelectorAll("li")).toHaveLength(100);
  expect(container.querySelector(".aos-poucos")).toBeNull();
});
