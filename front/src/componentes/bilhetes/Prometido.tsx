// O resumo do topo: quantos bilhetes bateram e quantos o modelo esperava que
// batessem, de todos os conferidos. E a pergunta da aba, respondida antes de
// qualquer bilhete. Usa o desenho da Banca (09/10/2026).

import type { Bilhetes } from "../../api/tipos";
import { num } from "../../util/numeros";
import css from "./bilhetes.module.css";

export function Prometido({ r }: { r: Bilhetes["resumo"] }) {
  if (!r.conferidos) return null;
  const diferenca = r.bateram - r.bateram_esperado;
  return (
    <section className={css.blBanca} aria-label="Prometido e aconteceu">
      <div className={css.blBancaNumero}>
        <span>Bateram, de {num(r.conferidos, 0)} conferidos</span>
        <b>{num(r.bateram, 0)}</b>
        <i>
          o modelo esperava {num(r.bateram_esperado)} ({diferenca >= 0 ? "+" : "−"}
          {num(Math.abs(diferenca))})
        </i>
      </div>
    </section>
  );
}
