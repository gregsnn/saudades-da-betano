import { num } from "../../util/numeros";
// O card aberto: a leitura em frase, as chances, o placar e, por ultimo, o
// que e mais fraco ou de apoio (escanteios, cartoes, elenco, como foi calculado).

import type { Jogo } from "../../api/tipos";
import painelCss from "../../ui/painel.module.css";
import { Elenco } from "../Elenco";
import { Barra } from "./Barras";
import css from "./CardAberto.module.css";
import { Extras } from "./Extras";
import { Leitura } from "./Leitura";
import { Mercado } from "./Mercado";
import { DistribuicaoGols, MatrizPlacar } from "./Placar";

export function Corpo({ j }: { j: Jogo }) {
  const d = j.deltas ?? {};
  return (
    <div className={css.corpo}>
      <div className={painelCss.painel}>
        <div className={painelCss.painelTitulo}>Leitura do jogo</div>
        <Leitura j={j} />
        <ul className={css.porques}>
          {(j.why ?? []).map((t, i) => (
            <li key={i}>{t}</li>
          ))}
        </ul>
      </div>

      <div className={painelCss.painel}>
        <div className={painelCss.painelTitulo}>
          Chance de cada coisa acontecer
          <i>o número à direita compara com o normal do campeonato</i>
        </div>
        <div className={css.barras}>
          <Barra
            rotulo="Mais de 0.5 gols"
            valor={j.over_0_5}
            cor="var(--ink-2)"
            delta={d.over_0_5}
          />
          <Barra
            rotulo="Mais de 1.5 gols"
            valor={j.over_1_5}
            cor="var(--ink-2)"
            delta={d.over_1_5}
          />
          <Barra
            rotulo="Mais de 2.5 gols"
            valor={j.over_2_5}
            cor="var(--ink-2)"
            delta={d.over_2_5}
          />
          <Barra
            rotulo="Mais de 3.5 gols"
            valor={j.over_3_5}
            cor="var(--ink-2)"
            delta={d.over_3_5}
          />
          <Barra
            rotulo="Mais de 4.5 gols"
            valor={j.over_4_5}
            cor="var(--ink-2)"
            delta={d.over_4_5}
          />
          <Barra rotulo="Ambas equipes marcam" valor={j.btts} cor="var(--ink-2)" delta={d.btts} />
          <Barra
            rotulo={`${j.home_short} marca`}
            valor={j.home_scores}
            cor="var(--casa)"
            delta={d.home_scores}
          />
          <Barra
            rotulo={`${j.home_short} não leva gol`}
            valor={j.home_clean_sheet}
            cor="var(--casa-fraca)"
          />
          <Barra
            rotulo={`${j.away_short} marca`}
            valor={j.away_scores}
            cor="var(--fora)"
            delta={d.away_scores}
          />
          <Barra
            rotulo={`${j.away_short} não leva gol`}
            valor={j.away_clean_sheet}
            cor="var(--fora-fraca)"
          />
          <Barra
            rotulo="Mais de 0.5 gols no 1º tempo"
            valor={j.ht_over_0_5}
            cor="var(--alerta)"
            delta={d.ht_over_0_5}
          />
          <Barra
            rotulo="Sai gol nos dois tempos"
            valor={j.gol_nos_dois_tempos}
            cor="var(--alerta)"
          />
        </div>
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

      <div className={painelCss.painel}>
        <Extras j={j} />
        <Elenco j={j} />
      </div>

      <div className={painelCss.painel}>
        <div className={painelCss.painelTitulo}>Como foi calculado</div>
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
          menos, então valem como {j.home_games_eff} e {j.away_games_eff} jogos recentes.
        </div>
      </div>
    </div>
  );
}
