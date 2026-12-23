// Onde a pessoa esta: a aba e, dentro dela, o campeonato (ou nenhum, para
// "todos"). Mora no endereco - #jogos, #jogos/campeonato-brasileiro-serie-a -
// para recarregar a pagina ou mandar o link abrir no mesmo lugar.

import { type KeyboardEvent, useEffect, useState } from "react";

// `descricao`: a linha sob o titulo da aba; a de Jogos vem do meta.json
// (casca/App.tsx, Subtitulo), com a contagem do dia. `vista`: as tres telas do
// que ja aconteceu sao uma aba so no menu, trocadas por botoes no cabecalho
// (23/12/2026); o endereco de cada uma continua valendo.
export const ABAS = [
  { id: "jogos", nome: "Jogos", titulo: "Próximos jogos", porCampeonato: true },
  {
    id: "ao-vivo",
    nome: "Ao vivo",
    titulo: "Ao vivo",
    descricao: "Os jogos de hoje, com placar e chances atualizados enquanto rolam.",
    porCampeonato: true,
  },
  {
    id: "resultados",
    nome: "Já aconteceram",
    vista: "Placares",
    titulo: "Já aconteceram",
    descricao: "O que o modelo previu contra o placar de cada jogo encerrado.",
    porCampeonato: true,
  },
  {
    id: "revisao",
    nome: "Já aconteceram",
    vista: "Errou ou deu azar?",
    titulo: "Já aconteceram",
    descricao:
      "Previsto contra o que aconteceu, por campeonato e rodada, contando a variação normal do sorteio.",
    porCampeonato: true,
  },
  {
    id: "desempenho",
    nome: "Já aconteceram",
    vista: "Acerto do modelo",
    titulo: "Já aconteceram",
    descricao: "Quanto o modelo acerta, medido contra o que de fato aconteceu.",
    porCampeonato: false,
  },
  {
    id: "bilhetes",
    nome: "Bilhetes",
    titulo: "Bilhetes",
    descricao: "Bilhetes de pontos, só para medir o modelo: não é conselho de aposta.",
    porCampeonato: false,
  },
] as const;

export type IdDaAba = (typeof ABAS)[number]["id"];

export const VISTAS = ABAS.filter(a => "vista" in a);

// O item do menu a que a aba pertence: o dela, ou o da primeira vista.
export function noMenu(aba: IdDaAba): IdDaAba {
  return VISTAS.some(v => v.id === aba) ? "resultados" : aba;
}

export interface Rota {
  aba: IdDaAba;
  campeonato: string | null; // o slug; quem sabe o nome e a aba
}

function lerRota(hash = location.hash): Rota {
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
