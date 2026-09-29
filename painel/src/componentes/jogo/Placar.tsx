// O placar mais provavel (a matriz) e quantos gols saem.

import type { Jogo } from "../../api/tipos";
import { distTotal, matrizPlacares } from "../../util/numeros";

// 36 celulas num tom so, claro para escuro; o placar mais provavel ganha
// contorno.
export function MatrizPlacar({ j }: { j: Jogo }) {
  const teto = 5;
  const grade = matrizPlacares(j.lambda_home, j.lambda_away, teto);
  const maior = Math.max(...grade.flat());
  const eixo = Array.from({ length: teto + 1 }, (_, i) => i);
  return (
    <>
      <div className="painel-titulo">
        Placar mais provável
        <i>quanto mais claro, mais provável — passe o mouse para o número</i>
      </div>
      <div className="matriz">
        <div className="eixo" />
        {eixo.map(f => (
          <div key={`f${f}`} className="eixo">
            {f}
          </div>
        ))}
        {eixo.map(c => [
          <div key={`c${c}`} className="eixo">
            {c}
          </div>,
          ...eixo.map(f => {
            const p = grade[c]![f]!;
            // A raiz da razao: sem ela so a celula do topo aparece.
            const forca = Math.sqrt(p / maior);
            return (
              <div
                key={`${c}-${f}`}
                className={`celula${p === maior ? " top" : ""}`}
                title={`${c}-${f}: ${(p * 100).toFixed(1)}%`}
                style={{
                  background: `rgba(74,149,238,${(forca * 0.92).toFixed(3)})`,
                  color: forca > 0.55 ? "#fff" : "var(--ink-3)",
                }}
              >
                {p >= 0.04 ? Math.round(p * 100) : ""}
              </div>
            );
          }),
        ])}
      </div>
      <div className="matriz-eixos">
        <span>
          <b style={{ color: "var(--casa)" }}>↓</b> gols do {j.home_short}
        </span>
        <span>
          gols do {j.away_short} <b style={{ color: "var(--fora)" }}>→</b>
        </span>
      </div>
    </>
  );
}

// Quantos gols saem: responde de um olhar se o jogo e travado ou aberto.
export function DistribuicaoGols({ j }: { j: Jogo }) {
  const d = distTotal(j.lambda_home, j.lambda_away);
  const maior = Math.max(...d);
  const rotulos = ["0", "1", "2", "3", "4", "5+"];
  return (
    <>
      <div className="painel-titulo">
        Quantos gols saem
        <i>a chance de cada total, do 0 ao 5 ou mais</i>
      </div>
      <div className="dist">
        {d.map((p, i) => (
          <div key={i} className={`dist-col${p === maior ? " pico" : ""}`}>
            <span>{Math.round(p * 100)}</span>
            <div
              className="dist-barra"
              style={{ height: `${((p / maior) * 100).toFixed(1)}%` }}
              title={`${rotulos[i]} gols: ${(p * 100).toFixed(1)}%`}
            />
          </div>
        ))}
      </div>
      <div className="dist-eixo">
        {rotulos.map(r => (
          <span key={r}>{r}</span>
        ))}
      </div>
    </>
  );
}
