// Quem ganha: a faixa divergente de mandante, empate e visitante.

import type { CSSProperties } from "react";
import type { JogoDaLista } from "../../api/tipos";
import { pct } from "../../util/numeros";
import css from "./Jogo.module.css";

// Quem ganha, como escala divergente: mandante de um lado, visitante do
// outro, empate no cinza do meio.
export function FaixaResultado({ j }: { j: JogoDaLista }) {
  return (
    <div className={css.quemganha}>
      <div className={css.faixa}>
        <i className={css.casa} style={{ "--parte": j.home_win } as CSSProperties} />
        <i className={css.empate} style={{ "--parte": j.draw } as CSSProperties} />
        <i className={css.fora} style={{ "--parte": j.away_win } as CSSProperties} />
      </div>
      <div className={css.faixaLegenda}>
        <span className={css.lCasa}>
          <b>{pct(j.home_win)}</b> {j.home_short}
        </span>
        <span>
          empate <b>{pct(j.draw)}</b>
        </span>
        <span className={css.lFora}>
          {j.away_short} <b>{pct(j.away_win)}</b>
        </span>
      </div>
    </div>
  );
}
