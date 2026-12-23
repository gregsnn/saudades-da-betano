import { afterEach, expect, test } from "vitest";
import { podeRecarregar } from "./versao";

afterEach(() => {
  document.body.innerHTML = "";
});

test("a tela nova so entra com a pessoa parada", () => {
  expect(podeRecarregar(0, 31_000)).toBe(true);
  expect(podeRecarregar(10_000, 31_000)).toBe(false);
});

test("nao recarrega com o modal aberto nem com um campo em uso", () => {
  document.body.innerHTML = "<dialog open></dialog>";
  expect(podeRecarregar(0, 31_000)).toBe(false);
  document.body.innerHTML = "<input>";
  document.querySelector("input")?.focus();
  expect(podeRecarregar(0, 31_000)).toBe(false);
});
