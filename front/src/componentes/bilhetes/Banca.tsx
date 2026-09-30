// A banca: o termometro do modelo, com a linha dos ultimos 30 dias.

import type { Bilhetes } from "../../api/tipos";
import { num } from "../../util/numeros";
import css from "./bilhetes.module.css";

// A banca: o termometro do modelo (modelo/bilhetes.aplicar_banca). Cada
// bilhete aposta uma fracao da banca do dia e, se bate, volta pela chance do
// proprio modelo: com o modelo calibrado ela anda em volta do comeco.
function leituraDaBanca(b: NonNullable<Bilhetes["banca"]>) {
  // O que ja decidiu: a aposta em jogo nao e acerto nem erro do modelo.
  const variacao = (b.atual + (b.em_jogo ?? 0) - b.inicial) / b.inicial;
  if (Math.abs(variacao) < 0.01)
    return "Em volta do começo: até aqui o modelo acerta o que promete.";
  return variacao > 0
    ? "Acima do começo: até aqui o modelo acertou mais do que prometeu."
    : "Abaixo do começo: até aqui o modelo prometeu mais do que acertou.";
}

export function Banca({ b }: { b: Bilhetes["banca"] }) {
  if (!b) return null;
  const dias = b.historico.slice(-30);
  const menor = Math.min(b.menor, b.inicial),
    maior = Math.max(b.maior, b.inicial);
  const folga = Math.max((maior - menor) * 0.15, b.inicial * 0.01);
  const piso = menor - folga,
    teto = maior + folga;
  const largura = 240,
    altura = 48,
    passo = dias.length > 1 ? largura / (dias.length - 1) : 0;
  const y = (v: number) => altura - 4 - ((v - piso) / (teto - piso)) * (altura - 8);
  const pontos = dias.map((d, i) => `${(i * passo).toFixed(1)},${y(d.banca).toFixed(1)}`).join(" ");
  return (
    <div className={css.blBanca}>
      <div className={css.blBancaNumero}>
        <span>Banca</span>
        <b>{num(b.atual)}</b>
        {(b.em_jogo ?? 0) > 0 && <i>{num(b.em_jogo ?? 0, 2)} em jogo (já saiu da banca)</i>}
        <i>
          começou em {num(b.inicial, 0)} · maior {num(b.maior)} · menor {num(b.menor)} · cada
          bilhete aposta {num(b.fracao * 100, 1)}% da banca do dia
        </i>
        <i>{leituraDaBanca(b)}</i>
      </div>
      {dias.length > 1 && (
        <svg
          className={css.blBancaLinha}
          viewBox={`-4 0 ${largura + 8} ${altura}`}
          role="img"
          aria-label={`Banca nos últimos ${dias.length} dias`}
        >
          <line x1={0} x2={largura} y1={y(b.inicial)} y2={y(b.inicial)} className={css.piso} />
          <polyline points={pontos} />
          {dias.map((d, i) => (
            <circle key={d.dia} cx={i * passo} cy={y(d.banca)} r={2.5}>
              <title>{`${d.dia}: ${num(d.banca)}`}</title>
            </circle>
          ))}
        </svg>
      )}
    </div>
  );
}
