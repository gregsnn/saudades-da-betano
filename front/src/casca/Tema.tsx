// O botao do tema, no pe do menu: Automatico (segue o sistema), Claro ou
// Escuro. A escolha fica no navegador (localStorage) e vira data-tema no
// <html>; os tokens (estilos/tokens.css) fazem o resto. Sem localStorage
// (janela privada) o botao funciona na sessao e volta ao automatico depois.

import { useState } from "react";
import css from "./Casca.module.css";

type Tema = "auto" | "claro" | "escuro";

const ORDEM: readonly Tema[] = ["auto", "claro", "escuro"];
const NOMES: Record<Tema, string> = { auto: "Automático", claro: "Claro", escuro: "Escuro" };
// A traco, como os do menu: meio circulo, sol e lua.
const ICONES: Record<Tema, string> = {
  auto: "M9 2.5a6.5 6.5 0 1 0 0 13a6.5 6.5 0 0 0 0-13v13M11.5 4v10M13.8 6v6",
  claro:
    "M9 6a3 3 0 1 0 0 6a3 3 0 0 0 0-6M9 1.5v1.8M9 14.7v1.8M1.5 9h1.8M14.7 9h1.8M3.7 3.7L5 5M13 13l1.3 1.3M3.7 14.3L5 13M13 5l1.3-1.3",
  escuro: "M15 11A6.5 6.5 0 0 1 7 3a6.5 6.5 0 1 0 8 8z",
};

function lerEscolha(): Tema {
  try {
    const guardado = localStorage.getItem("tema");
    if (guardado === "claro" || guardado === "escuro") return guardado;
  } catch {
    // Sem armazenamento: segue o sistema.
  }
  return "auto";
}

function aplicar(tema: Tema) {
  if (tema === "auto") delete document.documentElement.dataset.tema;
  else document.documentElement.dataset.tema = tema;
}

// Antes de o React desenhar: sem isto a tela abriria no tema do sistema e
// trocaria na hora, piscando.
export function iniciarTema() {
  aplicar(lerEscolha());
}

export function BotaoDoTema() {
  const [tema, setTema] = useState<Tema>(lerEscolha);

  const trocar = () => {
    const proximo = ORDEM[(ORDEM.indexOf(tema) + 1) % ORDEM.length]!;
    aplicar(proximo);
    try {
      if (proximo === "auto") localStorage.removeItem("tema");
      else localStorage.setItem("tema", proximo);
    } catch {
      // Vale so nesta sessao.
    }
    setTema(proximo);
  };

  return (
    <button
      type="button"
      className={css.tema}
      onClick={trocar}
      aria-label={`Tema: ${NOMES[tema]}. Trocar o tema`}
    >
      <svg viewBox="0 0 18 18" aria-hidden="true">
        <path d={ICONES[tema]} />
      </svg>
      Tema: {NOMES[tema]}
    </button>
  );
}
