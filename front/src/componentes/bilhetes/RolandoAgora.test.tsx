import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import type { Bilhete, JogoAoVivo } from "../../api/tipos";
import { RolandoAgora } from "./RolandoAgora";

afterEach(cleanup);

const bilhete = { selecoes: [{ fixture_id: 1 }, { fixture_id: 2 }] } as unknown as Bilhete;

function jogo(id: number, placar: [number, number], minuto: string, golsNoMinuto: string[] = []) {
  return {
    id,
    casa: `Casa${id}`,
    fora: `Fora${id}`,
    fase: "2t",
    rolando: true,
    minuto,
    placar,
    eventos: golsNoMinuto.map(m => ({ tipo: "gol", minuto: m })),
  } as unknown as JogoAoVivo;
}

const mapa = (...js: JogoAoVivo[]) => new Map(js.map(j => [j.id, j]));

test("lista os jogos rolando com minuto e placar, duas vezes (o letreiro emenda)", () => {
  const { container } = render(
    <RolandoAgora bilhetes={[bilhete]} jogos={mapa(jogo(1, [1, 0], "33'"))} />,
  );
  const itens = [...container.querySelectorAll("li")];
  expect(itens).toHaveLength(2);
  expect(itens[0]!.textContent).toBe("Casa11–0Fora133'");
  expect(screen.queryByText("GOL")).toBeNull();
});

test("nao aparece sem jogo rolando", () => {
  const acabou = {
    ...jogo(1, [1, 0], "90'"),
    fase: "fim",
    rolando: false,
  } as unknown as JogoAoVivo;
  const { container } = render(<RolandoAgora bilhetes={[bilhete]} jogos={mapa(acabou)} />);
  expect(container.textContent).toBe("");
});

test("gol saido ha ate 2 minutos de jogo ganha a etiqueta", () => {
  render(<RolandoAgora bilhetes={[bilhete]} jogos={mapa(jogo(1, [1, 0], "33'", ["32'"]))} />);
  expect(screen.getAllByText("GOL").length).toBeGreaterThan(0);
});

test("gol antigo nao ganha etiqueta", () => {
  render(<RolandoAgora bilhetes={[bilhete]} jogos={mapa(jogo(1, [1, 0], "60'", ["20'"]))} />);
  expect(screen.queryByText("GOL")).toBeNull();
});

test("placar que sobe entre duas leituras ganha a etiqueta", () => {
  const { rerender } = render(
    <RolandoAgora bilhetes={[bilhete]} jogos={mapa(jogo(2, [0, 0], "10'"))} />,
  );
  expect(screen.queryByText("GOL")).toBeNull();
  rerender(<RolandoAgora bilhetes={[bilhete]} jogos={mapa(jogo(2, [0, 1], "11'"))} />);
  expect(screen.getAllByText("GOL").length).toBeGreaterThan(0);
});
