// As consultas ao servidor, pelo TanStack Query: ele guarda cada resposta,
// reaproveita entre as abas (Jogos e Destaques usam o mesmo jogos.json),
// pergunta de novo quando a pessoa volta para a aba do navegador e repete
// sozinho se a rede falhar.

import { useQuery } from "@tanstack/react-query";
import type {
  AoVivo, Bilhetes, Desempenho, Destaques, Jogo, JogoDetalhado, Meta, Resultados, Revisao,
} from "./tipos";

export class ErroDoServidor extends Error {}

async function buscar<T>(caminho: string): Promise<T> {
  const resposta = await fetch(caminho, { cache: "no-cache" });
  if (!resposta.ok) {
    let motivo = resposta.statusText;
    try {
      motivo = ((await resposta.json()) as { detail?: string }).detail ?? motivo;
    } catch {
      // corpo que nao e JSON: fica o statusText
    }
    throw new ErroDoServidor(motivo);
  }
  return (await resposta.json()) as T;
}

// Os dados do pipeline mudam de 3 em 3 horas: cinco minutos "frescos" e
// depois pergunta de novo (o servidor responde 304 se nada mudou).
const CINCO_MINUTOS = 5 * 60 * 1000;

function useAba<T>(aba: string) {
  return useQuery({
    queryKey: ["aba", aba],
    queryFn: () => buscar<T>(`/api/${aba}`),
    staleTime: CINCO_MINUTOS,
  });
}

export const useMeta = () => useAba<Meta>("meta");
export const useJogos = () => useAba<Jogo[]>("jogos");
export const useDestaques = () => useAba<Destaques>("destaques");
export const useResultados = () => useAba<Resultados>("resultados");
export const useRevisao = () => useAba<Revisao>("revisao");
export const useDesempenho = () => useAba<Desempenho>("desempenho");
export const useBilhetes = () => useAba<Bilhetes>("bilhetes");

// Um jogo inteiro, do banco (servidor/jogo.py): so quando o modal abre.
export function useJogo(id: number | null) {
  return useQuery({
    queryKey: ["jogo", id],
    queryFn: () => buscar<JogoDetalhado>(`/api/jogo/${id}`),
    enabled: id !== null,
    staleTime: CINCO_MINUTOS,
  });
}

// O ao vivo e relido a cada 30 segundos, com qualquer aba aberta: e o que
// acende o ponto vermelho na aba quando tem jogo rolando. O servidor so le o
// placar de verdade quando ja passou a hora da proxima leitura.
export function useAoVivo() {
  return useQuery({
    queryKey: ["ao-vivo"],
    queryFn: () => buscar<AoVivo>("/api/ao-vivo"),
    refetchInterval: 30_000,
    refetchIntervalInBackground: false,
  });
}
