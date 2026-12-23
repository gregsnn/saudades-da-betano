// A lista ao lado do painel (Jogos, Ao vivo e Bilhetes).

import type { KeyboardEvent, ReactNode } from "react";
import css from "./jogo/Lista.module.css";

// As setas numa lista com painel: para cima e para baixo andam pelas linhas, a
// da direita entra no painel (o Enter escolhe a linha, como em todo botao).
function andarNaLista(e: KeyboardEvent<HTMLElement>) {
  if (e.key === "ArrowRight") {
    e.currentTarget.parentElement?.querySelector<HTMLElement>("section[tabindex]")?.focus();
    return;
  }
  const passo = { ArrowDown: 1, ArrowUp: -1 }[e.key];
  if (!passo) return;
  const linhas = [
    ...e.currentTarget.querySelectorAll<HTMLElement>("[open] > button, div > button"),
  ];
  const proxima = linhas[linhas.indexOf(document.activeElement as HTMLElement) + passo];
  if (!proxima) return;
  e.preventDefault();
  proxima.focus();
}

export function Lista({ children }: { children: ReactNode }) {
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: as setas sao atalho; cada linha ja e um botao com foco proprio.
    <div className={css.lista} onKeyDown={andarNaLista}>
      {children}
    </div>
  );
}
