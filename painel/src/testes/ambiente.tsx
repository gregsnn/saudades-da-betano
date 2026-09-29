// O ambiente para testar uma aba inteira: um servidor falso (MSW: cada
// endereco responde o que o teste mandar, e o fetch da tela e o de verdade),
// o TanStack sem novas tentativas (erro aparece na hora) e os observadores
// que o jsdom nao tem (o Mosaico mede a largura, as listas aos poucos olham
// o fim da tela).
//
// Os dados em testes/amostras/ sao um recorte pequeno dos de verdade (3 jogos,
// 8 bilhetes de um dia), para o teste ver o formato que a tela recebe.

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { HttpResponse, http } from "msw";
import { setupServer } from "msw/node";
import type { ReactNode } from "react";
import { vi } from "vitest";

export type Respostas = Record<string, unknown>;

export const servidor = setupServer();

// Responde cada caminho com o que o teste mandou (404 no resto) e devolve a
// lista dos caminhos pedidos, na ordem.
export function servidorFalso(respostas: Respostas) {
  const pedidos: string[] = [];
  servidor.use(
    http.get("*/api/*", ({ request }) => {
      const endereco = new URL(request.url);
      const caminho = endereco.pathname + endereco.search;
      pedidos.push(caminho);
      if (!(caminho in respostas)) {
        return HttpResponse.json({ detail: `sem ${caminho}` }, { status: 404 });
      }
      return HttpResponse.json(respostas[caminho] as object);
    }),
  );
  return pedidos;
}

export function semObservadores() {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
}

export function desenhar(tela: ReactNode) {
  const consultas = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={consultas}>{tela}</QueryClientProvider>);
}
