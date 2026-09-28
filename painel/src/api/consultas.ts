// As consultas ao servidor, pelo TanStack Query: ele guarda cada resposta,
// reaproveita entre as abas (Jogos e Bilhetes usam o mesmo jogos.json),
// pergunta de novo quando a pessoa volta para a aba do navegador e repete
// sozinho se a rede falhar.

import { useQuery } from "@tanstack/react-query";
import type {
  AoVivo, Bilhetes, Desempenho, Jogo, JogoDaLista, JogoDetalhado, Meta, Resultados, Revisao,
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

// Os dados do pipeline mudam de 2 em 2 horas, e os bilhetes ao vivo de 30
// em 30 minutos: cinco minutos "frescos" e depois pergunta de novo - ao
// voltar para a tela E, com ela aberta e visivel, sozinho a cada cinco
// minutos (o servidor responde 304 se nada mudou). Sem isso, a aba aberta
// ha horas mostrava bilhetes com os nomes de antes (27/09/2026).
const CINCO_MINUTOS = 5 * 60 * 1000;

function useAba<T>(aba: string) {
  return useQuery({
    queryKey: ["aba", aba],
    queryFn: () => buscar<T>(`/api/${aba}`),
    staleTime: CINCO_MINUTOS,
    refetchInterval: CINCO_MINUTOS,
    refetchIntervalInBackground: false,
  });
}

export const useMeta = () => useAba<Meta>("meta");
// A lista so com o que o card fechado mostra (saida/contrato.CAMPOS_DA_LISTA);
// o jogo inteiro vem com useJogoInteiro, quando o card abre.
export const useJogos = () => useAba<JogoDaLista[]>("jogos");
export const useResultados = () => useAba<Resultados>("resultados");
export const useRevisao = () => useAba<Revisao>("revisao");
export const useDesempenho = () => useAba<Desempenho>("desempenho");
export const useBilhetes = () => useAba<Bilhetes>("bilhetes");

// Um dos proximos jogos com tudo (intervalos, forma, extras, elenco): so
// quando o card abre na aba Jogos.
export function useJogoInteiro(id: number) {
  return useQuery({
    queryKey: ["jogo-inteiro", id],
    queryFn: () => buscar<Jogo>(`/api/jogos/${id}`),
    staleTime: CINCO_MINUTOS,
  });
}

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
