// A lista de jogos: por campeonato (cada um com o seu cabecalho, que recolhe)
// ou, nas outras ordens, uma lista corrida com o campeonato dito em cada
// linha.

import { type ReactNode, useMemo } from "react";
import type { JogoDaLista } from "../../api/tipos";
import { LinhaDoJogo } from "./LinhaDoJogo";
import css from "./Lista.module.css";

export function ListaDeJogos({
  jogos,
  agrupar,
  escolhido,
  aoEscolher,
  rodape,
}: {
  jogos: JogoDaLista[];
  // Por campeonato: a lista ja vem na ordem, com os campeonatos juntos.
  agrupar: boolean;
  escolhido: number | null;
  aoEscolher: (id: number) => void;
  // O fim da lista (as listas compridas sao desenhadas aos poucos).
  rodape?: ReactNode;
}) {
  const grupos = useMemo(() => {
    if (!agrupar) return [];
    const porLiga = new Map<string, JogoDaLista[]>();
    for (const j of jogos) porLiga.set(j.league, [...(porLiga.get(j.league) ?? []), j]);
    return [...porLiga.values()];
  }, [jogos, agrupar]);

  if (!agrupar) {
    return (
      <div className={css.lista}>
        <div className={css.grupo}>
          {jogos.map(j => (
            <LinhaDoJogo
              key={j.fixture_id}
              j={j}
              comLiga
              ativa={j.fixture_id === escolhido}
              aoEscolher={() => aoEscolher(j.fixture_id)}
            />
          ))}
        </div>
        {rodape}
      </div>
    );
  }
  return (
    <div className={css.lista}>
      {grupos.map(g => (
        <details key={g[0]!.league} className={css.grupo} open>
          <summary>
            <span className={css.grupoNome}>{g[0]!.league_nome}</span>
            <span className={css.grupoN}>{g.length}</span>
          </summary>
          {g.map(j => (
            <LinhaDoJogo
              key={j.fixture_id}
              j={j}
              comLiga={false}
              ativa={j.fixture_id === escolhido}
              aoEscolher={() => aoEscolher(j.fixture_id)}
            />
          ))}
        </details>
      ))}
      {rodape}
    </div>
  );
}
