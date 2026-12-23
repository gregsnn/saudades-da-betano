// Os placares mais provaveis pela media das odds das casas, ao lado dos do
// modelo. As contas vem prontas do servidor (back/modelo/mercado.py).

import type { Jogo } from "../../api/tipos";
import painelCss from "../../ui/painel.module.css";
import { num, pct } from "../../util/numeros";
import css from "./Mercado.module.css";

export function Mercado({ j }: { j: Jogo }) {
  const m = j.mercado;
  if (!m) return null;
  return (
    <>
      <h2 className={painelCss.painelTitulo}>
        Placares mais prováveis
        <i>a previsão usa a média das odds; o nosso cálculo fica para comparar</i>
      </h2>
      <table className={css.placares}>
        <thead>
          <tr>
            <th scope="col">Média das odds</th>
            <th scope="col">Nosso cálculo</th>
          </tr>
        </thead>
        <tbody>
          {m.placares.map((doMercado, i) => {
            const doModelo = m.placares_do_modelo[i];
            return (
              <tr key={`${doMercado.casa}-${doMercado.fora}`}>
                {[doMercado, doModelo].map((placar, lado) => (
                  <td key={lado}>
                    {placar && (
                      <>
                        <b>
                          {placar.casa}-{placar.fora}
                        </b>{" "}
                        {pct(placar.p)}
                      </>
                    )}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className={css.resumo}>
        Pelas odds: {j.home_short} {pct(m.home_win)}, empate {pct(m.draw)}, {j.away_short}{" "}
        {pct(m.away_win)}; mais de 2.5 gols {pct(m.over_2_5)}. Gols esperados: {num(m.gols_casa, 2)}{" "}
        a {num(m.gols_fora, 2)}. As barras de cima saem desses gols, por isso podem dar 1 ponto de
        diferença.
      </p>
    </>
  );
}
