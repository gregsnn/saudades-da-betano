import { act, renderHook } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { useMidia } from "./componentes/midia";
import {
  abrirJogo,
  EVENTO_ABRIR_JOGO,
  endereco,
  irPara,
  noMenu,
  propsDeAbrir,
  useRota,
} from "./navegacao";

afterEach(() => {
  location.hash = "";
  vi.unstubAllGlobals();
});

const trocar = (hash: string) =>
  act(() => {
    location.hash = hash;
    window.dispatchEvent(new HashChangeEvent("hashchange"));
  });

test("o endereco leva a aba e, se tiver, o campeonato", () => {
  expect(endereco("jogos")).toBe("#jogos");
  expect(endereco("resultados", "premier-league")).toBe("#resultados/premier-league");
  expect(endereco("revisao", null)).toBe("#revisao");
});

test("as tres telas do que ja aconteceu sao uma aba so no menu", () => {
  expect(noMenu("revisao")).toBe("resultados");
  expect(noMenu("desempenho")).toBe("resultados");
  expect(noMenu("bilhetes")).toBe("bilhetes");
});

test("a rota sai do endereco e acompanha a troca", () => {
  location.hash = "#ao-vivo/mls";
  const { result } = renderHook(() => useRota());
  expect(result.current).toEqual({ aba: "ao-vivo", campeonato: "mls" });
  trocar("#desempenho");
  expect(result.current).toEqual({ aba: "desempenho", campeonato: null });
  act(() => irPara("bilhetes"));
  expect(location.hash).toBe("#bilhetes");
});

test("endereco estranho cai em Jogos, sem erro", () => {
  const { result } = renderHook(() => useRota());
  for (const h of [
    "",
    "#",
    "#xyz",
    "#JOGOS",
    "#__proto__",
    "#constructor",
    "#toString",
    "#/jogos",
    "#jogos?x=1/a",
  ]) {
    trocar(h);
    expect(result.current.aba, h).toBe("jogos");
  }
  trocar("#jogos//mls");
  expect(result.current.campeonato).toBeNull(); // o segundo pedaco vazio nao e campeonato
  trocar("#revisao/a/b/c");
  expect(result.current).toEqual({ aba: "revisao", campeonato: "a" });
});

test("abrir um jogo avisa o modal, de qualquer tela", () => {
  const ouvido = vi.fn();
  const escuta = (e: Event) => ouvido((e as CustomEvent<number>).detail);
  window.addEventListener(EVENTO_ABRIR_JOGO, escuta);
  abrirJogo(555);
  window.removeEventListener(EVENTO_ABRIR_JOGO, escuta);
  expect(ouvido).toHaveBeenCalledWith(555);
});

test("a linha de jogo abre com clique, Enter e espaco, e com mais nada", () => {
  const ouvido = vi.fn();
  const escuta = (e: Event) => ouvido((e as CustomEvent<number>).detail);
  window.addEventListener(EVENTO_ABRIR_JOGO, escuta);
  const props = propsDeAbrir(9);
  expect(props.role).toBe("button");
  expect(props.tabIndex).toBe(0);
  props.onClick();
  const tecla = (key: string) => {
    const preventDefault = vi.fn();
    props.onKeyDown({ key, preventDefault } as never);
    return preventDefault;
  };
  expect(tecla("Enter")).toHaveBeenCalled();
  expect(tecla(" ")).toHaveBeenCalled();
  expect(tecla("a")).not.toHaveBeenCalled();
  expect(tecla("Tab")).not.toHaveBeenCalled();
  window.removeEventListener(EVENTO_ABRIR_JOGO, escuta);
  expect(ouvido).toHaveBeenCalledTimes(3);
});

test("useMidia acompanha a janela e sem matchMedia vale falso", () => {
  const { result: sem } = renderHook(() => useMidia("(min-width: 1100px)"));
  expect(sem.current).toBe(false);

  let vale = false;
  let aviso: () => void = () => {};
  vi.stubGlobal("matchMedia", () => ({
    get matches() {
      return vale;
    },
    addEventListener: (_: string, f: () => void) => {
      aviso = f;
    },
    removeEventListener: () => {},
  }));
  const { result } = renderHook(() => useMidia("(min-width: 1100px)"));
  expect(result.current).toBe(false);
  vale = true;
  act(() => aviso());
  expect(result.current).toBe(true);
});
