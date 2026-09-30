// O placar do dia escolhido: quantos bilhetes bateram, cairam, estao em
// jogo e ainda vao comecar - contados como os cards mostram (o provisorio
// do ao vivo entra) - e os pontos dos que ja se decidiram. Cada numero e
// um botao: filtra a lista por aquele resultado (de novo, tira o filtro).

import { cx } from "../../ui/cx";
import type { Resultado } from "../../util/bilhetes";
import { num } from "../../util/numeros";
import css from "./ResumoDoDia.module.css";

type Resumo = Record<Resultado, number> & { total: number; colocado: number; voltou: number };

const CASAS: [Resultado, string, string][] = [
  ["bateu", "bateram", "bom"],
  ["caiu", "caíram", "ruim"],
  ["rolando", "em jogo", "vivo"],
  ["esperando", "a começar", "neutro"],
  // Jogo cancelado ou adiado (nem bateu nem caiu): so aparece quando tem.
  ["anulado", "anulados", "neutro"],
];

export function ResumoDoDia({
  resumo,
  escolhido,
  aoEscolher,
}: {
  resumo: Resumo;
  escolhido: Resultado | "todos";
  aoEscolher: (r: Resultado | "todos") => void;
}) {
  const decididos = resumo.bateu + resumo.caiu;
  return (
    <div className={css.rd} role="toolbar" aria-label="Resultado dos bilhetes do dia">
      {CASAS.filter(([r]) => r !== "anulado" || resumo.anulado > 0).map(
        ([resultado, rotulo, cor]) => (
          <button
            key={resultado}
            type="button"
            className={cx(css.rdCasa, css[cor], escolhido === resultado ? css.on : undefined)}
            aria-pressed={escolhido === resultado}
            onClick={() => aoEscolher(escolhido === resultado ? "todos" : resultado)}
          >
            <b>{resumo[resultado]}</b>
            <span>{rotulo}</span>
          </button>
        ),
      )}
      <div className={css.rdPontos}>
        {decididos ? (
          <>
            <b>{num(resumo.voltou)}</b>
            <span>
              pontos de volta de {num(resumo.colocado, 0)} colocados ·{" "}
              {Math.round((resumo.bateu / decididos) * 100)}% dos decididos bateram
            </span>
          </>
        ) : (
          <span>Nenhum bilhete do dia decidido ainda.</span>
        )}
      </div>
    </div>
  );
}
