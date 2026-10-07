// O item aberto no painel ao lado de uma lista (Resultados e Revisao): o que a
// pessoa escolheu, se ainda esta na lista (um filtro novo pode te-lo tirado);
// em tela larga, na falta dele, o primeiro - para o painel nao ficar vazio.
// No celular o painel abre por cima da lista (emTelaCheia), e a pagina de
// tras nao rola.

import { useEffect, useState } from "react";
import { useMidia } from "./midia";

export function useEscolhido<T>(lista: T[], chave: (item: T) => string) {
  const [escolhido, setEscolhido] = useState<string | null>(null);
  const largo = useMidia("(min-width: 1100px)");
  const naLista = lista.find(item => chave(item) === escolhido) ?? null;
  const ativo = naLista ?? (largo ? (lista[0] ?? null) : null);
  const emTelaCheia = naLista !== null && !largo;
  useEffect(() => {
    if (!emTelaCheia) return;
    document.body.classList.add("gaveta-aberta");
    return () => document.body.classList.remove("gaveta-aberta");
  }, [emTelaCheia]);
  return { ativo, emTelaCheia, escolher: setEscolhido, fechar: () => setEscolhido(null) };
}
