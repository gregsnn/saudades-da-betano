// A tela do painel. `npm run dev` abre em http://localhost:5173 e repassa
// /api para o servidor Python (servidor.bat, na porta 8000); `npm run
// build` gera dist/, que o servidor Python entrega em producao.
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
  build: { outDir: "dist", emptyOutDir: true },
  test: { environment: "jsdom" },
});
