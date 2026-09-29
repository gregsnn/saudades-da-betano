import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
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
  vi.unstubAllGlobals();
});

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
  await waitFor(() => expect(container.querySelectorAll(".bt")).toHaveLength(8));
  for (const selo of container.querySelectorAll(".bt-tipo")) {
    const [forma, nivel] = selo.textContent!.split(" · ");
    expect(["simples", "múltipla", "ao vivo"]).toContain(forma);
    expect(NIVEIS).toContain(nivel);
  }
  expect(screen.getByText("8 bilhetes")).toBeTruthy();
});

test("filtros de forma e nivel: so as multiplas bingo", async () => {
  const { container } = abrir();
  await waitFor(() => expect(container.querySelectorAll(".bt")).toHaveLength(8));
  fireEvent.change(screen.getByLabelText("Forma"), { target: { value: "múltipla" } });
  fireEvent.change(screen.getByLabelText("Nível"), { target: { value: "bingo" } });
  await waitFor(() => {
    const selos = [...container.querySelectorAll(".bt-tipo")].map(s => s.textContent);
    expect(selos.length).toBeGreaterThan(0);
    expect(new Set(selos)).toEqual(new Set(["múltipla · bingo"]));
  });
  fireEvent.click(screen.getByText("Limpar filtros"));
  await waitFor(() => expect(container.querySelectorAll(".bt")).toHaveLength(8));
});

test("o placar do dia conta bateram e cairam, e clicar filtra", async () => {
  const { container } = abrir();
  await waitFor(() => expect(container.querySelectorAll(".bt")).toHaveLength(8));
  const caiu = screen.getByRole("button", { name: /caíram/ });
  const quantos = Number(caiu.querySelector("b")!.textContent);
  expect(quantos).toBeGreaterThan(0);
  fireEvent.click(caiu);
  await waitFor(() => expect(container.querySelectorAll(".bt")).toHaveLength(quantos));
  expect(caiu.getAttribute("aria-pressed")).toBe("true");
});

test("os encerrados ficam na secao deles", async () => {
  abrir();
  const secao = await screen.findByText(/^Encerrados ·/);
  const encerrados = dados.bilhetes.filter(b => b.situacao !== "aguardando").length;
  expect(secao.textContent).toContain(String(encerrados));
  expect(within(document.body).getByText("Banca")).toBeTruthy();
});

test("jogo que ja saiu do ao vivo mostra Fim e o placar final da conferencia", async () => {
  const comPlacar = structuredClone(dados);
  const [primeiro] = comPlacar.bilhetes;
  primeiro!.selecoes[0]!.placar_final = [2, 1];
  const { container } = abrir(comPlacar);
  await waitFor(() => expect(container.querySelectorAll(".bt")).toHaveLength(8));
  const jogo = [...container.querySelectorAll(".bt-jogo")].find(j =>
    j.textContent!.includes(primeiro!.selecoes[0]!.jogo.split(" x ")[0]!),
  )!;
  expect(jogo.querySelector(".bt-hora")!.textContent).toBe("Fim");
  expect([...jogo.querySelectorAll(".bt-gols b")].map(b => b.textContent)).toEqual(["2", "1"]);
});
