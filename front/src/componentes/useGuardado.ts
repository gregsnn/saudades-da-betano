// Um estado que sobrevive ao recarregar (F5, ou a tela nova publicada, que se
// recarrega sozinha): o dia, a ordem, a busca, os filtros. Fica na aba do
// navegador; com `sempre`, no navegador (a ordem preferida). Sem armazenamento
// (aba anonima restrita), vira um estado comum.

import { useState } from "react";

const onde = (sempre: boolean) => (sempre ? localStorage : sessionStorage);

export function useGuardado<T>(nome: string, inicial: T, sempre = false) {
  const [valor, setValor] = useState<T>(() => {
    try {
      return (JSON.parse(onde(sempre).getItem(nome) ?? "null") as T | null) ?? inicial;
    } catch {
      return inicial;
    }
  });
  const guardar = (novo: T) => {
    setValor(novo);
    try {
      onde(sempre).setItem(nome, JSON.stringify(novo));
    } catch {
      // Sem armazenamento: vale so ate recarregar.
    }
  };
  return [valor, guardar] as const;
}
