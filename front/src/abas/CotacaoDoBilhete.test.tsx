import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Bilhetes } from "../api/tipos";
import { desenhar, semObservadores, servidorFalso } from "../testes/ambiente";
import doArquivo from "../testes/amostras/bilhetes.json";
import { TelaBilhetes } from "./Bilhetes";

// A cotacao da casa no card do bilhete que ainda nao comecou.
const dados = structuredClone(doArquivo) as unknown as Bilhetes;
for (const b of dados.bilhetes) {
  b.situacao = "aguardando";
  b.estado = { ...b.estado, resultado: "esperando", fase: "esperando", provisorio: null };
}
const conferido = {
  comparavel: true,
  conferido: true,
  chance: 0.5,
  minima: 2,
  casas: 35,
  visto_em: "2026-12-24T11:05:00+00:00",
};
const AVISO = "Sem odd de mercado para conferir: a chance é só cálculo do app.";

beforeEach(semObservadores);
afterEach(() => {
  cleanup();
  sessionStorage.clear();
  vi.unstubAllGlobals();
});

// Abre o bilhete `n` da lista; toda cotacao responde `base` e as `digitadas`.
async function abrir(base: object, digitadas: Record<string, object> = {}, bilhetes = dados) {
  const respostas: Record<string, unknown> = {
    "/api/bilhetes": bilhetes,
    "/api/ao-vivo": { jogos: [], bilhetes: {} },
    "/api/jogos": [],
  };
  for (const { id } of bilhetes.bilhetes) {
    respostas[`/api/cotacao/${id}`] = base;
    for (const [valor, resposta] of Object.entries(digitadas))
      respostas[`/api/cotacao/${id}?cotacao=${valor}`] = {
        ...base,
        cotacao: Number(valor),
        ...resposta,
      };
  }
  const pedidos = servidorFalso(respostas);
  const { container } = desenhar(<TelaBilhetes />);
  const linhas = () => container.querySelectorAll("details button[aria-pressed]");
  await waitFor(() => expect(linhas().length).toBeGreaterThan(1));
  fireEvent.click(linhas()[0]!);
  return { linhas, pedidos };
}

const campo = () => screen.getByLabelText<HTMLInputElement>("Quanto a sua casa paga?");
const digitar = (texto: string) => fireEvent.change(campo(), { target: { value: texto } });
const resposta = () => screen.getByRole("status").textContent;

test("com a virgula, diz se paga bem ou mal e quanto volta; trocar de bilhete nao apaga", async () => {
  const { linhas } = await abrir(conferido, {
    "1.85": { retorno: 92.5, veredito: "mal", frase: "Paga mal" },
  });
  await screen.findByText("2,00");
  expect(screen.getByText(/média das odds de 35 casas/)).toBeTruthy();
  digitar("1,85");
  const frase = await screen.findByText("Paga mal");
  expect(frase.className).toContain("mal");
  expect(resposta()).toContain("voltam em média R$ 92,50");
  fireEvent.click(linhas()[1]!);
  await waitFor(() => expect(campo().value).toBe(""));
  expect(screen.queryByText("Paga mal")).toBeNull();
  fireEvent.click(linhas()[0]!);
  await waitFor(() => expect(campo().value).toBe("1,85"));
});

test("sem odd de mercado, avisa antes de digitar e nao pinta de certeza", async () => {
  await abrir(
    { ...conferido, conferido: false, casas: null, visto_em: null, aviso: AVISO },
    { "3": { retorno: 150, veredito: "bem", frase: "Pagaria bem, pela conta do app" } },
  );
  await screen.findByText(AVISO);
  digitar("3");
  const frase = await screen.findByText("Pagaria bem, pela conta do app");
  expect(frase.className).not.toContain("bem");
  expect(screen.getByText(AVISO)).toBeTruthy();
});

test("o que nao e cotacao nao vai ao servidor", async () => {
  const { pedidos } = await abrir(conferido);
  await screen.findByText("2,00");
  for (const ruim of ["0,9", "1", "abc", "-2", "1,8,5"]) {
    digitar(ruim);
    expect(resposta()).toContain("maior que 1");
  }
  expect(pedidos.filter(p => p.includes("?cotacao="))).toEqual([]);
});

test("com jogo rolando, so o aviso; decidido, nada", async () => {
  await abrir({ comparavel: false, aviso: "Com jogo rolando." });
  await screen.findByText("Com jogo rolando.");
  expect(screen.queryByRole("textbox")).toBeNull();
  cleanup();
  sessionStorage.clear();
  const decididos = structuredClone(dados);
  for (const b of decididos.bilhetes) b.estado.fase = "decidido";
  const { pedidos } = await abrir(conferido, {}, decididos);
  await waitFor(() => expect(document.querySelector(".bt")).toBeTruthy());
  expect(pedidos.filter(p => p.includes("/api/cotacao/"))).toEqual([]);
});
