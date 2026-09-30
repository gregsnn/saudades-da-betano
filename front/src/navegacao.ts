// Onde a pessoa esta: a aba e, dentro dela, o campeonato (ou nenhum, para
// "todos"). Mora no endereco - #jogos, #jogos/campeonato-brasileiro-serie-a -
// para recarregar a pagina ou mandar o link abrir no mesmo lugar.

import { type KeyboardEvent, useEffect, useState } from "react";

export const ABAS = [
  { id: "jogos", nome: "Jogos", porCampeonato: true },
  { id: "ao-vivo", nome: "Ao vivo", porCampeonato: true },
  { id: "resultados", nome: "Já aconteceram", porCampeonato: true },
  { id: "revisao", nome: "Revisão", porCampeonato: true },
  { id: "desempenho", nome: "Desempenho", porCampeonato: false },
  { id: "bilhetes", nome: "Bilhetes", porCampeonato: false },
] as const;

export type IdDaAba = (typeof ABAS)[number]["id"];

export interface Rota {
  aba: IdDaAba;
  campeonato: string | null; // o slug; quem sabe o nome e a aba
}

export function lerRota(hash = location.hash): Rota {
  const [id, campeonato] = hash.replace(/^#/, "").split("/");
  const aba = ABAS.find(a => a.id === id)?.id ?? "jogos";
  return { aba, campeonato: campeonato || null };
}

export function endereco(aba: IdDaAba, campeonato?: string | null) {
  return `#${aba}${campeonato ? `/${campeonato}` : ""}`;
}

export function irPara(aba: IdDaAba, campeonato?: string | null) {
  location.hash = endereco(aba, campeonato);
}

export function useRota() {
  const [rota, setRota] = useState<Rota>(() => lerRota());
  useEffect(() => {
    const aoMudar = () => setRota(lerRota());
    addEventListener("hashchange", aoMudar);
    return () => removeEventListener("hashchange", aoMudar);
  }, []);
  return rota;
}

// Abrir o modal de um jogo, de qualquer tela: o modal (casca/ModalDoJogo)
// mora uma vez so, no App, e escuta este evento.
export const EVENTO_ABRIR_JOGO = "abrir-jogo";

export function abrirJogo(id: number) {
  window.dispatchEvent(new CustomEvent<number>(EVENTO_ABRIR_JOGO, { detail: id }));
}

// Uma linha de jogo que abre o modal: clique, Enter ou espaco.
export function propsDeAbrir(id: number) {
  return {
    role: "button",
    tabIndex: 0,
    title: "ver o jogo completo",
    onClick: () => abrirJogo(id),
    onKeyDown: (e: KeyboardEvent) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        abrirJogo(id);
      }
    },
  };
}
