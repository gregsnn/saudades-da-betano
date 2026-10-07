// O botao do tema, no pe do menu: Automatico (segue o sistema), Claro ou
// Escuro. A escolha fica no navegador (localStorage) e vira data-tema no
// <html>; os tokens (estilos/tokens.css) fazem o resto. Sem localStorage
// (janela privada) o botao funciona na sessao e volta ao automatico depois.

import { useState } from "react";
import css from "./Casca.module.css";

type Tema = "auto" | "claro" | "escuro";

const ORDEM: readonly Tema[] = ["auto", "claro", "escuro"];
const NOMES: Record<Tema, string> = { auto: "Automático", claro: "Claro", escuro: "Escuro" };
const ICONES: Record<Tema, string> = { auto: "◐", claro: "☀", escuro: "☾" };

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
      <span aria-hidden="true">{ICONES[tema]}</span> Tema: {NOMES[tema]}
    </button>
  );
}
