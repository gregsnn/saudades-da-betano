// As consultas ao servidor, pelo TanStack Query: ele guarda cada resposta,
// reaproveita entre as abas (Jogos e Bilhetes usam o mesmo jogos.json),
// pergunta de novo quando a pessoa volta para a aba do navegador e repete
// sozinho se a rede falhar.

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod/mini";
import * as contrato from "./contrato.zod";
import { avisarErro } from "./telemetria";
import type {
  AoVivo,
  BilheteGuardado,
  Bilhetes,
  CotacaoDaCasa,
  Desempenho,
  Jogo,
  JogoDaLista,
  JogoDetalhado,
  Meta,
  PalpitesDoJogo,
  PedidoDeBilhete,
  PreviaDoBilhete,
  Resultados,
  Revisao,
} from "./tipos";

class ErroDoServidor extends Error {}

// A resposta que nao cumpre o contrato (saida/contrato, no Python; em zod,
// contrato.zod.ts). Em desenvolvimento e nos testes vira erro na hora - a
// tela mostra onde; publicada, a tela segue com o que chegou (quase sempre
// um campo novo ou a mais nao impede o desenho) e o servidor fica sabendo
// pela telemetria, com o caminho do campo.
class ForaDoContrato extends Error {}

function conferir<T>(caminho: string, esquema: z.ZodMiniType, dados: unknown): T {
  const lido = esquema.safeParse(dados);
  if (lido.success) return dados as T;
  const [primeiro] = lido.error.issues;
  const onde = primeiro ? `${primeiro.path.join(".") || "(raiz)"}: ${primeiro.message}` : "";
  const erro = new ForaDoContrato(`${caminho} fora do contrato - ${onde}`);
  if (import.meta.env.DEV || import.meta.env.MODE === "test") throw erro;
  avisarErro("contrato", erro);
  return dados as T;
}

// Quanto um pedido pode demorar: passou disso, desiste e o TanStack tenta de
// novo (retry, main.tsx). Sem prazo, um pedido que o servidor segurou
// deixava o esqueleto na tela para sempre. 20 s cobre o ao vivo
// demorado sem deixar ninguem esperando o infinito.
const PRAZO = 20_000;

async function buscar<T>(
  caminho: string,
  esquema: z.ZodMiniType,
  cancelado?: AbortSignal,
  envio?: RequestInit,
): Promise<T> {
  const controle = new AbortController();
  const prazo = setTimeout(
    () => controle.abort(new ErroDoServidor("o servidor demorou demais para responder")),
    PRAZO,
  );
  // Trocou de tela antes de chegar (o TanStack cancela): cancela aqui tambem.
  cancelado?.addEventListener("abort", () => controle.abort(cancelado.reason));
  try {
    return conferir<T>(caminho, esquema, await pedir(caminho, controle.signal, envio));
  } catch (erro) {
    throw controle.signal.aborted && controle.signal.reason instanceof ErroDoServidor
      ? controle.signal.reason
      : erro;
  } finally {
    clearTimeout(prazo);
  }
}

async function pedir(caminho: string, sinal: AbortSignal, envio?: RequestInit): Promise<unknown> {
  const resposta = await fetch(caminho, { cache: "no-cache", signal: sinal, ...envio });
  if (!resposta.ok) {
    let motivo = resposta.statusText;
    try {
      const { detail } = (await resposta.json()) as { detail?: unknown };
      if (typeof detail === "string") motivo = detail;
    } catch {
      // corpo que nao e JSON: fica o statusText
    }
    throw new ErroDoServidor(motivo);
  }
  return resposta.status === 204 ? null : resposta.json();
}

// Os dados do pipeline mudam de hora em hora, e os bilhetes ao vivo de 10
// em 10 minutos: um minuto "fresco" e depois pergunta de novo - ao
// voltar para a tela E, com ela aberta e visivel, sozinho a cada
// minuto (o servidor, na mesma maquina, responde 304 se nada mudou). Sem isso, a aba aberta
// ha horas mostrava bilhetes com os nomes de antes (27/09/2026).
const UM_MINUTO = 60 * 1000;

function useAba<T>(aba: string, esquema: z.ZodMiniType) {
  return useQuery({
    queryKey: ["aba", aba],
    queryFn: ({ signal }) => buscar<T>(`/api/${aba}`, esquema, signal),
    staleTime: UM_MINUTO,
    refetchInterval: UM_MINUTO,
    refetchIntervalInBackground: false,
  });
}

export const useMeta = () => useAba<Meta>("meta", contrato.Meta);
// A lista so com o que o card fechado mostra (saida/contrato.CAMPOS_DA_LISTA);
// o jogo inteiro vem com useJogoInteiro, quando o card abre.
export const useJogos = () => useAba<JogoDaLista[]>("jogos", z.array(contrato.JogoDaLista));
export const useResultados = () => useAba<Resultados>("resultados", contrato.Resultados);
export const useRevisao = () => useAba<Revisao>("revisao", contrato.Revisao);
export const useDesempenho = () => useAba<Desempenho>("desempenho", contrato.Desempenho);
export const useBilhetes = () => useAba<Bilhetes>("bilhetes", contrato.Bilhetes);

// Um dos proximos jogos com tudo (intervalos, forma, elenco): so
// quando o card abre na aba Jogos.
export function useJogoInteiro(id: number | null) {
  return useQuery({
    queryKey: ["jogo-inteiro", id],
    enabled: id !== null,
    queryFn: ({ signal }) => buscar<Jogo>(`/api/jogos/${id}`, contrato.Jogo, signal),
    staleTime: UM_MINUTO,
    refetchInterval: UM_MINUTO,
  });
}

// Um jogo inteiro, do banco (servidor/jogo.py): so quando o modal abre.
export function useJogo(id: number | null) {
  return useQuery({
    queryKey: ["jogo", id],
    queryFn: ({ signal }) =>
      buscar<JogoDetalhado>(`/api/jogo/${id}`, contrato.JogoDetalhado, signal),
    enabled: id !== null,
    staleTime: UM_MINUTO,
    refetchInterval: UM_MINUTO,
  });
}

// A cotacao da casa contra a chance do bilhete (a conta e do servidor). Sem
// cotacao digitada, so a minima e o aviso. Enquanto a nova nao chega, fica a
// resposta anterior: a tela so mostra o veredito da cotacao que esta no campo.
export function useCotacao(id: string, cotacao: number | null) {
  return useQuery({
    queryKey: ["cotacao", id, cotacao],
    queryFn: ({ signal }) =>
      buscar<CotacaoDaCasa>(
        `/api/cotacao/${id}${cotacao === null ? "" : `?cotacao=${cotacao}`}`,
        contrato.CotacaoDaCasa,
        signal,
      ),
    placeholderData: keepPreviousData,
    staleTime: UM_MINUTO,
    refetchInterval: UM_MINUTO,
  });
}

// --- montar o proprio bilhete (abas/MontarBilhete.tsx) ---

export function usePalpites(id: number) {
  return useQuery({
    queryKey: ["palpites", id],
    queryFn: ({ signal }) =>
      buscar<PalpitesDoJogo>(`/api/palpites/${id}`, contrato.PalpitesDoJogo, signal),
    staleTime: UM_MINUTO,
  });
}

const mandar = (pedido: PedidoDeBilhete): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    nome: pedido.nome,
    palpites: pedido.palpites.map(({ fixture_id, chave }) => ({ fixture_id, chave })),
  }),
});

// A conta do bilhete como esta. A recusa ("nao acontecem juntos") e resposta,
// nao falha: nao tenta de novo.
export function usePrevia(palpites: PedidoDeBilhete["palpites"]) {
  return useQuery({
    queryKey: ["previa", palpites.map(p => `${p.fixture_id}:${p.chave}`)],
    enabled: palpites.length > 0,
    queryFn: ({ signal }) =>
      buscar<PreviaDoBilhete>(
        "/api/bilhetes/previa",
        contrato.PreviaDoBilhete,
        signal,
        mandar({ palpites }),
      ),
    placeholderData: keepPreviousData,
    retry: false,
    staleTime: UM_MINUTO,
    refetchInterval: UM_MINUTO,
  });
}

// Guardou ou apagou: a lista de bilhetes vem de novo antes de seguir.
export function useGuardarBilhete() {
  const consultas = useQueryClient();
  return useMutation({
    mutationFn: (pedido: PedidoDeBilhete) =>
      buscar<BilheteGuardado>("/api/bilhetes", contrato.BilheteGuardado, undefined, mandar(pedido)),
    onSuccess: () => consultas.invalidateQueries({ queryKey: ["aba", "bilhetes"] }),
  });
}

export function useApagarBilhete() {
  const consultas = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      buscar<null>(`/api/bilhetes/${id}`, z.null(), undefined, { method: "DELETE" }),
    onSuccess: () => consultas.invalidateQueries({ queryKey: ["aba", "bilhetes"] }),
  });
}

// O ao vivo e relido a cada 30 segundos, com qualquer aba aberta: e o que
// acende o ponto vermelho na aba quando tem jogo rolando. Com jogo rolando, a
// cada 10 segundos, em qualquer aba (23/12/2026: os bilhetes esperavam 30). A resposta sai da memoria do servidor: perguntar e barato; ele so
// le o placar de verdade quando ja passou a hora da proxima leitura.

export function useAoVivo() {
  return useQuery({
    queryKey: ["ao-vivo"],
    queryFn: ({ signal }) => buscar<AoVivo>("/api/ao-vivo", contrato.AoVivo, signal),
    refetchInterval: consulta =>
      consulta.state.data?.jogos?.some(j => j.rolando) ? 10_000 : 30_000,
    refetchIntervalInBackground: false,
  });
}
