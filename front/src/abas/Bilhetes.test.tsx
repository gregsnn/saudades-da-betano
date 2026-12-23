import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Bilhetes } from "../api/tipos";
import { desenhar, semObservadores, servidorFalso } from "../testes/ambiente";
import doArquivo from "../testes/amostras/bilhetes.json";
import { TelaBilhetes } from "./Bilhetes";

// 8 bilhetes de um dia de verdade: 2 simples, 2 multiplas de nivel, 2
// multiplas bingo e 2 ao vivo.
const dados = doArquivo as unknown as Bilhetes;
const NIVEIS = ["barbada", "equilibrada", "zebra", "bingo"];

beforeEach(semObservadores);
afterEach(() => {
  cleanup();
  sessionStorage.clear();
  localStorage.clear();
  vi.unstubAllGlobals();
});

// As linhas da lista (as do placar do dia tambem sao botoes, mas fora dos grupos).
const linhas = (c: HTMLElement) => c.querySelectorAll("details button[aria-pressed]");

function abrir(bilhetes: Bilhetes = dados) {
  servidorFalso({
    "/api/bilhetes": bilhetes,
    "/api/ao-vivo": { jogos: [], bilhetes: {} },
    "/api/jogos": [],
  });
  return desenhar(<TelaBilhetes />);
}

test("todos os bilhetes do dia, cada um com o selo de forma e nivel", async () => {
  const { container } = abrir();
  await waitFor(() => expect(linhas(container)).toHaveLength(8));
  for (const selo of container.querySelectorAll(".bt-tipo")) {
    const [forma, nivel] = selo.textContent!.split(" · ");
    expect(["simples", "múltipla", "ao vivo"]).toContain(forma);
    expect(NIVEIS).toContain(nivel);
  }
  expect(screen.getByText("8 bilhetes")).toBeTruthy();
});

test("filtros de forma e nivel: so as multiplas bingo", async () => {
  const { container } = abrir();
  await waitFor(() => expect(linhas(container)).toHaveLength(8));
  fireEvent.change(screen.getByLabelText("Forma"), { target: { value: "múltipla" } });
  fireEvent.change(screen.getByLabelText("Nível"), { target: { value: "bingo" } });
  await waitFor(() => {
    const selos = [...container.querySelectorAll(".bt-tipo")].map(s => s.textContent);
    expect(selos.length).toBeGreaterThan(0);
    expect(new Set(selos)).toEqual(new Set(["múltipla · bingo"]));
  });
  fireEvent.click(screen.getByText("Limpar filtros"));
  await waitFor(() => expect(linhas(container)).toHaveLength(8));
});

test("o placar do dia conta bateram e cairam, e clicar filtra", async () => {
  const { container } = abrir();
  await waitFor(() => expect(linhas(container)).toHaveLength(8));
  const caiu = screen.getByRole("button", { name: /caíram/ });
  const quantos = Number(caiu.querySelector("b")!.textContent);
  expect(quantos).toBeGreaterThan(0);
  fireEvent.click(caiu);
  await waitFor(() => expect(linhas(container)).toHaveLength(quantos));
  expect(caiu.getAttribute("aria-pressed")).toBe("true");
});

test("os encerrados ficam na secao deles", async () => {
  abrir();
  const titulo = await screen.findByText("Encerrados");
  const encerrados = dados.bilhetes.filter(b => b.situacao !== "aguardando").length;
  expect(titulo.parentElement!.textContent).toContain(String(encerrados));
});

test("a analise do modelo fica na outra vista", async () => {
  const { container } = abrir();
  await waitFor(() => expect(linhas(container)).toHaveLength(8));
  expect(screen.queryByText(/Errar só o esperado/)).toBeNull();
  fireEvent.click(screen.getByRole("tab", { name: "Análise do modelo" }));
  await waitFor(() => expect(screen.getByText(/Errar só o esperado/)).toBeTruthy());
  expect(linhas(container)).toHaveLength(0);
});

test("escolher o bilhete abre o card dele; jogo que ja saiu do ao vivo mostra Fim e o placar final", async () => {
  const comPlacar = structuredClone(dados);
  for (const b of comPlacar.bilhetes) b.selecoes[0]!.placar_final = [2, 1];
  const { container } = abrir(comPlacar);
  await waitFor(() => expect(linhas(container)).toHaveLength(8));
  expect(container.querySelectorAll(".bt")).toHaveLength(0);
  fireEvent.click(linhas(container)[0]!);
  await waitFor(() => expect(container.querySelectorAll(".bt")).toHaveLength(1));
  const jogo = container.querySelector(".perna")!;
  expect(jogo.querySelector(".bt-hora")!.textContent).toBe("Fim");
  expect(jogo.querySelector(".meta b")!.textContent).toBe("2x1");
});

test("o topo diz o prometido contra o que aconteceu", async () => {
  abrir();
  // O que ja tem numero vem primeiro; o vazio e uma linha.
  const [antes, agora] = await screen.findAllByRole("region", { name: /Prometido e aconteceu/ });
  // Sem bilhete conferido no calculo novo: diz isso, em vez de 0 de 0.
  expect(agora!.textContent).toContain("0 conferidos");
  expect(agora!.textContent).not.toContain("Prometido0");
  expect(antes!.textContent).toContain("Aconteceu");
});
