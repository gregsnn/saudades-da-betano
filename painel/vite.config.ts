// A tela do painel. `npm run dev` abre em http://localhost:5173 e repassa
// /api para o servidor Python (servidor.bat, na porta 8000); `npm run
// build` gera dist/, que o servidor Python entrega em producao.
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// O CSS de cada componente e um modulo (Arquivo.module.css): as classes sao
// dele e nao vazam. No codigo, "bt-passo" vira s.btPasso. Com
// ESTILO_LEGIVEL=1 o build mantem os nomes originais (para comparar o
// estilo de antes e depois de uma mudanca); os testes tambem.
// (o tsconfig nao carrega os tipos do Node so por esta linha)
declare const process: { env: Record<string, string | undefined> };
const legivel = process.env.ESTILO_LEGIVEL === "1";

export default defineConfig({
  plugins: [react()],
  css: {
    modules: {
      localsConvention: "dashesOnly",
      generateScopedName: legivel ? "[local]" : "[local]_[hash:base64:5]",
    },
  },
  server: {
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
  build: { outDir: "dist", emptyOutDir: true },
  test: {
    environment: "jsdom",
    // So os testes de componente; os de navegador (e2e/) sao do Playwright.
    include: ["src/**/*.test.{ts,tsx}"],
    setupFiles: ["src/testes/preparar.ts"],
    css: { include: /.+/, modules: { classNameStrategy: "non-scoped" } },
  },
});
