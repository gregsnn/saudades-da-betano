// O card de um jogo na lista: fechado, o confronto e a chance de cada
// resultado; aberto, o jogo inteiro (Corpo.tsx), que so entao e buscado.

import { type ReactNode, useState } from "react";
import type { JogoDaLista } from "../../api/tipos";
import { quando } from "../../util/numeros";
import { Lado } from "./Lado";
import { ResumoDestaque } from "./Leitura";
import { FaixaResultado } from "./Resultado";
import "./Jogo.css";

// O valor no JSON vem sem acento ("media"); na tela, com.
const NOME_DA_CONFIANCA = { alta: "alta", media: "média", baixa: "baixa" } as const;

// `corpo`: o card aberto - quem usa o card busca o jogo inteiro e desenha
// (a aba), e o card so decide quando mostrar.
export function CardDoJogo({
  j,
  corpo,
}: {
  j: JogoDaLista;
  corpo: (fixtureId: number) => ReactNode;
}) {
  const [aberto, setAberto] = useState(false);
  return (
    <details className="card" onToggle={e => setAberto(e.currentTarget.open)}>
      <summary>
        <div className="card-topo">
          <span className="quando">{quando(j.utc_date)}</span>
          <span className="liga">{j.league_nome}</span>
          <span className="direita">
            <span className={`selo ${j.tag}`}>{j.tag_label}</span>
            <span className={`selo ${j.confidence}`}>
              Confiança {NOME_DA_CONFIANCA[j.confidence]}
            </span>
          </span>
        </div>
        <div className="confronto">
          <Lado j={j} lado="home" />
          <div className="mega-bloco">
            <div className="mega">{j.expected_total.toFixed(2)}</div>
            <span className="mega-rotulo">gols esperados</span>
          </div>
          <Lado j={j} lado="away" />
        </div>
        <FaixaResultado j={j} />
        <div className="destaque">
          <ResumoDestaque j={j} />
          <span className="abrir">ver o jogo inteiro ›</span>
        </div>
      </summary>
      {aberto && corpo(j.fixture_id)}
    </details>
  );
}
