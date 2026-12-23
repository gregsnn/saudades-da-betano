// A tela inteira de pe: cada aba abre sem erro, o card do jogo abre, o modal
// abre, a foto do bilhete sai, e no celular o menu vira gaveta.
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
  ["jogos", /^gols$/],
  // A amostra e antiga: a tela diz que a leitura venceu, em vez de "agora".
  ["ao-vivo", /Rolando na última leitura/],
  ["bilhetes", /Prometido × aconteceu/],
  ["resultados", /^gols por jogo$/],
  ["revisao", /jogos? conferidos?/],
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

test("as tres vistas do que ja aconteceu trocam pelos botoes", async ({ page }) => {
  const erros = vigiarErros(page);
  await page.goto("/#resultados");
  const vistas = page.getByRole("navigation", { name: "O que ver" });
  await vistas.getByRole("link", { name: "Acerto do modelo" }).click();
  await expect(page).toHaveURL(/#desempenho$/);
  await expect(page.getByText(/calibra/i).first()).toBeVisible();
  await vistas.getByRole("link", { name: "Placares" }).click();
  await expect(page).toHaveURL(/#resultados$/);
  expect(erros).toEqual([]);
});

test("escolher um jogo abre o painel com o corpo", async ({ page }) => {
  const erros = vigiarErros(page);
  await page.goto("/#jogos");
  await page.locator("button[aria-pressed]").first().click();
  await expect(page.getByText("Chance de cada coisa acontecer")).toBeVisible();
  expect(erros).toEqual([]);
});

test("o modal do jogo abre pelo ao vivo e fecha", async ({ page }) => {
  const erros = vigiarErros(page);
  await page.goto("/#ao-vivo");
  await page.locator("button[aria-pressed]").first().click();
  await page.getByRole("button", { name: /ver o jogo completo/ }).click();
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

test("a foto do bilhete sai e vai para a area de transferencia", async ({ page }) => {
  const erros = vigiarErros(page);
  // Sem o compartilhar do sistema nem a area de transferencia de verdade:
  // a imagem fica guardada na pagina, para o teste conferir.
  await page.addInitScript(() => {
    const w = window as unknown as { __fotos: Blob[] };
    w.__fotos = [];
    Object.defineProperty(navigator, "canShare", { value: undefined });
    Object.defineProperty(navigator, "clipboard", {
      value: {
        write: async (itens: ClipboardItem[]) => {
          for (const item of itens) w.__fotos.push(await item.getType("image/png"));
        },
      },
    });
  });
  await page.goto("/#bilhetes");
  // O card do bilhete fica no painel: no celular, so depois de escolher um.
  await page.locator("details button[aria-pressed]").first().click();
  await page.getByRole("button", { name: "Compartilhar a foto do bilhete" }).first().click();
  await expect(page.getByRole("status").filter({ hasText: "Imagem copiada" })).toBeVisible();
  const tamanho = await page.evaluate(
    () => (window as unknown as { __fotos: Blob[] }).__fotos[0]?.size ?? 0,
  );
  expect(tamanho).toBeGreaterThan(10_000);
  expect(erros).toEqual([]);
});

test("o Voltar do navegador fecha o jogo aberto, sem sair da aba", async ({ page, isMobile }) => {
  test.skip(!isMobile, "so no celular o painel abre por cima da lista");
  await page.goto("/#jogos");
  await page.locator("button[aria-pressed]").first().click();
  const voltar = page.getByRole("button", { name: "Voltar à lista" });
  await expect(voltar).toBeVisible();
  await page.goBack();
  await expect(voltar).toBeHidden();
  await expect(page).toHaveURL(/#jogos$/);
  // E o botao da tela nao deixa historico sobrando.
  await page.locator("button[aria-pressed]").first().click();
  await voltar.click();
  await expect(voltar).toBeHidden();
  await expect(page).toHaveURL(/#jogos$/);
});

test("montar o proprio bilhete: escolhe o palpite e ve a conta", async ({ page }) => {
  const erros = vigiarErros(page);
  await page.goto("/#bilhetes");
  await page.getByRole("tab", { name: "Montar o meu" }).click();
  await page.locator("button[aria-expanded=false]", { hasText: " x " }).first().click();
  await page.locator("fieldset button").first().click();
  const bilhete = page.getByRole("form", { name: "Seu bilhete" });
  await expect(bilhete.getByText("40,0%")).toBeVisible();
  await expect(bilhete.getByRole("button", { name: "Guardar bilhete" })).toBeEnabled();
  expect(erros).toEqual([]);
});
