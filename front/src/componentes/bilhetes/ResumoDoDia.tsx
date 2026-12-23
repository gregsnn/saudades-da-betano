// O placar do dia escolhido: quantos bilhetes bateram, cairam, estao em
// jogo e ainda vao comecar - contados como os cards mostram (o provisorio
// do ao vivo entra) - e os pontos dos que ja se decidiram. Cada numero e
// um botao: filtra a lista por aquele resultado (de novo, tira o filtro).
// `conferindo`: o ao vivo ainda nao chegou, e os numeros seriam os de
// quando o pipeline rodou - no lugar deles, "–".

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

// O icone de cada casa (o mesmo desenho do estado dos jogos do bilhete).
const ICONE: Record<string, string> = {
  bom: "M3 8.5l3.2 3.2L13 4.8",
  ruim: "M4 4l8 8M12 4l-8 8",
  vivo: "M8 4.8V8l2.2 1.4M8 2a6 6 0 1 0 0 12A6 6 0 0 0 8 2z",
  neutro: "M5 8h6",
};

export function ResumoDoDia({
  resumo,
  conferindo = false,
  escolhido,
  aoEscolher,
}: {
  resumo: Resumo;
  conferindo?: boolean;
  escolhido: Resultado | "todos";
  aoEscolher: (r: Resultado | "todos") => void;
}) {
  const decididos = resumo.bateu + resumo.caiu;
  return (
    <div className={css.rd} role="toolbar" aria-label="Resultado dos bilhetes do dia">
      <div className={css.rdCasas}>
        {CASAS.filter(([r]) => r !== "anulado" || resumo.anulado > 0).map(
          ([resultado, rotulo, cor]) => (
            <button
              key={resultado}
              type="button"
              className={cx(css.rdCasa, css[cor], escolhido === resultado ? css.on : undefined)}
              aria-pressed={escolhido === resultado}
              onClick={() => aoEscolher(escolhido === resultado ? "todos" : resultado)}
            >
              <svg className={css.rdIcone} viewBox="0 0 16 16" aria-hidden="true">
                <path d={ICONE[cor]} />
              </svg>
              <b>{conferindo ? "–" : resumo[resultado]}</b>
              <span>{rotulo}</span>
            </button>
          ),
        )}
      </div>
      <div className={css.rdPontos}>
        {conferindo ? (
          <span>Conferindo com o ao vivo…</span>
        ) : decididos ? (
          <>
            <b>{num(resumo.voltou, 2)}</b>
            <span>
              pontos de volta de {num(resumo.colocado, 2)} apostados ·{" "}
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
