// Quem ganha: a faixa divergente de mandante, empate e visitante.

import type { JogoDaLista } from "../../api/tipos";
import { pct } from "../../util/numeros";

// Quem ganha, como escala divergente: mandante de um lado, visitante do
// outro, empate no cinza do meio.
export function FaixaResultado({ j }: { j: JogoDaLista }) {
  return (
    <div className="quemganha">
      <div className="faixa">
        <i style={{ width: `${j.home_win * 100}%`, background: "var(--casa)" }} />
        <i style={{ width: `${j.draw * 100}%`, background: "var(--neutro)" }} />
        <i style={{ width: `${j.away_win * 100}%`, background: "var(--fora)" }} />
      </div>
      <div className="faixa-legenda">
        <span className="l-casa">
          <b>{pct(j.home_win)}</b> {j.home_short}
        </span>
        <span>
          empate <b>{pct(j.draw)}</b>
        </span>
        <span className="l-fora">
          {j.away_short} <b>{pct(j.away_win)}</b>
        </span>
      </div>
    </div>
  );
}
