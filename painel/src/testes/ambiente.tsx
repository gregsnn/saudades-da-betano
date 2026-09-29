// O ambiente para testar uma aba inteira: um servidor falso (cada endereco
// responde o que o teste mandar), o TanStack sem novas tentativas (erro
// aparece na hora) e os observadores que o jsdom nao tem (o Mosaico mede a
// largura, as listas aos poucos olham o fim da tela).
//
// Os dados em testes/amostras/ sao um recorte pequeno dos de verdade (3 jogos,
// 8 bilhetes de um dia), para o teste ver o formato que a tela recebe.

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { vi } from "vitest";

export type Respostas = Record<string, unknown>;

export function servidorFalso(respostas: Respostas) {
  const pedidos: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      const caminho = String(url);
      pedidos.push(caminho);
      if (!(caminho in respostas)) {
        return new Response(JSON.stringify({ detail: `sem ${caminho}` }), { status: 404 });
      }
      return new Response(JSON.stringify(respostas[caminho]), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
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
