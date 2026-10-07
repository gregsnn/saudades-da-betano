// O card de um jogo na lista: fechado, o confronto e a chance de cada
// resultado; aberto, o jogo inteiro (Corpo.tsx), que so entao e buscado.

import { type ReactNode, useState } from "react";
import type { JogoDaLista } from "../../api/tipos";
import { cx } from "../../ui/cx";
import { quando } from "../../util/numeros";
import css from "./Jogo.module.css";
import { Lado } from "./Lado";
import { ResumoDestaque } from "./Leitura";
import { FaixaResultado } from "./Resultado";

// `corpo`: o card aberto - quem usa o card busca o jogo inteiro e desenha
// (a aba), e o card so decide quando mostrar.
export function CardDoJogo({
  j,
  corpo,
}: {
  j: JogoDaLista;
  corpo: (fixtureId: number) => ReactNode;
}) {
  const [aberto, setAberto] = useState(false);
  return (
    <details className={css.card} onToggle={e => setAberto(e.currentTarget.open)}>
      <summary>
        <div className={css.cardTopo}>
          <span className={css.quando}>{quando(j.utc_date)}</span>
          <span className={css.liga}>{j.league_nome}</span>
          <span className={css.direita}>
            {/* "Dentro do normal" e o comum: so o jogo fora do normal ganha selo. */}
            {j.tag !== "neutro" && <span className={cx(css.selo, css[j.tag])}>{j.tag_label}</span>}
            {/* Confianca alta ou media e o normal: so a baixa pede atencao. */}
            {j.confidence === "baixa" && (
              <span className={cx(css.selo, css.baixa)}>Confiança baixa</span>
            )}
          </span>
        </div>
        <div className={css.confronto}>
          <Lado j={j} lado="home" />
          <div className={css.megaBloco}>
            <div
              className={cx(
                css.mega,
                j.gols_normais != null && j.expected_total - j.gols_normais >= 0.4
                  ? css.quente
                  : undefined,
              )}
            >
              {j.expected_total.toFixed(2)}
            </div>
            <span className={css.megaRotulo}>gols esperados</span>
            {j.gols_normais != null && (
              <span className={css.megaNormal}>
                média do campeonato {j.gols_normais.toFixed(1).replace(".", ",")}
              </span>
            )}
          </div>
          <Lado j={j} lado="away" />
        </div>
        <FaixaResultado j={j} />
        <div className={css.destaque}>
          <ResumoDestaque j={j} />
          <span className={css.abrir}>ver o jogo inteiro ›</span>
        </div>
      </summary>
      {aberto && corpo(j.fixture_id)}
    </details>
  );
}
