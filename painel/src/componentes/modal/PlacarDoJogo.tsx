// O placar do modal: os escudos, o placar e o que o modelo esperava - os
// gols e a chance de cada resultado, com o que saiu marcado.

import type { JogoAoVivo, JogoDetalhado } from "../../api/tipos";
import { Brasao } from "../../ui/Brasao";
import cartaoCss from "../../ui/cartao.module.css";
import { cx } from "../../ui/cx";
import { num, pct } from "../../util/numeros";
import css from "./modal.module.css";

// Os gols esperados, com duas casas.
const num2 = (v: number) => num(v, 2);

export function PlacarDoJogo({ j, vivo }: { j: JogoDetalhado; vivo?: JogoAoVivo }) {
  const casa = j.casa ?? "Mandante";
  const fora = j.fora ?? "Visitante";
  const placar = j.placar ?? (vivo && vivo.fase !== "antes" ? vivo.placar : null);
  const [escudoCasa, escudoFora] = (j.escudos?.some(Boolean) ? j.escudos : vivo?.escudos) ?? [
    null,
    null,
  ];
  const [lc, lf] = j.gols_esperados;
  const saiu = !placar
    ? null
    : placar[0] > placar[1]
      ? "casa"
      : placar[0] === placar[1]
        ? "empate"
        : "fora";
  const opcoes = [
    ["casa", casa, j.chances.casa],
    ["empate", "Empate", j.chances.empate],
    ["fora", fora, j.chances.fora],
  ] as const;
  return (
    <section className={cartaoCss.btJogo}>
      <div className={cartaoCss.btConfronto}>
        <span className={cx(cartaoCss.btTimes, css.mj2Times)}>
          <span>
            <Brasao url={escudoCasa} nome={casa} />
            {casa}
          </span>
          <span>
            <Brasao url={escudoFora} nome={fora} />
            {fora}
          </span>
        </span>
        {placar && (
          <span className={cx(cartaoCss.btGols, css.mj2Gols)}>
            <b>{placar[0]}</b>
            <b>{placar[1]}</b>
          </span>
        )}
      </div>
      <div className={css.mj2Previsto}>
        {lc != null && lf != null && (
          <span>
            O modelo esperava <b>{num2(lc + lf)}</b> gols ({num2(lc)} × {num2(lf)})
          </span>
        )}
        <div className={css.mj1x2}>
          {opcoes.map(([chave, nome, p]) => (
            <span key={chave} className={saiu === chave ? css.saiu : undefined}>
              {nome} <b>{p == null ? "–" : pct(p)}</b>
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}
