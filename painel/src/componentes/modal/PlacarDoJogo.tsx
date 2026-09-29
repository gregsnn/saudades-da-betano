// O placar do modal: os escudos, o placar e o que o modelo esperava - os
// gols e a chance de cada resultado, com o que saiu marcado.

import type { JogoAoVivo, JogoDetalhado } from "../../api/tipos";
import { num, pct } from "../../util/numeros";
import { Brasao } from "../Brasao";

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
    <section className="bt-jogo">
      <div className="bt-confronto">
        <span className="bt-times mj2-times">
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
          <span className="bt-gols mj2-gols">
            <b>{placar[0]}</b>
            <b>{placar[1]}</b>
          </span>
        )}
      </div>
      <div className="mj2-previsto">
        {lc != null && lf != null && (
          <span>
            O modelo esperava <b>{num2(lc + lf)}</b> gols ({num2(lc)} × {num2(lf)})
          </span>
        )}
        <div className="mj-1x2">
          {opcoes.map(([chave, nome, p]) => (
            <span key={chave} className={saiu === chave ? "saiu" : ""}>
              {nome} <b>{p == null ? "–" : pct(p)}</b>
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}
