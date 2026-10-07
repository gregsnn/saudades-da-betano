// O resumo de um jogo: quando e onde, os dois times com o numero de gols
// esperados no meio (e a media do campeonato), a faixa de quem ganha e a
// frase do destaque. Era a parte fechada do card; agora e o alto do painel do
// jogo (PainelDoJogo).

import type { JogoDaLista } from "../../api/tipos";
import { cx } from "../../ui/cx";
import { quando } from "../../util/numeros";
import css from "./Jogo.module.css";
import { Lado } from "./Lado";
import { ResumoDestaque } from "./Leitura";
import { FaixaResultado } from "./Resultado";

export function CabecaDoJogo({ j }: { j: JogoDaLista }) {
  const quente = j.gols_normais != null && j.expected_total - j.gols_normais >= 0.4;
  return (
    <div className={css.cabeca}>
      <div className={css.cardTopo}>
        <span className={css.quando}>{quando(j.utc_date)}</span>
        <span className={css.liga}>{j.league_nome}</span>
        {j.confidence === "baixa" && (
          <span className={css.direita}>
            <span className={cx(css.selo, css.baixa)}>Confiança baixa</span>
          </span>
        )}
      </div>
      <div className={css.confronto}>
        <Lado j={j} lado="home" />
        <div className={css.megaBloco}>
          <div className={cx(css.mega, quente ? css.quente : undefined)}>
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
      </div>
    </div>
  );
}
