// O resumo do topo: quantos bilhetes o modelo esperava que batessem e quantos
// bateram, de todos os conferidos, em duas barras. E a pergunta da aba,
// respondida antes de qualquer bilhete (09/10/2026).

import type { Bilhetes } from "../../api/tipos";
import { cx } from "../../ui/cx";
import { num } from "../../util/numeros";
import css from "./bilhetes.module.css";

export function Prometido({ r }: { r: Bilhetes["resumo"] }) {
  if (!r.conferidos) return null;
  const maior = Math.max(r.bateram, r.bateram_esperado, 1);
  const diferenca = r.bateram - r.bateram_esperado;
  return (
    <section className={cx(css.blBanca, css.blPrometido)} aria-label="Prometido e aconteceu">
      <h2>Prometido × aconteceu · {num(r.conferidos, 0)} conferidos</h2>
      <div>
        <span>Esperado</span>
        <b>{num(r.bateram_esperado)}</b>
        <i style={{ width: `${(r.bateram_esperado / maior) * 100}%` }} />
      </div>
      <div className={css.aconteceu}>
        <span>Bateram</span>
        <b>
          {num(r.bateram, 0)}
          <em>
            {" "}
            ({diferenca >= 0 ? "+" : "−"}
            {num(Math.abs(diferenca))})
          </em>
        </b>
        <i style={{ width: `${(r.bateram / maior) * 100}%` }} />
      </div>
    </section>
  );
}
