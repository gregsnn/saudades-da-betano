// O placar mais provavel (a matriz) e quantos gols saem.

import type { CSSProperties } from "react";
import type { Jogo } from "../../api/tipos";
import { cx } from "../../ui/cx";
import painelCss from "../../ui/painel.module.css";
import { distTotal, matrizPlacares, num } from "../../util/numeros";
import css from "./CardAberto.module.css";

// 36 celulas num tom so, claro para escuro; o placar mais provavel ganha
// contorno.
export function MatrizPlacar({ j }: { j: Jogo }) {
  const teto = 5;
  const grade = matrizPlacares(j.lambda_home, j.lambda_away, teto);
  const maior = Math.max(...grade.flat());
  const eixo = Array.from({ length: teto + 1 }, (_, i) => i);
  return (
    <>
      <h2 className={painelCss.painelTitulo}>
        Placar mais provável
        <i>a chance de cada placar, em %; em branco, menos de 1%</i>
      </h2>
      <div className={css.matriz}>
        <div className={css.eixo} />
        {eixo.map(f => (
          <div key={`f${f}`} className={css.eixo}>
            {f}
          </div>
        ))}
        {eixo.map(c => [
          <div key={`c${c}`} className={css.eixo}>
            {c}
          </div>,
          ...eixo.map(f => {
            const p = grade[c]![f]!;
            // A raiz da razao: sem ela so a celula do topo aparece.
            const forca = Math.sqrt(p / maior);
            return (
              <div
                key={`${c}-${f}`}
                className={cx(
                  css.celula,
                  p === maior && css.top,
                  forca > 0.3 && css.forte,
                  forca > 0.7 && css.fortissima,
                )}
                title={`${c}-${f}: ${num(p * 100, 1)}%`}
                style={{ "--forca": forca.toFixed(3) } as CSSProperties}
              >
                {p >= 0.01 ? Math.round(p * 100) : ""}
              </div>
            );
          }),
        ])}
      </div>
      <div className={css.matrizEixos}>
        <span>
          <b className={css.lCasa}>↓</b> gols do {j.home_short}
        </span>
        <span>
          gols do {j.away_short} <b className={css.lFora}>→</b>
        </span>
      </div>
    </>
  );
}

// Quantos gols saem: responde de um olhar se o jogo e travado ou aberto.
export function DistribuicaoGols({ j }: { j: Jogo }) {
  const d = distTotal(j.lambda_home, j.lambda_away);
  const maior = Math.max(...d);
  const rotulos = ["0", "1", "2", "3", "4", "5+"];
  return (
    <>
      <h2 className={painelCss.painelTitulo}>
        Quantos gols saem
        <i>a chance de cada total, do 0 ao 5 ou mais</i>
      </h2>
      <div className={css.dist}>
        {d.map((p, i) => (
          <div
            key={i}
            className={cx(
              css.distCol,
              Math.round(p * 100) === Math.round(maior * 100) ? css.pico : undefined,
            )}
          >
            <span>{Math.round(p * 100)}</span>
            <div
              className={css.distBarra}
              style={{ "--parte": p / maior } as CSSProperties}
              title={`${rotulos[i]} gols: ${num(p * 100, 1)}%`}
            />
          </div>
        ))}
      </div>
      <div className={css.distEixo}>
        {rotulos.map(r => (
          <span key={r}>{r}</span>
        ))}
      </div>
    </>
  );
}
