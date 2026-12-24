import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { HttpResponse, http } from "msw";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import palpites from "../../e2e/amostras/palpites.json";
import type { Bilhetes, JogoDaLista } from "../api/tipos";
import { desenhar, semObservadores, servidor, servidorFalso } from "../testes/ambiente";
import doArquivo from "../testes/amostras/bilhetes.json";
import jogosDoArquivo from "../testes/amostras/lista_de_jogos.json";
import { TelaBilhetes } from "./Bilhetes";

// Montar o proprio bilhete: escolher, ver a conta, guardar, abrir e apagar.
const amanha = new Date(Date.now() + 86_400_000).toISOString();
const jogos = (jogosDoArquivo as unknown as JogoDaLista[]).map(j => ({ ...j, utc_date: amanha }));
const jogo = jogos[0]!;
const base = structuredClone(doArquivo) as unknown as Bilhetes;
const meu = {
  ...base.bilhetes[0]!,
  id: "meu",
  origem: "manual" as const,
  titulo: "O meu de amanhã",
  situacao: "aguardando" as const,
  estado: {
    ...base.bilhetes[0]!.estado,
    resultado: "esperando" as const,
    fase: "esperando" as const,
    provisorio: null,
  },
};

beforeEach(semObservadores);
afterEach(() => {
  cleanup();
  sessionStorage.clear();
  vi.unstubAllGlobals();
});

async function abrirAba(recusa?: string, falta: string | null = null) {
  const mandados: unknown[] = [];
  const respostas: Record<string, unknown> = {
    "/api/bilhetes": base,
    "/api/ao-vivo": { jogos: [], bilhetes: {} },
    "/api/jogos": jogos,
    [`/api/palpites/${jogo.fixture_id}`]: palpites,
  };
  servidorFalso(respostas);
  servidor.use(
    http.post("*/api/bilhetes/previa", () =>
      recusa
        ? HttpResponse.json({ detail: recusa }, { status: 409 })
        : HttpResponse.json({ dia: meu.dia, chance: 0.4, cotacao: 2.5, falta }),
    ),
    http.post("*/api/bilhetes", async ({ request }) => {
      mandados.push(await request.json());
      respostas["/api/bilhetes"] = { ...base, bilhetes: [...base.bilhetes, meu] };
      return HttpResponse.json({ id: meu.id, dia: meu.dia }, { status: 201 });
    }),
    http.delete("*/api/bilhetes/meu", () => {
      respostas["/api/bilhetes"] = base;
      return new HttpResponse(null, { status: 204 });
    }),
  );
  desenhar(<TelaBilhetes />);
  fireEvent.click(await screen.findByRole("tab", { name: "Montar o meu" }));
  fireEvent.click(await screen.findByRole("button", { name: new RegExp(`^${jogo.home_short} x`) }));
  fireEvent.click(await screen.findByRole("button", { name: /^Menos de 3.5 gols/ }));
  return mandados;
}

test("escolhe, ve a conta, guarda, abre o bilhete novo e apaga", async () => {
  const mandados = await abrirAba();
  expect(await screen.findByText("40,0%")).toBeTruthy();
  expect(screen.getByText("2,50")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Nome, se quiser"), { target: { value: "Fé" } });
  fireEvent.click(screen.getByRole("button", { name: "Guardar bilhete" }));
  expect((await screen.findAllByText("O meu de amanhã")).length).toBeGreaterThan(0);
  expect(mandados).toEqual([
    { nome: "Fé", palpites: [{ fixture_id: jogo.fixture_id, chave: "under_3_5" }] },
  ]);
  fireEvent.click(await screen.findByRole("button", { name: "Apagar este bilhete" }));
  fireEvent.click(screen.getByRole("button", { name: "Sim, apagar" }));
  await waitFor(() => expect(screen.queryByText("O meu de amanhã")).toBeNull());
});

test("a recusa do servidor aparece e nao deixa guardar; tirar o palpite limpa", async () => {
  await abrirAba("Esses palpites não acontecem juntos.");
  expect(await screen.findByText("Esses palpites não acontecem juntos.")).toBeTruthy();
  const guardar = screen.getByRole<HTMLButtonElement>("button", { name: "Guardar bilhete" });
  expect(guardar.disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: /^Tirar/ }));
  expect(screen.queryByText("Esses palpites não acontecem juntos.")).toBeNull();
  expect(screen.getByText(/toque nos palpites/)).toBeTruthy();
});

test("com menos de tres jogos mostra a conta e o que falta, sem guardar", async () => {
  await abrirAba(undefined, "Faltam 2 jogos: o bilhete tem pelo menos 3.");
  expect(await screen.findByText(/^Faltam 2 jogos/)).toBeTruthy();
  expect(screen.getByText("40,0%")).toBeTruthy();
  const guardar = screen.getByRole<HTMLButtonElement>("button", { name: "Guardar bilhete" });
  expect(guardar.disabled).toBe(true);
});
