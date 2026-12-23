// As barras de chance do card aberto, com a diferenca para o normal da liga.

import type { CSSProperties } from "react";
import { cx } from "../../ui/cx";
import { pct, sinal } from "../../util/numeros";
import css from "./CardAberto.module.css";

function Delta({ delta }: { delta?: number | null }) {
  if (delta === null || delta === undefined) return <div className={css.delta} />;
  const pontos = Math.round(delta * 100);
  if (Math.abs(pontos) < 3) return <div className={cx(css.delta, css.zero)}>=</div>;
  return <div className={cx(css.delta, pontos > 0 ? css.up : css.down)}>{sinal(pontos)}</div>;
}

// Barras finas: azul quando e sobre o mandante, laranja sobre o visitante,
// neutra (a do CSS) quando e sobre o jogo inteiro.
export function Barra({
  rotulo,
  valor,
  cor,
  delta,
}: {
  rotulo: string;
  valor: number;
  cor?: string;
  delta?: number | null;
}) {
  return (
    <div className={css.linhaBarra}>
      <span className={css.rotulo}>{rotulo}</span>
      <div className={css.valor}>{pct(valor)}</div>
      <Delta delta={delta} />
      <div className={css.trilho}>
        <div className={css.preenche} style={{ "--parte": valor, "--cor": cor } as CSSProperties} />
      </div>
    </div>
  );
}
