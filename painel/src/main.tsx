// O CSS de todas as telas primeiro: o de cada componente (importado por
// ele) vem depois e pode contar com os tokens e o que e comum.
import "./estilos/estilo.css";
import "./estilos/app.css";
import "./estilos/menu.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { App } from "./App";
import { medirComoATelaAnda, vigiarErrosSoltos } from "./util/telemetria";

const consultas = new QueryClient({
  defaultOptions: {
    // Rede do celular cai e volta: tenta de novo duas vezes antes de mostrar
    // o erro na tela.
    queries: { retry: 2 },
  },
});

vigiarErrosSoltos();
medirComoATelaAnda();

createRoot(document.getElementById("app")!).render(
  <StrictMode>
    <QueryClientProvider client={consultas}>
      <App />
    </QueryClientProvider>
  </StrictMode>,
);

// O service worker so no build (o do `npm run dev` recarrega a tela sozinho
// e nao combina com copia guardada).
if (import.meta.env.PROD && "serviceWorker" in navigator) {
  addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {
      // Sem service worker o painel funciona igual; so nao abre sem internet.
    });
  });
}
