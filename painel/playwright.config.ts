// O teste de fumaca (npm run e2e): a tela compilada num navegador de
// verdade, com os dados de amostra (scripts/servidor-de-amostra.mjs). Pega
// o que os testes de componente nao pegam: o build quebrado, o CSS que nao
// carregou, a aba que da erro ao navegar.
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  timeout: 30_000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: { baseURL: "http://127.0.0.1:4173", trace: "retain-on-failure" },
  webServer: {
    command: "node scripts/servidor-de-amostra.mjs 4173",
    url: "http://127.0.0.1:4173",
    reuseExistingServer: !process.env.CI,
  },
  projects: [
    { name: "computador", use: { ...devices["Desktop Chrome"] } },
    { name: "celular", use: { ...devices["Pixel 7"] } },
  ],
});
