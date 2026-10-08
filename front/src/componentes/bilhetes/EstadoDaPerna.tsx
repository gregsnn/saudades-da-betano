// O estado de um jogo do bilhete, no canto do card: o icone (certo, errado,
// relogio) e a palavra, na cor do estado. O estado vem dos passos (a
// conferencia oficial, ou a provisoria do ao vivo), como o ponto de cada um.

import type { JogoAoVivo, Passo, Selecao } from "../../api/tipos";
import { cx } from "../../ui/cx";
import { RODANDO } from "../../util/aovivo";
import { estadoDoPasso } from "../../util/bilhetes";
import css from "./CartaoDoBilhete.module.css";

type Perna = "bateu" | "caiu" | "rolando" | "anulada" | "espera";

const ROTULO: Record<Perna, string> = {
  bateu: "Bateu",
  caiu: "Caiu",
  rolando: "Rolando",
  anulada: "Anulada",
  espera: "Aguarda",
};

function estadoDaPerna(s: Selecao, passos: Passo[], jogo?: JogoAoVivo): Perna {
  if (s.situacao === "bateu") return "bateu";
  if (s.situacao === "nao_bateu") return "caiu";
  if (s.situacao === "anulada") return "anulada";
  const estados = passos.map(p => estadoDoPasso(s, p, jogo));
  if (estados.includes("caiu")) return "caiu";
  if (estados.length && estados.every(e => e === "bateu")) return "bateu";
  return jogo && RODANDO.has(jogo.fase) ? "rolando" : "espera";
}

const ICONE: Record<Perna, string> = {
  bateu: "M3 8.5l3.2 3.2L13 4.8",
  caiu: "M4 4l8 8M12 4l-8 8",
  rolando: "M8 4.8V8l2.2 1.4M8 2a6 6 0 1 0 0 12A6 6 0 0 0 8 2z",
  anulada: "M4 8h8",
  espera: "M8 4.8V8l2.2 1.4M8 2a6 6 0 1 0 0 12A6 6 0 0 0 8 2z",
};

export function EstadoDaPerna({
  s,
  passos,
  jogo,
}: {
  s: Selecao;
  passos: Passo[];
  jogo?: JogoAoVivo;
}) {
  const estado = estadoDaPerna(s, passos, jogo);
  return (
    <span className={cx(css.pernaEstado, css[estado])}>
      <svg viewBox="0 0 16 16" aria-hidden="true">
        <path d={ICONE[estado]} />
      </svg>
      {ROTULO[estado]}
    </span>
  );
}
