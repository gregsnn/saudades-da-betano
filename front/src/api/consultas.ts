// As consultas ao servidor, pelo TanStack Query: ele guarda cada resposta,
// reaproveita entre as abas (Jogos e Bilhetes usam o mesmo jogos.json),
// pergunta de novo quando a pessoa volta para a aba do navegador e repete
// sozinho se a rede falhar.

import { useQuery } from "@tanstack/react-query";
import { z } from "zod/mini";
import * as contrato from "./contrato.zod";
import { avisarErro } from "./telemetria";
import type {
  AoVivo,
  Bilhetes,
  Desempenho,
  Jogo,
  JogoDaLista,
  JogoDetalhado,
  Meta,
  Resultados,
  Revisao,
} from "./tipos";

export class ErroDoServidor extends Error {}

// A resposta que nao cumpre o contrato (saida/contrato, no Python; em zod,
// contrato.zod.ts). Em desenvolvimento e nos testes vira erro na hora - a
// tela mostra onde; publicada, a tela segue com o que chegou (quase sempre
// um campo novo ou a mais nao impede o desenho) e o servidor fica sabendo
// pela telemetria, com o caminho do campo.
export class ForaDoContrato extends Error {}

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
// deixava o esqueleto na tela para sempre. 20 s cobre o Render acordando
// devagar sem deixar ninguem esperando o infinito.
const PRAZO = 20_000;

async function buscar<T>(
  caminho: string,
  esquema: z.ZodMiniType,
  cancelado?: AbortSignal,
): Promise<T> {
  const controle = new AbortController();
  const prazo = setTimeout(
    () => controle.abort(new ErroDoServidor("o servidor demorou demais para responder")),
    PRAZO,
  );
  // Trocou de tela antes de chegar (o TanStack cancela): cancela aqui tambem.
  cancelado?.addEventListener("abort", () => controle.abort(cancelado.reason));
  try {
    return conferir<T>(caminho, esquema, await pedir(caminho, controle.signal));
  } catch (erro) {
    throw controle.signal.aborted && controle.signal.reason instanceof ErroDoServidor
      ? controle.signal.reason
      : erro;
  } finally {
    clearTimeout(prazo);
  }
}

async function pedir(caminho: string, sinal: AbortSignal): Promise<unknown> {
  const resposta = await fetch(caminho, { cache: "no-cache", signal: sinal });
  if (!resposta.ok) {
    let motivo = resposta.statusText;
    try {
      motivo = ((await resposta.json()) as { detail?: string }).detail ?? motivo;
    } catch {
      // corpo que nao e JSON: fica o statusText
    }
    throw new ErroDoServidor(motivo);
  }
  return resposta.json();
}

// Os dados do pipeline mudam de 2 em 2 horas, e os bilhetes ao vivo de 30
// em 30 minutos: cinco minutos "frescos" e depois pergunta de novo - ao
// voltar para a tela E, com ela aberta e visivel, sozinho a cada cinco
// minutos (o servidor responde 304 se nada mudou). Sem isso, a aba aberta
// ha horas mostrava bilhetes com os nomes de antes (27/09/2026).
const CINCO_MINUTOS = 5 * 60 * 1000;

function useAba<T>(aba: string, esquema: z.ZodMiniType) {
  return useQuery({
    queryKey: ["aba", aba],
    queryFn: ({ signal }) => buscar<T>(`/api/${aba}`, esquema, signal),
    staleTime: CINCO_MINUTOS,
    refetchInterval: CINCO_MINUTOS,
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

// Um dos proximos jogos com tudo (intervalos, forma, extras, elenco): so
// quando o card abre na aba Jogos.
export function useJogoInteiro(id: number | null) {
  return useQuery({
    queryKey: ["jogo-inteiro", id],
    enabled: id !== null,
    queryFn: ({ signal }) => buscar<Jogo>(`/api/jogos/${id}`, contrato.Jogo, signal),
    staleTime: CINCO_MINUTOS,
  });
}

// Um jogo inteiro, do banco (servidor/jogo.py): so quando o modal abre.
export function useJogo(id: number | null) {
  return useQuery({
    queryKey: ["jogo", id],
    queryFn: ({ signal }) =>
      buscar<JogoDetalhado>(`/api/jogo/${id}`, contrato.JogoDetalhado, signal),
    enabled: id !== null,
    staleTime: CINCO_MINUTOS,
  });
}

// O ao vivo e relido a cada 30 segundos, com qualquer aba aberta: e o que
// acende o ponto vermelho na aba quando tem jogo rolando. Com a aba Ao vivo
// aberta e jogo rolando (`rapido`), a cada 10 segundos (05/10/2026: com o
// servidor lendo a cada 30 s, o placar chega em ~20 s, contra ate ~2 min
// antes). A resposta sai da memoria do servidor: perguntar e barato; ele so
// le o placar de verdade quando ja passou a hora da proxima leitura.
const RODANDO = new Set(["1t", "intervalo", "2t"]);

export function useAoVivo(rapido = false) {
  return useQuery({
    queryKey: ["ao-vivo"],
    queryFn: ({ signal }) => buscar<AoVivo>("/api/ao-vivo", contrato.AoVivo, signal),
    refetchInterval: consulta =>
      rapido && consulta.state.data?.jogos.some(j => RODANDO.has(j.fase)) ? 10_000 : 30_000,
    refetchIntervalInBackground: false,
  });
}
