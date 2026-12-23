// O resumo do topo: quantos bilhetes o modelo esperava que batessem e quantos
// bateram, em duas barras. E a pergunta da aba, respondida antes de qualquer
// bilhete (09/10/2026). Um quadro por fase: os bilhetes de antes e os de depois
// da ultima mudanca do calculo (modelo/bilhetes/placar.por_fase).

import type { FaseDosBilhetes } from "../../api/tipos";
import { num } from "../../util/numeros";
import css from "./bilhetes.module.css";
import { Veredito } from "./Tabelas";

export function Prometido({ f }: { f: FaseDosBilhetes }) {
  const maior = Math.max(f.bateram, f.bateram_esperado, 1);
  const diferenca = f.bateram - f.bateram_esperado;
  return (
    <section className={css.blPrometido} aria-label={`Prometido e aconteceu: ${f.titulo}`}>
      <h2>Prometido × aconteceu</h2>
      <p>
        {f.titulo} · {num(f.conferidos, 0)} conferidos
        {f.conferidos > 0 && (
          <>
            {" "}
            · <Veredito v={f.veredito} />
          </>
        )}
      </p>
      {f.conferidos ? (
        <>
          <div>
            <span>Prometido</span>
            <b>{num(f.bateram_esperado)}</b>
            <i style={{ width: `${(f.bateram_esperado / maior) * 100}%` }} />
          </div>
          <div className={css.aconteceu}>
            <span>Aconteceu</span>
            <b>
              {num(f.bateram, 0)}
              <em>
                {" "}
                ({diferenca >= 0 ? "+" : "−"}
                {num(Math.abs(diferenca))})
              </em>
            </b>
            <i style={{ width: `${(f.bateram / maior) * 100}%` }} />
          </div>
        </>
      ) : (
        <p>Os números aparecem quando os primeiros bilhetes forem conferidos.</p>
      )}
    </section>
  );
}
