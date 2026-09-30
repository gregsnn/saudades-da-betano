// A tela inteira de pe: cada aba abre sem erro, o card do jogo abre, o modal
// abre, e no celular o menu vira gaveta.
import { expect, type Page, test } from "@playwright/test";

// Erro no console ou erro mandado a telemetria reprova o teste.
function vigiarErros(pagina: Page) {
  const erros: string[] = [];
  pagina.on("pageerror", e => erros.push(e.message));
  pagina.on("console", m => {
    if (m.type() === "error") erros.push(m.text());
  });
  pagina.on("request", r => {
    if (r.url().includes("/api/telemetria") && (r.postData() ?? "").includes('"erro"')) {
      erros.push(`telemetria: ${r.postData()}`);
    }
  });
  return erros;
}

const ABAS: [string, RegExp][] = [
  ["jogos", /^gols esperados$/],
  ["ao-vivo", /ver o jogo completo/],
  ["bilhetes", /Banca/],
  ["resultados", /Rodada|rodada/],
  ["revisao", /Revis|revis/],
  ["desempenho", /calibra/i],
];

for (const [aba, texto] of ABAS) {
  test(`a aba ${aba} abre sem erro`, async ({ page }) => {
    const erros = vigiarErros(page);
    await page.goto(`/#${aba}`);
    await expect(page.getByText(texto).first()).toBeVisible();
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    expect(erros).toEqual([]);
  });
}

test("o card do jogo abre com o corpo", async ({ page }) => {
  const erros = vigiarErros(page);
  await page.goto("/#jogos");
  const card = page.locator("details").first();
  await card.locator("summary").click();
  await expect(card.getByText("Chance de cada coisa acontecer")).toBeVisible();
  expect(erros).toEqual([]);
});

test("o modal do jogo abre pelo ao vivo e fecha", async ({ page }) => {
  const erros = vigiarErros(page);
  await page.goto("/#ao-vivo");
  await page.getByRole("button", { name: "Ver o jogo" }).first().click();
  const modal = page.locator("dialog[open]");
  await expect(modal).toBeVisible();
  await expect(modal.getByText(/Os mais prováveis/)).toBeVisible();
  await modal.getByRole("button", { name: "Fechar" }).click();
  await expect(modal).toHaveCount(0);
  expect(erros).toEqual([]);
});

test("no celular o menu vira gaveta", async ({ page, isMobile }) => {
  test.skip(!isMobile, "so no celular");
  await page.goto("/#jogos");
  await page.getByRole("button", { name: "Abrir o menu" }).click();
  await expect(page.getByRole("navigation", { name: "Seções do painel" })).toBeInViewport();
});
