// A tela nova sem F5 (23/12/2026): de minuto em minuto pergunta qual e a tela
// publicada (o nome do arquivo no index.html muda a cada build) e, se mudou,
// recarrega - mas so com a pessoa parada: nada aberto por cima, nenhum campo em
// uso e 30 segundos sem mexer. A aba e o campeonato estao no endereco e ficam.

import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";

const PARADA_MS = 30_000;
const JA_TENTADA = "tela-nova";

const arquivoDaTela = (html: string) => /\/assets\/index-[^"']+\.js/.exec(html)?.[0] ?? null;

export function podeRecarregar(ultimoGesto: number, agora: number) {
  const campo = document.activeElement?.matches("input, select, textarea") ?? false;
  return !document.querySelector("dialog[open]") && !campo && agora - ultimoGesto > PARADA_MS;
}

export function useTelaNova() {
  const { data: publicada } = useQuery({
    queryKey: ["tela"],
    queryFn: async ({ signal }) => {
      const resposta = await fetch("/", { cache: "no-cache", signal });
      return resposta.ok ? arquivoDaTela(await resposta.text()) : null;
    },
    enabled: import.meta.env.PROD,
    refetchInterval: 60_000,
  });
  useEffect(() => {
    const aberta = arquivoDaTela(document.documentElement.outerHTML);
    // Ja recarregou por esta e ela nao veio: nao fica recarregando.
    if (!publicada || !aberta || publicada === aberta) return;
    if (sessionStorage.getItem(JA_TENTADA) === publicada) return;
    let ultimoGesto = Date.now();
    const gesto = () => {
      ultimoGesto = Date.now();
    };
    const gestos = ["pointerdown", "pointermove", "keydown", "wheel", "touchmove"];
    for (const g of gestos) addEventListener(g, gesto, { passive: true });
    const id = setInterval(() => {
      if (!podeRecarregar(ultimoGesto, Date.now())) return;
      sessionStorage.setItem(JA_TENTADA, publicada);
      location.reload();
    }, 5_000);
    return () => {
      clearInterval(id);
      for (const g of gestos) removeEventListener(g, gesto);
    };
  }, [publicada]);
}
