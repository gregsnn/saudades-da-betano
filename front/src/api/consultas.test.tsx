import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import { delay, HttpResponse, http } from "msw";
import type { ReactNode } from "react";
import { afterEach, expect, test, vi } from "vitest";
import { servidor } from "../testes/ambiente";
import jogos from "../testes/amostras/jogos_inteiros.json";
import { useAoVivo, useJogo, useJogoInteiro, useJogos } from "./consultas";

function envoltorio() {
  const cliente = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={cliente}>{children}</QueryClientProvider>
  );
}

afterEach(() => vi.useRealTimers());

test("sem id nao pede nada", async () => {
  const pedidos: string[] = [];
  servidor.use(
    http.get("*/api/*", ({ request }) => {
      pedidos.push(request.url);
      return HttpResponse.json({});
    }),
  );
  const { result } = renderHook(() => useJogoInteiro(null), { wrapper: envoltorio() });
  const { result: modal } = renderHook(() => useJogo(null), { wrapper: envoltorio() });
  await new Promise(r => setTimeout(r, 50));
  expect(pedidos).toEqual([]);
  expect(result.current.fetchStatus).toBe("idle");
  expect(modal.current.fetchStatus).toBe("idle");
});

test("erro do servidor mostra o motivo que ele mandou", async () => {
  servidor.use(
    http.get("*/api/jogos/42", () =>
      HttpResponse.json({ detail: "o jogo 42 não está nos próximos jogos" }, { status: 404 }),
    ),
  );
  const { result } = renderHook(() => useJogoInteiro(42), { wrapper: envoltorio() });
  await waitFor(() => expect(result.current.isError).toBe(true));
  expect(result.current.error?.message).toBe("o jogo 42 não está nos próximos jogos");
});

test("erro sem JSON (proxy, 502) cai no texto do status", async () => {
  servidor.use(
    http.get(
      "*/api/jogos",
      () =>
        new HttpResponse("<html>bad gateway</html>", { status: 502, statusText: "Bad Gateway" }),
    ),
  );
  const { result } = renderHook(() => useJogos(), { wrapper: envoltorio() });
  await waitFor(() => expect(result.current.isError).toBe(true));
  expect(result.current.error?.message).toBe("Bad Gateway");
});

test("resposta 200 que nao e JSON vira erro, nao tela em branco", async () => {
  servidor.use(
    http.get(
      "*/api/jogos",
      () =>
        new HttpResponse("<html>captive portal</html>", {
          headers: { "Content-Type": "text/html" },
        }),
    ),
  );
  const { result } = renderHook(() => useJogos(), { wrapper: envoltorio() });
  await waitFor(() => expect(result.current.isError).toBe(true));
});

test("resposta fora do contrato vira erro nos testes (e so telemetria em producao)", async () => {
  servidor.use(http.get("*/api/jogos", () => HttpResponse.json([{ fixture_id: "nao e numero" }])));
  const { result } = renderHook(() => useJogos(), { wrapper: envoltorio() });
  await waitFor(() => expect(result.current.isError).toBe(true));
  expect(result.current.error?.message).toContain("fora do contrato");
});

test("o servidor que segura o pedido: desiste em 20 s com mensagem clara", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  servidor.use(
    http.get("*/api/jogos", async () => {
      await delay("infinite");
      return HttpResponse.json([]);
    }),
  );
  const { result } = renderHook(() => useJogos(), { wrapper: envoltorio() });
  await vi.advanceTimersByTimeAsync(20_500);
  await waitFor(() => expect(result.current.isError).toBe(true));
  expect(result.current.error?.message).toBe("o servidor demorou demais para responder");
});

test("o jogo de uma lista boa passa pelo contrato", async () => {
  const [primeiro] = jogos;
  servidor.use(http.get("*/api/jogos/7", () => HttpResponse.json(primeiro as object)));
  const { result } = renderHook(() => useJogoInteiro(7), { wrapper: envoltorio() });
  await waitFor(() => expect(result.current.isSuccess).toBe(true));
});

test("o ao vivo sem lista de jogos nao derruba o intervalo de leitura", async () => {
  // 12/10/2026: `{}` no corpo derrubava a tela inteira (jogos?.some).
  servidor.use(
    http.get("*/api/ao-vivo", () =>
      HttpResponse.json({
        atualizado_em: "x",
        proxima_leitura: null,
        encerrado: false,
        jogos: [],
        bilhetes: {},
      }),
    ),
  );
  const { result } = renderHook(() => useAoVivo(true), { wrapper: envoltorio() });
  await waitFor(() => expect(result.current.isSuccess).toBe(true));
  expect(result.current.data?.jogos).toEqual([]);
});
