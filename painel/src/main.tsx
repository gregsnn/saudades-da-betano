import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { App } from "./App";
import "./estilos/estilo.css";
import "./estilos/app.css";

const consultas = new QueryClient({
  defaultOptions: {
    // Rede do celular cai e volta: tenta de novo duas vezes antes de mostrar
    // o erro na tela.
    queries: { retry: 2 },
  },
});

createRoot(document.getElementById("app")!).render(
  <StrictMode>
    <QueryClientProvider client={consultas}>
      <App />
    </QueryClientProvider>
  </StrictMode>,
);
