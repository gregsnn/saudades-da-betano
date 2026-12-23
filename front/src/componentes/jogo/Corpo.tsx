import { num } from "../../util/numeros";
// O card aberto: a leitura em frase, as chances, o placar e, por ultimo, o
// que e de apoio (elenco, como foi calculado).

import type { Jogo } from "../../api/tipos";
import painelCss from "../../ui/painel.module.css";
import { Elenco, temElenco } from "../Elenco";
import { Barra } from "./Barras";
import css from "./CardAberto.module.css";
import { Leitura } from "./Leitura";
import { Mercado } from "./Mercado";
import { DistribuicaoGols, MatrizPlacar } from "./Placar";

export function Corpo({ j }: { j: Jogo }) {
  const d = j.deltas ?? {};
  const grupos: [string, [string, number, (number | null)?, string?][]][] = [
    [
      "Total de gols",
      [
        ["Mais de 0.5 gols", j.over_0_5, d.over_0_5],
        ["Mais de 1.5 gols", j.over_1_5, d.over_1_5],
        ["Mais de 2.5 gols", j.over_2_5, d.over_2_5],
        ["Mais de 3.5 gols", j.over_3_5, d.over_3_5],
        ["Mais de 4.5 gols", j.over_4_5, d.over_4_5],
      ],
    ],
    [
      "Resultado do jogo",
      [
        [`${j.home_short} vence`, j.home_win, d.home_win, "var(--casa)"],
        ["Empate", j.draw, d.draw],
        [`${j.away_short} vence`, j.away_win, d.away_win, "var(--fora)"],
      ],
    ],
    [
      "Gols no 1º tempo",
      [
        ["Mais de 0.5 gols no 1º tempo", j.ht_over_0_5, d.ht_over_0_5],
        ["Mais de 1.5 gols no 1º tempo", j.ht_over_1_5, d.ht_over_1_5],
      ],
    ],
    [
      "Resultado do 1º tempo",
      [
        [`${j.home_short} vence o 1º tempo`, j.ht_home_win, d.ht_home_win, "var(--casa)"],
        ["Empate no 1º tempo", j.ht_draw, d.ht_draw],
        [`${j.away_short} vence o 1º tempo`, j.ht_away_win, d.ht_away_win, "var(--fora)"],
      ],
    ],
  ];
  return (
    <div className={css.corpo}>
      <div className={painelCss.painel}>
        <h2 className={painelCss.painelTitulo}>Leitura do jogo</h2>
        <Leitura j={j} />
        {!!j.why?.length && (
          <>
            <h3 className={css.subtitulo}>O que destoa nos números dos times</h3>
            <ul className={css.porques}>
              {j.why.map((t, i) => (
                <li key={i}>{t}</li>
              ))}
            </ul>
          </>
        )}
        <p className={css.origem}>
          {j.mercado
            ? "As chances vêm das odds das casas; os números dos times são contexto, não a conta."
            : "Sem odds das casas: as chances vêm dos números dos times, pelo nosso cálculo."}
        </p>
      </div>

      <div className={painelCss.painel}>
        <h2 className={painelCss.painelTitulo}>
          Chance de cada coisa acontecer
          <i>o número à direita compara com o normal do campeonato</i>
        </h2>
        {grupos.map(([titulo, barras]) => (
          <section key={titulo} className={css.barras} aria-label={titulo}>
            <h3 className={css.subtitulo}>{titulo}</h3>
            {barras.map(([rotulo, valor, delta, cor]) => (
              <Barra key={rotulo} rotulo={rotulo} valor={valor} delta={delta} cor={cor} />
            ))}
          </section>
        ))}
      </div>

      <div className={painelCss.painel}>
        <MatrizPlacar j={j} />
        <div className={css.depois}>
          <DistribuicaoGols j={j} />
        </div>
        {j.mercado && (
          <div className={css.depois}>
            <Mercado j={j} />
          </div>
        )}
      </div>

      {temElenco(j) && (
        <div className={painelCss.painel}>
          <Elenco j={j} />
        </div>
      )}

      <div className={painelCss.painel}>
        <h2 className={painelCss.painelTitulo}>Como foi calculado</h2>
        <div className={css.amostra}>
          {j.mercado
            ? `${j.mercado.casas > 1 ? `Pela média das odds de ${j.mercado.casas} casas` : "Pelas odds de 1 casa"}, sem a margem: `
            : "Sem odds das casas, pelo nosso cálculo de gols: "}
          <b>{num(j.lambda_home, 2)}</b> gols do {j.home_short} e <b>{num(j.lambda_away, 2)}</b> do{" "}
          {j.away_short}; {num(j.ht_expected, 2)} no primeiro tempo e {num(j.sh_expected, 2)} no
          segundo.
          <br />
          {j.mercado ? "Para comparar, o nosso cálculo usa" : "Calculado com"} {j.home_games} jogos
          do {j.home_short} em casa e {j.away_games} do {j.away_short} fora. Jogos antigos contam
          menos, então valem como {num(j.home_games_eff, 0)} e {num(j.away_games_eff, 0)} jogos
          recentes.
        </div>
      </div>
    </div>
  );
}
