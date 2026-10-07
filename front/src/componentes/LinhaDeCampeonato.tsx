// Um campeonato na lista de Ja aconteceram e de Revisao: o nome e uma linha
// de apoio, um numero em destaque com a legenda e o selo (como foi, contra a
// media ou o veredito). Clicar escolhe o campeonato (o painel ao lado mostra
// as rodadas).

import type { ReactNode } from "react";
import { cx } from "../ui/cx";
import linha from "../ui/linha.module.css";
import css from "./LinhaDeCampeonato.module.css";

export function LinhaDeCampeonato({
  nome,
  apoio,
  valor,
  legenda,
  selo,
  ativa,
  aoEscolher,
}: {
  nome: string;
  apoio: string;
  valor: string;
  legenda: string;
  selo?: ReactNode;
  ativa: boolean;
  aoEscolher: () => void;
}) {
  return (
    <button
      type="button"
      className={cx(linha.base, css.linha, ativa ? linha.ativa : undefined)}
      aria-pressed={ativa}
      onClick={aoEscolher}
    >
      <span className={css.nome}>
        <b>{nome}</b>
        <i>{apoio}</i>
      </span>
      <span className={css.selo}>{selo}</span>
      <span className={css.valor}>
        <b>{valor}</b>
        <i>{legenda}</i>
      </span>
    </button>
  );
}
