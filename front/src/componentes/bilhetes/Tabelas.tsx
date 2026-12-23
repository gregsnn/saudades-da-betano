// As tabelas do placar: por selo (forma e nivel) e por familia de mercado.

import type { FamiliaDeMercado, PlacarDaEstrategia } from "../../api/tipos";
import { cx } from "../../ui/cx";
import { num, pct } from "../../util/numeros";
import css from "./bilhetes.module.css";

// O veredito so sai depois de 30 conferencias e fora de dois desvios
// (modelo/bilhetes._veredito): antes disso, e so rodizio.
const TEXTO_DO_VEREDITO = {
  aprendendo: "aprendendo (menos de 30)",
  "dentro do esperado": "dentro do esperado",
  acima: "acima do esperado",
  abaixo: "abaixo do esperado",
} as const;

export function Veredito({ v }: { v?: keyof typeof TEXTO_DO_VEREDITO | null }) {
  const valor = v ?? "aprendendo";
  return (
    <span className={cx(css.blVeredito, css[valor.replace(/ /g, "-")])}>
      {TEXTO_DO_VEREDITO[valor]}
    </span>
  );
}

// Todos os mercados conferidos do banco, por familia: onde o modelo erra.
export function Familias({ lista }: { lista?: FamiliaDeMercado[] }) {
  if (!lista?.length) return null;
  return (
    <div className={css.blEstrategias}>
      <table>
        <thead>
          <tr>
            <th>Família de mercado</th>
            <th>Mercados</th>
            <th>Previsto</th>
            <th>Aconteceu</th>
            <th>Situação</th>
          </tr>
        </thead>
        <tbody>
          {lista.map(f => (
            <tr key={f.familia}>
              <td>{f.familia}</td>
              <td className={"num"}>{f.mercados}</td>
              <td className={"num"}>{pct(f.previsto)}</td>
              <td className={"num"}>{pct(f.aconteceu)}</td>
              <td>
                <Veredito v={f.veredito} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Estrategias({ titulo, lista }: { titulo: string; lista: PlacarDaEstrategia[] }) {
  const fechadas = lista.filter(e => e.conferidos > 0);
  if (!fechadas.length) return null;
  return (
    <div className={css.blEstrategias}>
      <table>
        <caption>{titulo}</caption>
        <thead>
          <tr>
            <th>Selo</th>
            <th>Bilhetes</th>
            <th>Bateram</th>
            <th>Apostado</th>
            <th>Voltou</th>
            <th>Situação</th>
          </tr>
        </thead>
        <tbody>
          {fechadas.map(e => (
            <tr key={e.estrategia}>
              <td>{e.estrategia}</td>
              <td className={"num"}>{e.conferidos}</td>
              <td className={"num"}>
                {e.bateram} <i>de {num(e.bateram_esperado)} esperados</i>
              </td>
              {/* Em dinheiro da banca (a aposta de cada bilhete), nao os 10
                  pontos por bilhete - que so o veredito usa. */}
              {/* Sem o campo (arquivo de antes de 30/09/2026, ate o pipeline
                  rodar de novo): "–", e nao um 0 que parece resultado. */}
              <td className={"num"}>{e.apostado == null ? "–" : num(e.apostado, 2)}</td>
              <td
                className={cx(
                  "num",
                  e.voltou == null || e.apostado == null
                    ? undefined
                    : e.voltou >= e.apostado
                      ? css.blAcima
                      : css.blAbaixo,
                )}
              >
                {e.voltou == null ? "–" : num(e.voltou, 2)}
              </td>
              <td>
                <Veredito v={e.veredito} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
