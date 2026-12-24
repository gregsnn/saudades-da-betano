// A chance prometida contra a da odd final, a media das casas no apito
// (modelo/bilhetes/odd_final.py): num bilhete e em todos.

import type { Bilhete, Bilhetes } from "../../api/tipos";
import { num, pct } from "../../util/numeros";
import css from "./bilhetes.module.css";
import cotacaoCss from "./CotacaoDaCasa.module.css";

const ANDOU = {
  "a favor": "A odd andou a favor do bilhete.",
  contra: "A odd andou contra o bilhete.",
  igual: "A odd quase não andou.",
};

export function OddFinalDoBilhete({ o }: { o: Bilhete["odd_final"] }) {
  if (!o) return null;
  return (
    <p className={cotacaoCss.so}>
      Chance pela odd final: <b>{pct(o.chance)}</b>. O bilhete saiu com {pct(o.prometida)}.{" "}
      {ANDOU[o.sentido]}
      {o.com_odd < o.total &&
        ` Só ${o.com_odd} de ${o.total} palpites ${o.com_odd === 1 ? "tem" : "têm"} odd final.`}
    </p>
  );
}

export function ContraAOddFinal({ o }: { o: Bilhetes["odd_final"] }) {
  if (!o) return null;
  const veredito = {
    aprendendo: `aprendendo (${o.jogos} de ${o.minimo} jogos)`,
    "sem sinal": "sem sinal: pode ser sorte",
    "a favor": "a odd costuma andar a favor",
    contra: "a odd costuma andar contra",
  }[o.veredito];
  const media = o.media == null ? "–" : `${o.media < 0 ? "−" : "+"}${num(Math.abs(o.media) * 100)}`;
  return (
    <div className={css.blEstrategias}>
      <table>
        <caption>Chance prometida × odd final</caption>
        <thead>
          <tr>
            <th>Situação</th>
            <th>Palpites</th>
            <th>A favor</th>
            <th>Contra</th>
            <th>Média, em pontos</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>{veredito}</td>
            <td className={"num"}>{o.palpites}</td>
            <td className={"num"}>{o.a_favor}</td>
            <td className={"num"}>{o.contra}</td>
            <td className={"num"}>{media}</td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}
