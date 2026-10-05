// Antes de cada arquivo de teste: o servidor falso (MSW) escutando. Pedido
// que nenhum teste respondeu e erro - nada vai a rede de verdade.
//
// O fetch do Node nao aceita endereco relativo ("/api/jogos"), que e o que a
// tela pede; no navegador ele e relativo a pagina. Aqui tambem.

import { afterAll, afterEach, beforeAll } from "vitest";
import { servidor } from "./ambiente";

const fetchDoNode = globalThis.fetch;
globalThis.fetch = (entrada, opcoes) =>
  fetchDoNode(typeof entrada === "string" ? new URL(entrada, location.href) : entrada, opcoes);

// onUnhandledFrame: o onUnhandledRequest do MSW 2 (no 3 ele tambem cobre
// WebSocket). Com o nome antigo o MSW 3 so avisava, e o teste passava.
beforeAll(() => servidor.listen({ onUnhandledFrame: "error" }));
afterEach(() => servidor.resetHandlers());
afterAll(() => servidor.close());
