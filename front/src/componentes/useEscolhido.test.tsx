import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { useEscolhido } from "./useEscolhido";

type Item = { id: number };
const itens = (...ids: number[]): Item[] => ids.map(id => ({ id }));
const chave = (i: Item) => i.id;

// matchMedia falso: `largo` diz se "(min-width: 1100px)" vale, e `mudar` avisa a mudanca.
let largo = true;
let avisos: (() => void)[] = [];
beforeEach(() => {
  largo = true;
  avisos = [];
  vi.stubGlobal("matchMedia", () => ({
    get matches() {
      return largo;
    },
    addEventListener: (_: string, f: () => void) => avisos.push(f),
    removeEventListener: (_: string, f: () => void) => {
      avisos = avisos.filter(a => a !== f);
    },
  }));
});
afterEach(() => {
  vi.unstubAllGlobals();
  document.body.className = "";
});

test("em tela larga, sem escolha, o painel mostra o primeiro", () => {
  const { result } = renderHook(() => useEscolhido(itens(7, 8), chave));
  expect(result.current.ativo?.id).toBe(7);
  expect(result.current.emTelaCheia).toBe(false);
});

test("no celular, sem escolha, nada abre", () => {
  largo = false;
  const { result } = renderHook(() => useEscolhido(itens(7, 8), chave));
  expect(result.current.ativo).toBeNull();
  expect(result.current.emTelaCheia).toBe(false);
});

test("lista vazia nao quebra, larga ou estreita", () => {
  for (const l of [true, false]) {
    largo = l;
    const { result } = renderHook(() => useEscolhido<Item, number>([], chave));
    expect(result.current.ativo).toBeNull();
  }
});

test("escolher no celular abre por cima da lista e trava a pagina de tras", () => {
  largo = false;
  const { result, unmount } = renderHook(() => useEscolhido(itens(1, 2, 3), chave));
  act(() => result.current.escolher(2));
  expect(result.current.ativo?.id).toBe(2);
  expect(result.current.emTelaCheia).toBe(true);
  expect(document.body.classList.contains("gaveta-aberta")).toBe(true);
  act(() => result.current.fechar());
  expect(result.current.emTelaCheia).toBe(false);
  expect(document.body.classList.contains("gaveta-aberta")).toBe(false);
  // Desmontar com o painel aberto tambem solta a pagina.
  act(() => result.current.escolher(3));
  expect(document.body.classList.contains("gaveta-aberta")).toBe(true);
  unmount();
  expect(document.body.classList.contains("gaveta-aberta")).toBe(false);
});

test("um filtro que tira o escolhido volta ao primeiro (largo) ou fecha (celular)", () => {
  const { result, rerender } = renderHook(({ lista }) => useEscolhido(lista, chave), {
    initialProps: { lista: itens(1, 2, 3) },
  });
  act(() => result.current.escolher(3));
  expect(result.current.ativo?.id).toBe(3);
  rerender({ lista: itens(1, 2) });
  expect(result.current.ativo?.id).toBe(1);
  // Ele volta a lista: a escolha de antes ainda vale.
  rerender({ lista: itens(1, 2, 3) });
  expect(result.current.ativo?.id).toBe(3);
});

test("ligado=false (vista sem painel) nunca trava a pagina", () => {
  largo = false;
  const { result } = renderHook(() => useEscolhido(itens(1, 2), chave, false));
  act(() => result.current.escolher(1));
  expect(result.current.emTelaCheia).toBe(false);
  expect(document.body.classList.contains("gaveta-aberta")).toBe(false);
});

test("a janela que muda de largura troca o comportamento na hora", () => {
  largo = false;
  const { result } = renderHook(() => useEscolhido(itens(5, 6), chave));
  expect(result.current.ativo).toBeNull();
  largo = true;
  act(() => {
    for (const aviso of avisos) aviso();
  });
  expect(result.current.ativo?.id).toBe(5);
});

test("itens com chave de texto tambem servem", () => {
  const lista = [{ k: "a" }, { k: "b" }];
  const { result } = renderHook(() => useEscolhido(lista, i => i.k));
  act(() => result.current.escolher("b"));
  expect(result.current.ativo?.k).toBe("b");
});
