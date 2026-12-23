// O CSS global primeiro: os tokens (que declaram a ordem das camadas - tem
// de vir antes de qualquer @layer) e a base. O de cada componente e um
// modulo importado por ele.
import "./estilos/tokens.css";
import "./estilos/base.css";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { medirComoATelaAnda, vigiarErrosSoltos } from "./api/telemetria";
import { recarregarSeAAbaSumiu } from "./api/versao";
import { iniciarTema } from "./casca/Tema";

const consultas = new QueryClient({
  defaultOptions: {
    // Rede do celular cai e volta: tenta de novo duas vezes antes de mostrar
    // o erro na tela.
    queries: { retry: 2 },
  },
});

iniciarTema();
vigiarErrosSoltos();
recarregarSeAAbaSumiu();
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
