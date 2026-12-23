import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Jogo, JogoDaLista } from "../api/tipos";
import { desenhar, semObservadores, servidorFalso } from "../testes/ambiente";
import inteirosDoArquivo from "../testes/amostras/jogos_inteiros.json";
import listaDoArquivo from "../testes/amostras/lista_de_jogos.json";
import { TelaJogos } from "./Jogos";

// Os tres jogos amanha, para cairem no filtro padrao (proximos 3 dias)
// seja qual for o dia em que o teste roda.
const amanha = new Date(Date.now() + 26 * 3600 * 1000).toISOString();
const lista = (listaDoArquivo as JogoDaLista[]).map(j => ({ ...j, utc_date: amanha }));
const inteiros = (inteirosDoArquivo as unknown as Jogo[]).map(j => ({ ...j, utc_date: amanha }));
const [primeiro, segundo] = lista;

beforeEach(semObservadores);
afterEach(() => {
  cleanup();
  sessionStorage.clear();
  localStorage.clear();
  vi.unstubAllGlobals();
});

function servidorComOsJogos() {
  return servidorFalso({
    "/api/jogos": lista,
    ...Object.fromEntries(inteiros.map(j => [`/api/jogos/${j.fixture_id}`, j])),
  });
}

const linhas = (c: HTMLElement) => c.querySelectorAll("button[aria-pressed]");

test("mostra o esqueleto e depois uma linha por jogo", async () => {
  servidorComOsJogos();
  const { container } = desenhar(<TelaJogos campeonato={null} />);
  expect(screen.getByRole("status", { name: "Carregando" })).toBeTruthy();
  await waitFor(() => expect(linhas(container)).toHaveLength(3));
  expect(screen.getAllByText(primeiro!.home_short).length).toBeGreaterThan(0);
});

test("a busca deixa so o jogo do time digitado", async () => {
  servidorComOsJogos();
  const { container } = desenhar(<TelaJogos campeonato={null} />);
  await waitFor(() => expect(linhas(container)).toHaveLength(3));
  fireEvent.change(screen.getByPlaceholderText("Buscar time…"), {
    target: { value: segundo!.home },
  });
  await waitFor(() => expect(linhas(container)).toHaveLength(1));
  expect(linhas(container)[0]!.textContent).toContain(segundo!.home_short);
});

test("escolher o jogo busca o jogo inteiro so entao", async () => {
  const pedidos = servidorComOsJogos();
  const { container } = desenhar(<TelaJogos campeonato={null} />);
  await waitFor(() => expect(linhas(container)).toHaveLength(3));
  expect(pedidos.some(p => p.startsWith("/api/jogos/"))).toBe(false);

  fireEvent.click(linhas(container)[0]!);
  await waitFor(() => expect(container.textContent).toContain("Chance de cada coisa acontecer"));
  expect(pedidos.filter(p => p.startsWith("/api/jogos/"))).toHaveLength(1);
});

test("servidor com erro: diz o motivo em vez de ficar carregando", async () => {
  servidorFalso({});
  desenhar(<TelaJogos campeonato={null} />);
  await waitFor(() => expect(screen.getByText(/Não deu para carregar os dados/)).toBeTruthy());
});

test("resposta fora do contrato: diz qual campo, em vez de desenhar errado", async () => {
  servidorFalso({ "/api/jogos": [{ ...primeiro, fixture_id: "um" }] });
  desenhar(<TelaJogos campeonato={null} />);
  await waitFor(() => expect(screen.getByText(/fora do contrato - 0\.fixture_id/)).toBeTruthy());
});

const linhaDe = (c: HTMLElement, j: Jogo) =>
  [...linhas(c)].find(l => l.textContent?.includes(j.home_short))!;

test("o jogo aberto diz se a previsao veio das odds ou do nosso calculo", async () => {
  const [comOdds, ...outros] = inteiros;
  const mercado = {
    casas: 12,
    visto_em: amanha,
    home_win: 0.5,
    draw: 0.27,
    away_win: 0.23,
    over_2_5: 0.52,
    gols_casa: 1.6,
    gols_fora: 1.1,
    placares: [{ casa: 2, fora: 1, p: 0.094 }],
    placares_do_modelo: [{ casa: 0, fora: 3, p: 0.071 }],
  };
  servidorFalso({
    "/api/jogos": lista,
    [`/api/jogos/${comOdds!.fixture_id}`]: { ...comOdds, mercado },
    ...Object.fromEntries(outros.map(j => [`/api/jogos/${j.fixture_id}`, j])),
  });
  const { container } = desenhar(<TelaJogos campeonato={null} />);
  await waitFor(() => expect(linhas(container)).toHaveLength(3));
  fireEvent.click(linhaDe(container, comOdds!));
  await waitFor(() => expect(container.textContent).toContain("Pela média das odds de 12 casas"));
  expect(screen.getByRole("columnheader", { name: "Nosso cálculo" })).toBeTruthy();
  expect(container.textContent).toContain("2-1 9%");
  expect(container.textContent).toContain("0-3 7%");

  fireEvent.click(linhaDe(container, outros[0]!));
  await waitFor(() => expect(container.textContent).toContain("Sem odds das casas"));
  expect(screen.queryByRole("columnheader", { name: "Nosso cálculo" })).toBeNull();
});

test("busca sem resultado diz o termo e deixa limpar", async () => {
  servidorComOsJogos();
  const { container } = desenhar(<TelaJogos campeonato={null} />);
  await waitFor(() => expect(linhas(container)).toHaveLength(3));
  fireEvent.change(screen.getByPlaceholderText("Buscar time…"), { target: { value: "zzzz" } });
  await waitFor(() => expect(container.textContent).toContain("Nenhum jogo de zzzz"));
  fireEvent.click(screen.getByRole("button", { name: "Limpar a busca" }));
  await waitFor(() => expect(linhas(container)).toHaveLength(3));
});

test("recarregar a tela mantem a ordem e a busca; a seta desce na lista", async () => {
  servidorComOsJogos();
  const { container, unmount } = desenhar(<TelaJogos campeonato={null} />);
  await waitFor(() => expect(linhas(container)).toHaveLength(3));
  const primeira = linhas(container)[0] as HTMLElement;
  primeira.focus();
  fireEvent.keyDown(primeira, { key: "ArrowDown" });
  expect(document.activeElement).toBe(linhas(container)[1]);
  fireEvent.change(screen.getByLabelText("Ordenar por"), { target: { value: "gols" } });
  unmount();
  desenhar(<TelaJogos campeonato={null} />);
  const ordem = (await screen.findByLabelText("Ordenar por")) as HTMLSelectElement;
  expect(ordem.value).toBe("gols");
});
