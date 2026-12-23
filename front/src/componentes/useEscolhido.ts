// O item aberto no painel ao lado de uma lista (Jogos, Ao vivo, Bilhetes,
// Ja aconteceram e Revisao): o que a pessoa escolheu, se ainda esta na lista
// (um filtro novo pode te-lo tirado); em tela larga, na falta dele, o
// primeiro - para o painel nao ficar vazio.
//
// No celular o painel abre por cima da lista (emTelaCheia) e se comporta como
// uma tela: a de tras nao rola nem recebe foco, e o Voltar do aparelho (ou o
// Esc) fecha o painel em vez de sair do app (23/12/2026). `painel` e a ref da
// caixa dele.
//
// `ligado`: a aba tem outras vistas sem painel (Bilhetes > Analise).

import { useEffect, useRef, useState } from "react";
import { useMidia } from "./midia";

// Tudo o que esta em volta do painel fica inerte; devolve o desfazer. O
// <dialog> do jogo completo abre por cima, entao fica de fora.
function isolar(painel: HTMLElement) {
  const inertes: Element[] = [];
  for (let e: Element = painel; e.parentElement && e !== document.body; e = e.parentElement)
    for (const irmao of e.parentElement.children)
      if (irmao !== e && irmao.tagName !== "DIALOG" && !irmao.hasAttribute("inert")) {
        irmao.setAttribute("inert", "");
        inertes.push(irmao);
      }
  return () => {
    for (const e of inertes) e.removeAttribute("inert");
  };
}

export function useEscolhido<T, K extends string | number>(
  lista: T[],
  chave: (item: T) => K,
  ligado = true,
) {
  const [escolhido, setEscolhido] = useState<K | null>(null);
  const painel = useRef<HTMLElement>(null);
  const largo = useMidia("(min-width: 1100px)");
  const naLista = lista.find(item => chave(item) === escolhido) ?? null;
  const ativo = naLista ?? (largo ? (lista[0] ?? null) : null);
  const emTelaCheia = ligado && naLista !== null && !largo;
  useEffect(() => {
    if (!emTelaCheia) return;
    const linha = document.activeElement;
    const caixa = painel.current;
    const soltar = caixa && isolar(caixa);
    caixa?.focus({ preventScroll: true });
    const aoVoltar = () => setEscolhido(null);
    const aoTeclar = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !document.querySelector("dialog[open]")) history.back();
    };
    document.body.classList.add("gaveta-aberta");
    history.pushState({ painel: true }, "");
    addEventListener("popstate", aoVoltar);
    addEventListener("keydown", aoTeclar);
    return () => {
      removeEventListener("popstate", aoVoltar);
      removeEventListener("keydown", aoTeclar);
      document.body.classList.remove("gaveta-aberta");
      soltar?.();
      if (linha instanceof HTMLElement) linha.focus({ preventScroll: true });
    };
  }, [emTelaCheia]);
  const fechar = () => {
    setEscolhido(null);
    if (emTelaCheia) history.back();
  };
  return { ativo, emTelaCheia, painel, escolher: setEscolhido, fechar };
}
