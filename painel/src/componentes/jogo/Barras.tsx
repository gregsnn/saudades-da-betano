// As barras de chance do card aberto, com a diferenca para o normal da liga.

import { pct, sinal } from "../../util/numeros";

export function Delta({ delta }: { delta?: number | null }) {
  if (delta === null || delta === undefined) return <div className="delta" />;
  const pontos = Math.round(delta * 100);
  if (Math.abs(pontos) < 3) return <div className="delta zero">=</div>;
  return <div className={`delta ${pontos > 0 ? "up" : "down"}`}>{sinal(pontos)}</div>;
}

// Barras finas: azul quando e sobre o mandante, laranja sobre o visitante,
// neutra quando e sobre o jogo inteiro.
export function Barra({
  rotulo,
  valor,
  cor,
  delta,
}: {
  rotulo: string;
  valor: number;
  cor?: string;
  delta?: number | null;
}) {
  return (
    <div className="linha-barra">
      <span className="rotulo">{rotulo}</span>
      <div className="valor">{pct(valor)}</div>
      <Delta delta={delta} />
      <div className="trilho">
        <div
          className="preenche"
          style={{ width: `${(valor * 100).toFixed(1)}%`, background: cor ?? "var(--ink-3)" }}
        />
      </div>
    </div>
  );
}
