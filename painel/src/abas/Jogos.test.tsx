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
  vi.unstubAllGlobals();
});

function servidorComOsJogos() {
  return servidorFalso({
    "/api/jogos": lista,
    ...Object.fromEntries(inteiros.map(j => [`/api/jogos/${j.fixture_id}`, j])),
  });
}

test("mostra o esqueleto e depois um card por jogo", async () => {
  servidorComOsJogos();
  const { container } = desenhar(<TelaJogos campeonato={null} />);
  expect(screen.getByRole("status", { name: "Carregando" })).toBeTruthy();
  await waitFor(() => expect(container.querySelectorAll("details.card")).toHaveLength(3));
  expect(screen.getAllByText(primeiro!.home_short).length).toBeGreaterThan(0);
});

test("a busca deixa so o jogo do time digitado", async () => {
  servidorComOsJogos();
  const { container } = desenhar(<TelaJogos campeonato={null} />);
  await waitFor(() => expect(container.querySelectorAll("details.card")).toHaveLength(3));
  fireEvent.change(screen.getByPlaceholderText("Buscar time..."), {
    target: { value: segundo!.home },
  });
  await waitFor(() => expect(container.querySelectorAll("details.card")).toHaveLength(1));
  expect(container.querySelector("details.card")!.textContent).toContain(segundo!.home_short);
});

test("abrir o card busca o jogo inteiro so entao", async () => {
  const pedidos = servidorComOsJogos();
  const { container } = desenhar(<TelaJogos campeonato={null} />);
  await waitFor(() => expect(container.querySelectorAll("details.card")).toHaveLength(3));
  expect(pedidos.some(p => p.startsWith("/api/jogos/"))).toBe(false);

  const card = container.querySelector("details.card") as HTMLDetailsElement;
  card.open = true;
  fireEvent(card, new Event("toggle"));
  await waitFor(() => expect(card.textContent).toContain("Chance de cada coisa acontecer"));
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
